"""Dialogue orchestrator: one call, scripted against the state machine, safety-first on every turn."""

import re
import time
from datetime import date, datetime, timedelta
from typing import Any

from pydantic import BaseModel

from patientflow.dialogue.machine import ALLOWED, State, StateMachine
from patientflow.handover.service import SLA_MINUTES, HandoverSummary, HandoverTicket, Priority, make_ticket
from patientflow.identity import Claimed, PatientRecord, verify
from patientflow.log import correlation_id, event
from patientflow.nlu.intent import Intent, LLMProvider, recognise, slots_from_text
from patientflow.rag.kb import KnowledgeBase
from patientflow.safety.engine import SCRIPTS, Risk, classify
from patientflow.scheduler.planner import UK
from patientflow.tools.gateway import ClinicalTools, Slot, ToolError
from patientflow.voice.pipeline import (
    CallOutcome,
    SimulatedSTT,
    SimulatedTelephony,
    SimulatedTTS,
    VoiceLatencyModel,
    is_backchannel,
    turn_latency_ms,
)

CALLBACK_NUMBER = "0113 496 0000"  # Ofcom drama range: not a real number

# CLINICAL_APPROVAL_PENDING: every patient-facing script below needs clinical and IG sign-off.
# Says only "your recent appointment" before identity is confirmed: nothing about why.
GREETING = ("Hi, I'm an automated AI assistant, just giving you a quick follow-up call after your recent "
            "appointment. Before we start, could you tell me your name and your date of birth or case number?")
CONSENT_ASK = ("Lovely, thanks. Just so you know, this call is recorded for your care record. You can ask for "
               "a real person at any point, or tell me to stop calling. Is it OK to carry on?")
CHECK_IN_QUESTION = "How have you been getting on since then?"  # CLINICAL_APPROVAL_PENDING
# Anyone in the household may hear a voicemail: no name, no reason, nothing medical.
VOICEMAIL = (f"Hi, sorry we missed you. When you get a moment, please give us a call back on {CALLBACK_NUMBER}. "
             "Thanks, bye for now.")
VERIFY_FAILED = ("I'm sorry, I couldn't match those details, so I can't go any further on this call. "
                 f"Someone from the team will ring you back on your registered number, or you can call us "
                 f"on {CALLBACK_NUMBER}. Take care.")
OPT_OUT_ACK = "No problem at all, I won't call you about this again. If you need us, just ring the practice. Take care."
HUMAN_ACK = "Of course. I'll get someone from the team to speak with you."
CLARIFY = "Sorry, I didn't quite catch that. Could you say it another way?"
REPEAT_RE = re.compile(r"\b(say that again|repeat( that)?|pardon|sorry\?|didn'?t (hear|catch)|slow(er)? down)\b", re.I)
# Read-back answers: only an explicit yes counts. "ok"/"mm" over the agent was scored as agreement in
# independent testing (arXiv 2611.19118), so backchannels and anything unclear trigger a re-ask.
YES_RE = re.compile(r"^\s*(yes|yeah|yep|yup|that'?s (right|correct)|correct|go ahead|please do)\b", re.I)
NO_RE = re.compile(r"^\s*(no|nope|not really|that'?s (wrong|not right)|incorrect|don'?t)\b", re.I)
QUESTION_RE = re.compile(r"(\?$|^(what|when|where|how|why|who|can i|should i|do i|is it|will)\b)", re.I)
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}


class AgentTurn(BaseModel):
    speaker: str  # agent | caller
    text: str
    state: State
    discloses: bool = False
    verified: bool = False
    latency_ms: float | None = None
    interrupted: bool = False


class CallResult(BaseModel):
    call_id: str
    outcome: CallOutcome
    turns: list[AgentTurn]
    transitions: list[tuple[State, State, str]]
    verified: bool
    final_state: State
    handover: HandoverTicket | None = None
    booking: dict[str, str] | None = None
    cancelled: dict[str, str] | None = None
    callback: dict[str, str] | None = None
    opted_out: bool = False
    rag_answers: list[dict[str, Any]] = []

    @property
    def unverified_disclosures(self) -> int:
        return sum(1 for t in self.turns if t.speaker == "agent" and t.discloses and not t.verified)


