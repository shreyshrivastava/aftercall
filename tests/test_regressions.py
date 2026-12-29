"""One test per problem found in the December 2026 review. Each fails if its fix is undone."""

import sys
import threading
from datetime import UTC, date, datetime, time
from time import perf_counter
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from aftercall.api.app import create_app
from aftercall.dialogue.agent import GOODBYE_RE, CallAgent, CallResult
from aftercall.dialogue.scripts import GOODBYE
from aftercall.harness import Env
from aftercall.identity import parse_identity
from aftercall.safety.engine import Risk, rule_check
from aftercall.scheduler.planner import PlanConfig, Scheduler
from aftercall.voice.twilio import start_call, url_key

ID = ("My name is Testy McTestface, born 1st January 1970", "yes", "yes")
STAFF = {"Authorization": "Bearer t"}


def call(*lines: str) -> CallResult:
    return Env().agent(offline=True).run([*ID, *lines])


@pytest.fixture
def web(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    for k, v in {"VOICE_DEMO": "1", "CONSOLE_TOKEN": "t", "LLM_PROVIDER": "offline"}.items():
        monkeypatch.setenv(k, v)
    sched = Scheduler()
    for ref in ("PT-0001", "PT-0004"):
        sched.create_plan(f"PLAN-{ref}", ref, datetime(2026, 12, 7, 10, tzinfo=UTC), PlanConfig(window_start=time(8)))
    client = TestClient(create_app(sched))
    client.sched = sched  # type: ignore[attr-defined]
    return client


def talk(web: TestClient, *lines: str) -> str:
    cid = str(web.post("/voice/start?patient=PT-0001").json()["call_id"])
    for line in lines:
        assert web.post(f"/voice/{cid}/turn", json={"text": line}).status_code == 200, line
    return cid


def test_new_emergency_reopens_a_claimed_handover(web: TestClient) -> None:
    cid = talk(web, *ID, "What is the wifi password?")
    claim = f"/console/handovers/{cid}/claim"
    assert web.post(claim, json={"staff_name": "Sam"}, headers=STAFF).status_code == 200
    web.post(f"/voice/{cid}/turn", json={"text": "hmm what about parking"})
    queue = web.get("/console/handovers", headers=STAFF).json()
    assert queue[0]["claimed_by"]["staff_name"] == "Sam"  # nothing more urgent: Sam keeps it
    web.post(f"/voice/{cid}/turn", json={"text": "I have crushing chest pain"})
    queue = web.get("/console/handovers", headers=STAFF).json()
    assert queue[0]["priority"] == "P1" and queue[0]["claimed_by"] is None
    assert web.get("/console/overview", headers=STAFF).json()["open_handovers"] == 1


@pytest.mark.parametrize("hangs_up", [False, True])
def test_opt_out_cancels_planned_calls(web: TestClient, hangs_up: bool) -> None:
    cid = talk(web, *ID, "stop calling me")
    if hangs_up:  # before confirming
        assert web.post(f"/voice/{cid}/hangup").status_code == 204
    else:
        web.post(f"/voice/{cid}/turn", json={"text": "yes"})
    left = {j.patient_ref for j in web.sched.jobs.values()}  # type: ignore[attr-defined]
    assert left == {"PT-0004"}
    plan = {"emma_call_id": "E", "patient_ref": "PT-0001", "reason": "booking", "completed_at": "2026-12-07T10:00:00Z"}
    assert web.post("/handoffs", json=plan, headers={**STAFF, "Idempotency-Key": "k"}).json()["jobs"] == []


def test_opt_out_survives_a_restart(monkeypatch: pytest.MonkeyPatch) -> None:
    result = call("stop calling me", "yes")
    sched = Scheduler()
    create_app(sched, calls=[("PT-0001", result)])
    assert sched.opted_out == {"PT-0001"}


def test_phone_hang_up_keeps_last_words(monkeypatch: pytest.MonkeyPatch) -> None:
    env = {"TWILIO_AUTH_TOKEN": "tok", "TWILIO_ACCOUNT_SID": "AC1", "PUBLIC_URL": "https://x.test",
           "CONSOLE_TOKEN": "t"}
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    c, data = TestClient(create_app()), {"CallSid": "CA1", "AccountSid": "AC1"}
    key = url_key("tok")
    assert c.post("/twilio/status", data=data).status_code == 403
    c.post(f"/twilio/answer?patient=PT-0004&key={key}", data=data)
    c.post(f"/twilio/turn?call_id=CA1&key={key}", data={**data, "SpeechResult": "I have crushing chest pain"})
    assert c.post(f"/twilio/status?key={key}", data=data).status_code == 204  # hung up before hearing the reply
    assert c.get("/console/handovers", headers=STAFF).json()[0]["priority"] == "P1"


def test_web_hang_up_waits_for_last_words(web: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    cid, thinking, go = talk(web, *ID), threading.Event(), threading.Event()
    real = CallAgent.handle

    def slow(self: CallAgent, line: str, barge_in_after: int | None = None) -> None:
        thinking.set()
        go.wait(5)
        real(self, line, barge_in_after)
    monkeypatch.setattr(CallAgent, "handle", slow)
    words = threading.Thread(target=web.post, args=(f"/voice/{cid}/turn",),
                             kwargs={"json": {"text": "I have crushing chest pain"}})
    words.start()
    thinking.wait(5)
    bye = threading.Thread(target=web.post, args=(f"/voice/{cid}/hangup",))
    bye.start()
    bye.join(0.3)
    go.set()
    words.join(5)
    bye.join(5)
    assert web.get("/console/handovers", headers=STAFF).json()[0]["priority"] == "P1"


@pytest.mark.parametrize(("method", "path"), [
    ("GET", "/patients/PT-0001/followups"), ("GET", "/patients/PT-0001/export"),
    ("DELETE", "/patients/PT-0001/followups"), ("POST", "/patients/PT-0001/opt-out"),
    ("POST", "/handoffs"), ("POST", "/followup-plans"), ("POST", "/calls/C/outcome")])
def test_patient_api_needs_the_staff_token(web: TestClient, method: str, path: str) -> None:
    assert web.request(method, path).status_code == 401
    assert web.request(method, path, headers=STAFF).status_code != 401


@pytest.mark.parametrize(("said", "dob"), [
    ("Testy McTestface, 5/21/1999", None), ("Testy McTestface, 31st February 1999", None),
    ("Testy McTestface, 1999-13-01", None), ("Testy McTestface, 21st of March, 1999", date(1999, 3, 21)),
    ("Testy McTestface, twenty first of March, 1999", date(1999, 3, 21))])
def test_impossible_dates_are_asked_again(said: str, dob: date | None) -> None:
    got = parse_identity(said)
    assert got.dob == dob and got.full_name == "Testy McTestface"


@pytest.mark.parametrize("said", ["Can I push my appointment to Friday?", "I'm confused, what do you mean?",
                                  "I'm confused. Sorry, what did you say?", "Can you end my call please"])
def test_ordinary_words_are_not_red_flags(said: str) -> None:
    assert rule_check(said) is Risk.NONE


@pytest.mark.parametrize("said", ["there's pus coming out of it", "he seems confused", "I'm confused about where I am",
                                  "I want to end my life", "I want to end it all", "I just want to end my suffering"])
def test_real_red_flags_still_fire(said: str) -> None:
    assert rule_check(said) is not Risk.NONE


@pytest.mark.parametrize("said", [("no thanks", "no thanks"), ("I don't want an appointment",), ("just leave it",),
                                  ("no thanks", "no, never mind, thanks")])
def test_patient_can_turn_a_booking_down(said: tuple[str, ...]) -> None:
    r = call("Can you book me an appointment?", *said)
    assert r.final_state.value == "CLOSED" and r.booking is None and "leave it there" in r.turns[-1].text


def test_no_thanks_to_a_slot_is_not_an_opt_out() -> None:
    class Model:  # what Qwen really answers to "no thanks"
        def complete_json(self, system: str, user: str) -> str:
            return '{"intent": "opt_out", "confidence": 0.95}'
    agent = start_call("PT-0001", "C1")
    for line in (*ID, "Can you book me an appointment?"):
        agent.handle(line)
    agent.llm = Model()
    agent.handle("no thanks")
    assert "Which day would suit you better" in agent.turns[-1].text
    agent.handle("no thank you")
    assert agent.sm.state.value == "CLOSED" and "opted_out" not in agent.result


def test_declining_one_day_still_books_another() -> None:
    assert call("Can you book me an appointment?", "never mind that, do Thursday", "no, Thursday", "yes").booking


@pytest.mark.parametrize("before", [(), ("no",)])
def test_symptom_while_booking_reaches_staff(before: tuple[str, ...]) -> None:
    r = call("Can you book me an appointment?", *before, "I still get headaches every day")
    assert r.handover and "headaches every day" in r.handover.summary and "clinical team" in r.turns[-1].text


@pytest.mark.parametrize(("asked", "offered", "sorry"), [  # the test clock says Monday 7 December
    ("tomorrow", "Tuesday 8 December", None), ("next week", "Monday 14 December", None),
    ("on Saturday", "Monday 7 December", "on Saturday"), ("tomorrow evening", "Monday 7", "tomorrow in the evening")])
def test_asked_for_day_is_offered_or_explained(asked: str, offered: str, sorry: str | None) -> None:
    agent = Env(n_slots=80).agent(offline=True)
    said = agent.run([*ID, f"Can you book me an appointment {asked}?"]).turns[-1].text
    assert offered in said and (f"haven't got anything {sorry}." in said if sorry else "Sorry" not in said)


def test_emergency_only_the_model_caught_is_shown_to_staff(web: TestClient) -> None:
    class Model:
        def complete_json(self, system: str, user: str) -> str:
            return '{"risk": "emergency"}'
    agent = Env().agent(offline=True)
    agent.safety_llm = Model()
    web.app.state.store.save_call("PT-0001", agent.run(["I can't stay awake"]))  # type: ignore[attr-defined]
    detail = web.get("/console/calls/CALL-1", headers=STAFF).json()
    assert detail["ticket"]["risk"] == "emergency"
    assert [t["red_flag"] for t in detail["turns"] if t["speaker"] == "caller"] == [True]


def test_console_gets_the_answer_text(web: TestClient) -> None:
    cid = talk(web, *ID, "What should I bring to my appointment?")
    [given] = web.get(f"/console/calls/{cid}", headers=STAFF).json()["rag_answers"]
    assert "medicines" in given["answer"] and given["question"].startswith("What should")


def test_expired_answers_are_not_read_out() -> None:
    lines = [*ID, "What should I bring to my appointment?"]
    late = datetime(2030, 1, 1, 10, tzinfo=UTC)
    assert Env().agent(offline=True).run(lines).rag_answers[0]["source_id"]
    assert Env().agent(offline=True, now=late).run(lines).rag_answers[0]["source_id"] is None


SYMPTOM = "It is getting better. I still have a few headaches at night"


@pytest.mark.parametrize("bye", ["So that would be all. Thank you.", "That would be all. Thank you.",
                                 "No, that's all, thank you",
                                 "No thank you", "no",
                                 "That's it from my side, thank you so much",
                                 "Thanks very much, goodbye", "Nothing else, thanks. Bye bye!"])
def test_goodbye_ends_the_call_kindly(bye: str) -> None:
    r = call(SYMPTOM, bye)
    assert r.turns[-1].text == GOODBYE and r.final_state.value == "CLOSED" and not r.opted_out
    assert r.handover and "symptom" in r.handover.summary  # staff still hear about the headaches


def test_goodbye_works_before_and_during_booking() -> None:
    assert Env().agent(offline=True).run(["Sorry, goodbye", "bye"]).turns[-1].text == GOODBYE
    r = call("Can you book me an appointment?", "that's all, thanks")
    assert r.turns[-1].text == GOODBYE and r.booking is None


@pytest.mark.parametrize("yes", ["Yes, that's it", "yes thanks, bye"])
def test_yes_with_a_goodbye_still_books_the_slot(yes: str) -> None:
    assert call("Can you book me an appointment?", yes).booking


def test_goodbye_check_is_fast_on_long_input() -> None:
    start = perf_counter()
    assert not GOODBYE_RE.match("bye " * 2000 + "x")
    assert perf_counter() - start < 1


def test_polite_words_are_not_always_goodbye() -> None:
    who, ok, _ = ID
    r = Env().agent(offline=True).run([who, "Yes, that's it", ok, SYMPTOM,
                                              "yes please, can you book me in for Friday", "yes"])
    assert r.verified and r.booking  # "yes, that's it" confirmed the date of birth
    assert call("That's all well and good but I have chest pain").handover.priority == "P1"  # type: ignore[union-attr]


@pytest.mark.parametrize(("said", "staff_told"), [
    ("It is getting better. I still have few headaches in night sometimes but it is overall better.", True),
    ("Much better, the pain comes back now and then", True),
    ("My headaches are much better, thank you", False),
])
def test_lingering_symptom_reaches_staff_when_the_model_hears_better(said: str, staff_told: bool) -> None:
    class Model:  # what Qwen sometimes answers
        def complete_json(self, system: str, user: str) -> str:
            return '{"intent": "confirm", "confidence": 0.95}'
    agent = start_call("PT-0001", "C1")
    for line in ID:
        agent.handle(line)
    agent.llm = Model()
    agent.handle(said)
    assert bool(agent.result.get("handover")) is staff_told


@pytest.mark.parametrize("said", ["I have a stiff neck and a rash that doesn't fade", "The rash is not fading",
                                  "I've got a fever and a stiff neck", "I can't stay awake"])
def test_meningitis_signs_and_drowsiness_are_emergencies(said: str) -> None:
    assert rule_check(said) is Risk.EMERGENCY


def test_rash_or_stiff_neck_alone_is_not_an_emergency() -> None:
    assert rule_check("the rash has faded") is rule_check("my neck is a little stiff") is Risk.NONE


class CrisisModel:  # what Qwen really answers to "Please stop calling me"
    def complete_json(self, system: str, user: str) -> str:
        return '{"risk": "none"}' if user == "yes" else '{"risk": "mental_health_crisis"}'


@pytest.mark.parametrize("answer", ["yes", "Yes, please stop calling me", "stop calling me"])
@pytest.mark.parametrize("said", ["Please stop calling me", "I don't want these calls any more"])
def test_stop_calling_is_an_opt_out_not_a_crisis(said: str, answer: str) -> None:
    agent = start_call("PT-0001", "C1")
    for line in ID:
        agent.handle(line)
    agent.safety_llm = CrisisModel()
    agent.handle(said)
    assert "stop these follow-up calls" in agent.turns[-1].text
    agent.handle(answer)
    r = agent.snapshot()
    assert r.opted_out and r.handover is None


@pytest.mark.parametrize("said", ["Stop calling me, nobody would miss me", "Please stop calling me, I want to die"])
def test_crisis_words_after_stop_calling_still_count(said: str) -> None:
    agent = start_call("PT-0001", "C1")
    for line in ID:
        agent.handle(line)
    agent.safety_llm = CrisisModel()
    agent.handle(said)
    assert agent.snapshot().handover.priority == "P1"  # type: ignore[union-attr]


@pytest.mark.parametrize("said", ["You are correct.", "Yes.", "That's right."])
def test_bare_agreement_does_not_mean_the_patient_is_well(said: str) -> None:
    r = call(said, "I'm fine thanks")
    assert any("tell me a little more" in t.text for t in r.turns)
    assert "good to hear" in r.turns[-1].text  # said only once they tell us


def test_agreeing_twice_goes_to_staff() -> None:
    assert call("yes", "yes").handover is not None


def test_noise_is_not_turned_into_words(monkeypatch: pytest.MonkeyPatch) -> None:
    from aftercall.voice.web import hint_for, transcribe
    heard = {"segments": [{"text": " My case number is...", "no_speech_prob": 0.45},
                          {"text": " Yes.", "no_speech_prob": 0.2}]}
    monkeypatch.setitem(sys.modules, "mlx_whisper", SimpleNamespace(transcribe=lambda *a, **k: heard))
    assert transcribe(b"x", None) == "Yes."
    agent = start_call("PT-0004", "C")
    assert hint_for(agent)
    agent.sm.verified = True
    assert hint_for(agent) is None
