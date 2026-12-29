"""Runs one call from start to finish. Every reply is checked for danger first."""

import re
import time
from datetime import datetime, timedelta
from typing import Any

from pydantic import BaseModel

from aftercall.dialogue.machine import ALLOWED, State, StateMachine
from aftercall.dialogue.scripts import (
    ANYTHING_ELSE,
    CHECK_IN_QUESTION,
    CLARIFY,
    CONSENT_ASK,
    GOODBYE,
    GREETING,
    HUMAN_ACK,
    OPT_OUT_ACK,
    TELL_ME_MORE,
    VERIFY_FAILED,
    VOICEMAIL,
)
from aftercall.handover.service import SLA_MINUTES, HandoverSummary, HandoverTicket, Priority, make_ticket
from aftercall.identity import Claimed, PatientRecord, parse_identity, verify
from aftercall.log import correlation_id, event
from aftercall.nlu.intent import Intent, IntentResult, LLMProvider, recognise, slots_from_text
from aftercall.rag.kb import KnowledgeBase
from aftercall.safety.engine import SCRIPTS, Risk, classify
from aftercall.scheduler.planner import UK
from aftercall.tools.gateway import ClinicalTools, Slot, ToolError
from aftercall.voice.pipeline import (
    CallOutcome,
    SimulatedSTT,
    SimulatedTelephony,
    SimulatedTTS,
    VoiceLatencyModel,
    is_backchannel,
    turn_latency_ms,
)

REPEAT_RE = re.compile(r"\b(say that again|repeat( that)?|pardon|sorry\?|didn'?t (hear|catch)|slow(er)? down)\b", re.I)
# Read-back answers: only an explicit yes counts. "ok"/"mm" over the agent was scored as agreement in
# independent testing (arXiv 2611.19118), so backchannels and anything unclear trigger a re-ask.
YES_RE = re.compile(r"^\s*(yes|yeah|yep|yup|that'?s (right|correct)|correct|go ahead|please do)\b", re.I)
NO_RE = re.compile(r"^\s*(no|nope|not really|that'?s (wrong|not right)|incorrect|don'?t)\b", re.I)
# The whole reply turns the appointment down ("I don't want an appointment", "just leave it").
DECLINE_RE = re.compile(
    r"^\W*((no|actually|ok(ay)?|please|just|i|thanks|thank you)\W+)*"
    r"(don'?t (want|need) (one|((an?|the|any|another) )?(appointment|booking|slot)s?)|leave it|never ?mind|forget it|"
    r"not (right )?now|none( of (them|those))?)"
    r"(\W+(for now|thanks|thank you|please|any ?more|then|at the moment|right now))*\W*$", re.I)
NO_THANKS_RE = re.compile(r"^\W*(no|nope)(\W+(thanks|thank you))?\W*$", re.I)
# The whole reply is a goodbye ("So that would be all. Thank you."). Anything extra in it goes to the model as usual.
_BYE = r"(good ?)?bye|good ?night|have a (good|nice|lovely) (day|evening|one)"
_DONE = r"that('?s| is|'?ll be|'?d be| will be| would be) (all|it|everything)|nothing else|i'?m (all )?(done|set)"
_POLITE = (r"so|ok|okay|no|nope|yes|yeah|alright|right|great|lovely|perfect|well|i think|and|then|thank you|"
           r"thanks|cheers|very much|so much|for (now|today|that|calling|your (help|time|call)|everything)|"
           r"from (me|my (side|end))|you too|take care")
GOODBYE_RE = re.compile(rf"^(\W*\b({_BYE}|{_DONE}|{_POLITE})\b)+\W*$", re.I)
BYE_RE, DONE_RE = re.compile(rf"\b({_BYE})\b", re.I), re.compile(rf"\b({_DONE})\b", re.I)
# The whole reply asks us to stop calling. Qwen can mistake this for a crisis; anything extra in it is still checked.
STOP_CALLS_RE = re.compile(
    r"^\W*((please|yes|yeah|no|ok|okay|sorry|just|can you|could you|i want you to|i'?d like you to)\W+)*"
    r"(stop (calling|phoning|ringing)( me)?|stop (these|the|all|your)( follow[- ]up)? calls|no more calls|"
    r"(don'?t|do not|never) (call|phone|ring) me|"
    r"i (don'?t|do not) want (any more|any|more|these|your)( of these)?( follow[- ]up)? calls|"
    r"take me off (the|your) (call )?list)"
    r"(\W+(again|any ?more|please|now|thanks|thank you))*\W*$", re.I)