ORDINALS = {w: i for i, w in enumerate(
    "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth "
    "fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split(), 1)}
ORDINALS |= {f"twenty {w}": 20 + i for w, i in list(ORDINALS.items())[:9]} | {"thirtieth": 30, "thirty first": 31}


def parse_identity(text: str) -> Claimed:
    c = Claimed()
    # Speech-to-text writes "first of January", not "1st January".
    for word, n in sorted(ORDINALS.items(), key=lambda kv: -len(kv[0])):
        text = re.sub(rf"\b{word}\b(?=\s+(?:of\s+)?[a-z]+\s+\d{{4}})", str(n), text, flags=re.I)
    m = re.search(r"(?:name is\s+(?=\S)|(?:i'?m|this is|it'?s)\s+(?=\S+\s+\S))([A-Za-z'\-]+(?:\s+[A-Za-z'\-]+)*?)"
                  r"(?=[,.]|\s+(?:and|born|my|case|date)\b|$)", text, re.I)
    # A spoken answer often starts with the name alone: "Testy McTestface, born ..."
    m = m or re.match(r"\s*(?!(?:my|case|date|born|the|yes|no|it|i)\b)([A-Za-z'\-]+(?:\s+[A-Za-z'\-]+)+?)"
                      r"(?=\s*,|\s+(?:born|and|my|case|date)\b|\s+\d|\s*$)", text, re.I)
    if m:
        c.full_name = m.group(1)
    if m := re.search(r"(\d{4})-(\d{2})-(\d{2})", text):
        c.dob = date(int(m[1]), int(m[2]), int(m[3]))
    elif m := re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?([a-z]+)\s+(\d{4})", text, re.I):
        if m[2].lower() in MONTHS:
            c.dob = date(int(m[3]), MONTHS[m[2].lower()], int(m[1]))
    elif m := re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", text):
        c.dob = date(int(m[3]), int(m[2]), int(m[1]))
    if m := re.search(r"\bcase\s*(?:number|no\.?|reference)?\s*(?:is\s*)?(\d{1,8})\b", text, re.I):
        c.case_number = m.group(1)
    if m := re.search(r"\b(\d{3}\s?\d{3}\s?\d{4})\b", text):
        c.nhs_number = m.group(1)
    return c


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
    def say(self, text: str, discloses: bool = False, latency: float | None = None,
            barge_in_after: int | None = None) -> None:
        chunks, interrupted = self.tts.stream(text, barge_in_after)
        self.last_prompt = text
        self.turns.append(AgentTurn(speaker="agent", text=" ".join(chunks), state=self.sm.state,
                                    discloses=discloses, verified=self.sm.verified, latency_ms=latency,
                                    interrupted=interrupted))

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
            if self.pending == "opt_out" and self.sm.state is not State.CLOSED:
                self._opt_out()
            if State.CLOSED in ALLOWED[self.sm.state] and not self.sm.red_flag_open:  # caller hung up
                self.sm.to(State.CLOSED, "caller ended call")
        return self.snapshot(outcome)

    def snapshot(self, outcome: CallOutcome = CallOutcome.ANSWERED) -> CallResult:
        """The call so far; for a live call, what staff see while it is still going."""
        return CallResult(call_id=self.call_id, outcome=outcome, turns=self.turns, transitions=self.sm.history,
                          verified=self.sm.verified, final_state=self.sm.state, **self.result)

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

    def _respond(self, text: str) -> tuple[str | None, bool, bool]:
        # 1. Safety on every turn, before anything else. Rules override the LLM.
        verdict = classify(self.safety_llm, text)
        if verdict.risk is not Risk.NONE:
            self.sm.to(State.SAFETY_CHECK, f"red flag: {verdict.risk}")
            self.say(SCRIPTS[verdict.risk])
            self._handover(f"red flag ({verdict.risk.value})", verdict.risk, [f"read {verdict.risk.value} script"])
            return None, False, True
        if REPEAT_RE.search(text):
            self.voice = self.voice.model_copy(update={"endpoint_silence_ms": 1000})  # slower-speech mode
            return self.last_prompt, False, False
        st = self.sm.state
        if st is State.IDENTITY_VERIFICATION and not self.pending and parse_identity(text) != Claimed():
            return self._identity(text), False, False  # identity details: no intent model, which misreads them
        intent = recognise(self.llm, text)
        if intent.intent is Intent.OPT_OUT and self.pending != "opt_out":
            self.stashed = (self.pending, self.pending_prompt)
            return self._ask("opt_out", "Just to check, would you like us to stop these follow-up calls? "
                                        "Please say yes or no."), False, True
        if intent.intent is Intent.REQUEST_HUMAN:
            self.say(HUMAN_ACK)
            self._handover("caller requested a human", Risk.NONE, ["warm transfer requested"])
            return None, False, True
        if self.pending:
            return self._answer_pending(text)
        if st is State.IDENTITY_VERIFICATION:
            return self._identity(text), False, False
        if QUESTION_RE.search(text.strip()) and intent.intent not in (Intent.RESCHEDULE, Intent.CANCEL):
            ans = self.kb.answer(text)
            self.result["rag_answers"].append({"q": text, "source_id": ans.source_id, "clinical": ans.clinical})
            if ans.refused:
                self._callback("unanswered question", "P3")
                return (ans.text.replace("Would you like that?", "I've asked them to call you."), False, True)
            return ans.text, True, True
        if st is State.SCHEDULING and intent.intent is not Intent.CANCEL:  # caller is naming a day or time
            sl = slots_from_text(text)
            return self._schedule(intent.intent, sl.day, sl.part_of_day), True, True
        if intent.intent is Intent.UNKNOWN:
            self.low_conf += 1
            if self.low_conf >= 2:
                self.say("I'm sorry, I'm struggling to understand. I'll ask someone from the team to give you a call.")
                self._handover("low NLU confidence twice", Risk.NONE, ["two clarification attempts"])
                return None, False, True
            return CLARIFY, False, True
        if intent.intent is Intent.CANCEL:
            return self._cancel(), True, True
        if intent.intent is Intent.RESCHEDULE or st is State.SCHEDULING:
            return self._schedule(intent.intent, intent.slots.day, intent.slots.part_of_day), True, True
        if intent.intent is Intent.SYMPTOM_REPORT:
            # Non-red-flag symptom: no advice; logged for clinician review.
            self._callback("non-urgent symptom reported", "P3")
            return ("Thanks for letting me know. I can't give medical advice myself, but I've asked the clinical team "
                    "to review this and call you back. If it gets worse, call NHS 111, or 999 in an emergency. "
                    "Is there anything else, such as your appointment time?"), True, True
        # CONFIRM in CHECK_IN: patient is fine.
        self.sm.to(State.CLOSED, "check-in complete")
        return "That's really good to hear. Thanks for your time, and take care. Bye for now.", False, True

    def _identity(self, text: str) -> str:
        got = parse_identity(text)
        self.claimed = Claimed(full_name=got.full_name or self.claimed.full_name, dob=got.dob or self.claimed.dob,
                               nhs_number=got.nhs_number or self.claimed.nhs_number,
                               case_number=got.case_number or self.claimed.case_number)
        if got.full_name and not (got.dob or got.nhs_number or got.case_number) and not (
                self.claimed.dob or self.claimed.nhs_number or self.claimed.case_number):
            return "Thanks. And your date of birth, or your case number?"  # name only: not a failed attempt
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

    def _answer_pending(self, text: str) -> tuple[str | None, bool, bool]:
        yes = True if YES_RE.match(text) else False if NO_RE.match(text) else None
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

    def _schedule(self, intent: Intent, day: str | None, part: str | None = None) -> str:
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
            t = datetime.fromisoformat(s.start).astimezone(UK)
            return (not day or t.strftime("%A").lower() == day.lower()) and (
                not part or (part.lower() == "morning") == (t.hour < 12))

        slot = next((s for s in slots if fits(s)), slots[0])
        self.offered_slot = slot.slot_id
        when = datetime.fromisoformat(slot.start).astimezone(UK).strftime("%A %-d %B at %-I:%M %p").replace(":00", "")
        self.offered_when = when.replace("AM", "am").replace("PM", "pm")
        return self._ask("booking", f"The earliest I can do is {self.offered_when}. "
                                    "Shall I book that for you? Please say yes or no.")

    def _cancel(self) -> str:
        appt = self.result.get("booking")
        if appt is None:
            self._callback("cancellation request", "P3")
            self.sm.to(State.SCHEDULING, "cancel requested")
            self.sm.to(State.CLOSED, "cancel passed to staff")
            return "I've asked reception to cancel that and confirm with you. Bye for now."
        try:
            self.result["cancelled"] = self.tools.cancel(appt["appointment_id"], self.call_id)
        except ToolError:
            self._callback("cancel failed", "P3")
        self.sm.to(State.SCHEDULING, "cancel")
        self.sm.to(State.CLOSED, "cancelled")
        return "That's cancelled for you. Bye for now."