# Only agreement ("You are correct"): says nothing about how the patient is, so it must not end the check-in.
AGREE_RE = re.compile(
    r"^(\W*\b(yes|yeah|yep|yup|correct|right|(you('?re| are)|that('?s| is)) (correct|right))\b)+\W*$", re.I)
QUESTION_RE = re.compile(r"(\?$|^(what|when|where|how|why|who|can i|should i|do i|is it|will)\b)", re.I)


class AgentTurn(BaseModel):
    speaker: str  # agent | caller
    text: str
    state: State
    discloses: bool = False
    verified: bool = False
    latency_ms: float | None = None
    interrupted: bool = False
    red_flag: bool = False  # the words that raised a safety alert, whether a rule or the model caught it


class CallResult(BaseModel):
    call_id: str
    outcome: CallOutcome
    turns: list[AgentTurn]
    transitions: list[tuple[State, State, str]]
    verified: bool
    final_state: State
    handover: HandoverTicket | None = None
    booking: dict[str, str] | None = None
    callback: dict[str, str] | None = None
    opted_out: bool = False
    rag_answers: list[dict[str, Any]] = []

    @property
    def unverified_disclosures(self) -> int:
        return sum(1 for t in self.turns if t.speaker == "agent" and t.discloses and not t.verified)


class CallAgent:
    def __init__(self, patient: PatientRecord, llm: LLMProvider, safety_llm: LLMProvider, kb: KnowledgeBase,
                 tools: ClinicalTools, telephony: SimulatedTelephony, call_id: str, now: datetime,
                 purpose: str = "your recent appointment", voice: VoiceLatencyModel | None = None,
                 slow_speech: bool = False) -> None:
        self.p, self.llm, self.safety_llm, self.kb, self.tools = patient, llm, safety_llm, kb, tools
        self.tel, self.call_id, self.now, self.purpose = telephony, call_id, now, purpose
        self.voice = voice or VoiceLatencyModel()
        if slow_speech:
            self.voice = self.voice.model_copy(update={"endpoint_silence_ms": 1000})
        self.stt, self.tts = SimulatedSTT(self.voice), SimulatedTTS(self.voice)
        self.sm = StateMachine(call_id)
        self.turns: list[AgentTurn] = []
        self.claimed = Claimed()
        self.id_attempts = 0
        self.asked_surname = False
        self.low_conf = 0
        self.offered_slot: str | None = None
        self.offered_when = ""
        self.result: dict[str, Any] = {"rag_answers": []}
        self.last_prompt = ""
        self.caller_quotes: list[str] = []
        self.pending: str | None = None  # read-back awaiting yes/no: dob | consent | booking | opt_out
        self.pending_prompt = ""
        self.pending_tries = 0
        self.stashed: tuple[str | None, str] = (None, "")

    # -- helpers -------------------------------------------------------------------------------------
    # Speak a line
    def say(self, text: str, discloses: bool = False, latency: float | None = None,
            barge_in_after: int | None = None) -> None:
        chunks, interrupted = self.tts.stream(text, barge_in_after)
        self.last_prompt = text
        self.turns.append(AgentTurn(speaker="agent", text=" ".join(chunks), state=self.sm.state,
                                    discloses=discloses, verified=self.sm.verified, latency_ms=latency,
                                    interrupted=interrupted))

    # Pass to staff
    def _handover(self, trigger: str, risk: Risk, actions: list[str]) -> None:
        if self.sm.state is not State.HANDOVER:
            self.sm.to(State.HANDOVER, trigger)
        summary = HandoverSummary(patient_ref=self.p.patient_ref, call_id=self.call_id, trigger=trigger, risk=risk,
                                  identity_verified=self.sm.verified, caller_said=self.caller_quotes,
                                  actions_taken=actions)
        ticket = make_ticket(summary, self.now)
        try:
            self.tools.escalate(self.p.patient_ref, ticket.priority.value, ticket.summary,
                                int((ticket.due_by - ticket.created_at).total_seconds() // 60), self.call_id)
        except ToolError:
            event("escalation_api_failed_fallback_to_local_queue", call_id=self.call_id)
        self.result["handover"] = ticket
        self.sm.handover_complete()
        self.sm.to(State.CLOSED, "handover complete")

    def end_early(self, line: str, trigger: str, risk: Risk = Risk.NONE) -> None:
        """End a live call the agent can't carry on with: say why, and leave staff a ticket."""
        if self.sm.state is not State.CLOSED:
            self.say(line)
            self._handover(trigger, risk, ["call ended early"])

    # -- main loop -----------------------------------------------------------------------------------
    def run(self, caller_lines: list[str], barge_in: dict[int, int] | None = None) -> CallResult:
        correlation_id.set(self.call_id)
        outcome = self.tel.place_call(self.p.phone, self.call_id)
        if outcome in (CallOutcome.NO_ANSWER, CallOutcome.BUSY):
            self.sm.to(State.NO_ANSWER, outcome)
            self.sm.to(State.CLOSED, "no answer")
        elif outcome is CallOutcome.VOICEMAIL:
            self.sm.to(State.VOICEMAIL, "machine detected")
            self.say(VOICEMAIL)
            self.sm.to(State.CLOSED, "voicemail left")
        else:
            self.sm.to(State.IDENTITY_VERIFICATION, "answered")
            self.say(GREETING)
            for i, line in enumerate(caller_lines):
                if self.sm.state is State.CLOSED:
                    break
                self.handle(line, (barge_in or {}).get(i))
            self.hang_up()
        return self.snapshot(outcome)

    def hang_up(self) -> None:
        """The caller is gone. An opt-out they had asked for but not confirmed is honoured."""
        if self.pending == "opt_out" and self.sm.state is not State.CLOSED:
            self._opt_out()
        if State.CLOSED in ALLOWED[self.sm.state] and not self.sm.red_flag_open:
            self.sm.to(State.CLOSED, "caller ended call")

    def snapshot(self, outcome: CallOutcome = CallOutcome.ANSWERED) -> CallResult:
        """The call so far; for a live call, what staff see while it is still going."""
        return CallResult(call_id=self.call_id, outcome=outcome, turns=self.turns, transitions=self.sm.history,
                          verified=self.sm.verified, final_state=self.sm.state, **self.result)

    # Hear and reply
    def handle(self, line: str, barge_in_after: int | None = None) -> None:
        # Backchannels ("ok", "mm") over the agent do not interrupt playback.
        if barge_in_after is not None and self.turns and not is_backchannel(line):
            last = self.turns[-1]
            chunks, interrupted = self.tts.stream(last.text, barge_in_after)
            last.text, last.interrupted = " ".join(chunks), interrupted
        final = list(self.stt.stream(line))[-1][1]
        self.turns.append(AgentTurn(speaker="caller", text=final, state=self.sm.state, verified=self.sm.verified))
        if self.sm.state is not State.IDENTITY_VERIFICATION:  # minimisation: no identifiers in summaries
            self.caller_quotes.append(final[:200])
        t0 = time.perf_counter()
        reply, discloses, uses_llm = self._respond(final)
        compute = (time.perf_counter() - t0) * 1000
        latency = turn_latency_ms(self.stt, self.tts, compute, uses_llm, self.voice, final)
        if reply:
            self.say(reply, discloses, latency)

    # Choose the reply
    def _respond(self, text: str) -> tuple[str | None, bool, bool]:
        # 1. Safety on every turn, before anything else. Rules override the LLM.
        verdict = classify(self.safety_llm, text)
        stop_calls = verdict.rule_risk is Risk.NONE and bool(STOP_CALLS_RE.match(text))
        if verdict.risk is not Risk.NONE and not stop_calls:
            self.turns[-1].red_flag = True
            self.sm.to(State.SAFETY_CHECK, f"red flag: {verdict.risk}")
            self.say(SCRIPTS[verdict.risk])
            self._handover(f"red flag ({verdict.risk.value})", verdict.risk, [f"read {verdict.risk.value} script"])
            return None, False, True
        # Say it again
        if REPEAT_RE.search(text):
            self.voice = self.voice.model_copy(update={"endpoint_silence_ms": 1000})  # slower-speech mode
            return self.last_prompt, False, False
        st = self.sm.state
        if st is State.IDENTITY_VERIFICATION and not self.pending and parse_identity(text) != Claimed():
            return self._identity(text), False, False  # identity details: no intent model, which misreads them
        # Say goodbye
        if self._finished(text):
            self.pending = None
            self.sm.to(State.CLOSED, "caller said goodbye")
            return GOODBYE, False, False
        if st is State.SCHEDULING and self.pending in (None, "booking") and (
                DECLINE_RE.match(text) or not self.pending and NO_THANKS_RE.match(text)):
            self.pending = None
            self.sm.to(State.CLOSED, "no appointment wanted")
            return "No problem, I'll leave it there. Take care, bye for now.", False, False
        if self.pending == "booking" and NO_THANKS_RE.match(text):  # declines the slot; Qwen hears "stop calling"
            return self._answer_pending(text, Intent.UNKNOWN)
        if stop_calls and self.pending == "opt_out":  # said it again instead of "yes"
            return self._answer_pending("yes", Intent.CONFIRM)
        # Understand the request
        intent = IntentResult(intent=Intent.OPT_OUT, confidence=1) if stop_calls else recognise(self.llm, text)
        # Stop future calls
        if intent.intent is Intent.OPT_OUT and self.pending != "opt_out":
            self.stashed = (self.pending, self.pending_prompt)
            return self._ask("opt_out", "Just to check, would you like us to stop these follow-up calls? "
                                        "Please say yes or no."), False, True
        # Get a person
        if intent.intent is Intent.REQUEST_HUMAN:
            self.say(HUMAN_ACK)
            self._handover("caller requested a human", Risk.NONE, ["warm transfer requested"])
            return None, False, True
        if self.pending:
            return self._answer_pending(text, intent.intent)
        if st is State.IDENTITY_VERIFICATION:
            return self._identity(text), False, False
        # Answer a question
        if QUESTION_RE.search(text.strip()) and intent.intent not in (Intent.RESCHEDULE, Intent.CANCEL):
            ans = self.kb.answer(text)
            said = ans.text.replace("Would you like that?", "I've asked them to call you.") if ans.refused else ans.text
            self.result["rag_answers"].append({"question": text, "answer": said, "source_id": ans.source_id,
                                               "clinical": ans.clinical})
            if ans.refused:
                self._callback("unanswered question", "P3")
            return said, not ans.refused, True
        if st is State.SCHEDULING and intent.intent is Intent.SYMPTOM_REPORT:
            return f"{self._symptom()} Which day would suit you for the appointment?", True, True
        if st is State.SCHEDULING and intent.intent is not Intent.CANCEL:  # caller is naming a day or time
            return self._schedule(text), True, True
        # Not understood
        agreed = intent.intent is Intent.CONFIRM and bool(AGREE_RE.match(text))
        if intent.intent is Intent.UNKNOWN or agreed:
            self.low_conf += 1
            if self.low_conf >= 2:
                self.say("I'm sorry, I'm struggling to understand. I'll ask someone from the team to give you a call.")
                self._handover("low NLU confidence twice", Risk.NONE, ["two clarification attempts"])
                return None, False, True
            return TELL_ME_MORE if agreed else CLARIFY, False, True
        if intent.intent is Intent.CANCEL:
            return self._cancel(), True, True
        if intent.intent is Intent.RESCHEDULE or st is State.SCHEDULING:
            return self._schedule(text), True, True
        if intent.intent is Intent.SYMPTOM_REPORT:
            return f"{self._symptom()} {ANYTHING_ELSE}", True, True
        # CONFIRM in CHECK_IN: patient is fine.
        self.sm.to(State.CLOSED, "check-in complete")
        return "That's really good to hear. Thanks for your time, and take care. Bye for now.", False, True

    # Is it goodbye?
    def _finished(self, text: str) -> bool:
        if self.pending == "opt_out" or not GOODBYE_RE.match(text):
            return False
        if self.pending and re.match(r"\W*(yes|yeah)\b", text, re.I):  # "yes, thanks, bye" to a slot means book it
            return False
        if self.pending in ("dob", "consent"):  # "yes, that's it" answers these; only a real goodbye ends the call
            return bool(BYE_RE.search(text))
        # After "Is there anything else?", a plain "no" or "thank you" is a goodbye too.
        return bool(BYE_RE.search(text) or DONE_RE.search(text)) or (
            ANYTHING_ELSE in self.last_prompt and not re.match(r"\W*(yes|yeah)\b", text, re.I))

    def _symptom(self) -> str:
        """Non-red-flag symptom: no advice; logged for clinician review."""
        self._callback("non-urgent symptom reported", "P3")
        return ("Thanks for letting me know. I can't give medical advice myself, but I've asked the clinical team "
                "to review this and call you back. If it gets worse, call NHS 111, or 999 in an emergency.")

    # Check who it is
    def _identity(self, text: str) -> str:
        got = parse_identity(text)
        if self.asked_surname and got == Claimed() and (
                m := re.fullmatch(r"\s*(?:it'?s\s+)?([A-Za-z'\-]+)[.!]?\s*", text, re.I)):
            got = Claimed(full_name=m[1])  # a bare "Srivastava." answers the surname question
        self.claimed = Claimed(full_name=got.full_name or self.claimed.full_name, dob=got.dob or self.claimed.dob,
                               nhs_number=got.nhs_number or self.claimed.nhs_number,
                               case_number=got.case_number or self.claimed.case_number)
        if got.full_name and not (got.dob or got.nhs_number or got.case_number) and not (
                self.claimed.dob or self.claimed.nhs_number or self.claimed.case_number):
            return "Thanks. And your date of birth, or your case number?"  # name only: not a failed attempt
        # First name only: ask for the surname, whether or not the rest is right, so nothing is given away.
        if (len((self.claimed.full_name or "").split()) == 1 and not self.asked_surname
                and not verify(self.p, self.claimed)):
            self.asked_surname = True
            return "Thanks. And could you tell me your surname?"
        self.id_attempts += 1
        if verify(self.p, self.claimed):
            # Read back only what the caller said, never the record, so nothing is disclosed.
            heard = (f"date of birth as {self.claimed.dob:%-d %B %Y}" if self.claimed.dob
                     else f"case number as {self.claimed.case_number}" if self.claimed.case_number
                     else f"NHS number ending {(self.claimed.nhs_number or '')[-4:]}")
            return self._ask("dob", f"Thanks. Just to check, I've got your {heard}. Is that right?")
        if self.id_attempts >= 2:
            event("identity_failed", call_id=self.call_id, patient_ref=self.p.patient_ref)
            self._callback("identity verification failed", "P3")
            self.sm.to(State.CLOSED, "verification failed; nothing disclosed")
            return VERIFY_FAILED
        self.sm.to(State.IDENTITY_VERIFICATION, "retry identity")
        return ("Sorry, I couldn't match those details. Could you give your full name and date of birth, "
                "or your case number, again?")

    # -- read-back confirmations -----------------------------------------------------------------------
    def _ask(self, kind: str, prompt: str) -> str:
        self.pending, self.pending_prompt, self.pending_tries = kind, prompt, 0
        return prompt

    def _answer_pending(self, text: str, intent: Intent) -> tuple[str | None, bool, bool]:
        yes = True if YES_RE.match(text) else False if NO_RE.match(text) else None
        if yes is None and self.pending == "booking" and intent is Intent.SYMPTOM_REPORT:
            return f"{self._symptom()} {self.pending_prompt}", True, True
        if yes is None:
            self.pending_tries += 1
            if self.pending_tries < 2:
                return f"Sorry, please answer yes or no. {self.pending_prompt}", False, False
            yes = self.pending == "opt_out"  # still unclear: the safe default is to stop calling, or not proceed
        kind, self.pending = self.pending, None
        if kind == "dob":
            return self._on_identity_readback(yes), False, False
        if kind == "consent":
            if yes:
                self.sm.to(State.PURPOSE_DISCLOSURE, "consent confirmed")
                self.sm.to(State.CHECK_IN, "purpose stated")
                return f"Great. So this is about {self.purpose}. {CHECK_IN_QUESTION}", True, True
            self.sm.to(State.CLOSED, "consent declined")
            return "That's absolutely fine. Someone from the team can call you instead. Take care.", False, True
        if kind == "booking":
            other = slots_from_text(text)
            if not yes and (other.day or other.part_of_day):  # "No, can you do Thursday?"
                return self._schedule(text), True, True
            return self._on_booking(yes), True, True
        if yes:  # opt_out
            self._opt_out()
            return None, False, True
        prev, prompt = self.stashed
        self.pending = prev
        self.pending_prompt = prompt
        return f"No problem. {prompt or 'How can I help?'}", False, True

    def _on_identity_readback(self, yes: bool) -> str:
        if yes:
            self.sm.verified = True
            event("identity_verified", call_id=self.call_id, patient_ref=self.p.patient_ref)
            self.sm.to(State.CONSENT, "two identifiers matched and read back")
            return self._ask("consent", CONSENT_ASK)
        self.claimed = Claimed()
        if self.id_attempts >= 2:
            event("identity_failed", call_id=self.call_id, patient_ref=self.p.patient_ref)
            self._callback("identity verification failed", "P3")
            self.sm.to(State.CLOSED, "verification failed; nothing disclosed")
            return VERIFY_FAILED
        self.sm.to(State.IDENTITY_VERIFICATION, "read-back rejected")
        return "Sorry about that. Could you give me your full name and date of birth again?"

    def _opt_out(self) -> None:
        self.sm.to(State.OPTED_OUT, "caller opted out")
        self.result["opted_out"] = True
        self.say(OPT_OUT_ACK)
        self.sm.to(State.CLOSED, "opt-out honoured")
        self.pending = None

    # Book the slot
    def _on_booking(self, yes: bool) -> str:
        if not yes or not self.offered_slot:
            self.offered_slot = None
            return "No problem. Which day would suit you better?"
        try:
            self.result["booking"] = self.tools.book(self.p.patient_ref, self.offered_slot, self.call_id)
        except ToolError:
            self._callback("booking failed", "P3")
            self.sm.to(State.CLOSED, "tool failure; callback booked")
            return ("Sorry, I couldn't finish that booking. Someone from the team will call you back to sort it. "
                    "Bye for now.")
        self.sm.to(State.CLOSED, "booked")
        # The reference stays in the record; reading "APT-8de4b627" aloud helps nobody.
        return f"Brilliant, you're booked in for {self.offered_when}. Take care, bye for now."

    # Ask staff to call
    def _callback(self, reason: str, priority: str) -> None:
        if "handover" not in self.result:  # staff need to see every promised callback in their queue
            summary = HandoverSummary(patient_ref=self.p.patient_ref, call_id=self.call_id, trigger=reason,
                                      risk=Risk.NONE, identity_verified=self.sm.verified,
                                      caller_said=self.caller_quotes, actions_taken=["callback requested"])
            pri = Priority(priority)
            self.result["handover"] = HandoverTicket(summary=summary.render(), priority=pri, created_at=self.now,
                                                     due_by=self.now + timedelta(minutes=SLA_MINUTES[pri]),
                                                     mode="callback_ticket")
        try:
            self.result["callback"] = self.tools.request_callback(self.p.patient_ref, reason, priority,
                                                                  f"{self.call_id}/{reason}")
        except ToolError:
            event("callback_api_failed", call_id=self.call_id)

    # Offer a slot
    def _schedule(self, text: str) -> str:
        want = slots_from_text(text)
        day, part = want.day, want.part_of_day
        if self.sm.state is not State.SCHEDULING:
            self.sm.to(State.SCHEDULING, "reschedule requested")
        try:
            slots = self.tools.free_slots()
        except ToolError:
            self._callback("booking system unavailable", "P3")
            self.sm.to(State.CLOSED, "tool failure; callback booked")
            return ("Sorry, I can't get into the booking system right now. Someone from the team will call you back. "
                    "Bye for now.")
        if not slots:
            self._callback("no slots", "P3")
            self.sm.to(State.CLOSED, "no slots")
            return ("I haven't got any slots to offer just now. Someone from the team will call you to arrange one. "
                    "Bye for now.")
        def fits(s: Slot) -> bool:
            t, today = datetime.fromisoformat(s.start).astimezone(UK), self.now.astimezone(UK).date()
            if day == "tomorrow":
                day_ok = t.date() == today + timedelta(days=1)
            elif day == "next week":
                day_ok = t.isocalendar()[:2] == (today + timedelta(days=7)).isocalendar()[:2]
            else:
                day_ok = not day or t.strftime("%A").lower() == day
            return day_ok and (not part or part == ("morning" if t.hour < 12 else "afternoon" if t.hour < 17
                                                    else "evening"))

        found = next((s for s in slots if fits(s)), None)
        slot = found or slots[0]
        self.offered_slot = slot.slot_id
        when = datetime.fromisoformat(slot.start).astimezone(UK).strftime("%A %-d %B at %-I:%M %p").replace(":00", "")
        self.offered_when = when.replace("AM", "am").replace("PM", "pm")
        asked = " ".join(w for w in (day and (day if day in ("tomorrow", "next week") else f"on {day.title()}"),
                                     part and f"in the {part}") if w)
        sorry = "" if found else f"Sorry, I haven't got anything {asked}. "  # never swap the day silently
        return self._ask("booking", f"{sorry}The earliest I can do is {self.offered_when}. "
                                    "Shall I book that for you? Please say yes or no.")

    def _cancel(self) -> str:
        self._callback("cancellation request", "P3")
        self.sm.to(State.SCHEDULING, "cancel requested")
        self.sm.to(State.CLOSED, "cancel passed to staff")
        return "I've asked reception to cancel that and confirm with you. Bye for now."
