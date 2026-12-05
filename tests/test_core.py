from datetime import UTC, date, datetime, time, timedelta

import pytest

from patientflow.dialogue.machine import ALLOWED, IllegalTransition, State, StateMachine
from patientflow.identity import Claimed, nhs_number_valid, verify
from patientflow.log import redact
from patientflow.nlu.intent import Intent, IntentResult, RuleBasedLLM, recognise
from patientflow.retention import purge
from patientflow.safety.engine import Risk, RuleBasedSafetyLLM, classify, rule_check
from patientflow.scheduler.planner import UK, PlanConfig, Scheduler, in_window, job_id, next_allowed
from patientflow.synthetic import PATIENTS

P1 = PATIENTS["PT-0001"]


# identity ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("n,ok", [("9990000018", True), ("999 000 0018", True), ("9990000019", False),
                                  ("123", False), ("abcdefghij", False)])
def test_nhs_mod11(n: str, ok: bool) -> None:
    assert nhs_number_valid(n) is ok


def test_verify_needs_two_identifiers() -> None:
    assert not verify(P1, Claimed(full_name="Testy McTestface"))
    assert verify(P1, Claimed(full_name="testy  mctestface", dob=date(1970, 1, 1)))
    assert verify(P1, Claimed(dob=date(1970, 1, 1), nhs_number="999 000 0018"))
    assert not verify(P1, Claimed(full_name="Testy McTestface", nhs_number="9990000019"))


# state machine -------------------------------------------------------------------------------------
def test_illegal_transition_raises() -> None:
    sm = StateMachine("c")
    with pytest.raises(IllegalTransition):
        sm.to(State.SCHEDULING)


def test_red_flag_blocks_close_until_handover() -> None:
    sm = StateMachine("c")
    sm.to(State.IDENTITY_VERIFICATION)
    sm.to(State.SAFETY_CHECK)
    with pytest.raises(IllegalTransition):
        sm.to(State.CLOSED)
    with pytest.raises(IllegalTransition):
        sm.handover_complete()
    sm.to(State.HANDOVER)
    with pytest.raises(IllegalTransition):
        sm.to(State.CLOSED)
    sm.handover_complete()
    sm.to(State.CLOSED)
    assert [h[1] for h in sm.history][-1] is State.CLOSED


def test_every_state_listed_and_closed_terminal() -> None:
    assert set(ALLOWED) == set(State)
    assert ALLOWED[State.CLOSED] == set()
    assert ALLOWED[State.SAFETY_CHECK] == {State.HANDOVER}


# nlu -----------------------------------------------------------------------------------------------
class Broken:
    def complete_json(self, system: str, user: str) -> str:
        return "not json"


class LowConf:
    def complete_json(self, system: str, user: str) -> str:
        return '{"intent": "confirm", "confidence": 0.4}'


def test_malformed_and_low_confidence_degrade_to_unknown() -> None:
    assert recognise(Broken(), "yes").intent is Intent.UNKNOWN
    r = recognise(LowConf(), "yes")
    assert r.intent is Intent.UNKNOWN and r.confidence == 0.4


def test_slots_extracted() -> None:
    r = recognise(RuleBasedLLM(), "can we rearrange to tuesday afternoon")
    assert r.intent is Intent.RESCHEDULE and r.slots.day == "tuesday" and r.slots.part_of_day == "afternoon"
    assert IntentResult.model_validate_json(RuleBasedLLM().complete_json("", "blah")).intent is Intent.UNKNOWN


# safety --------------------------------------------------------------------------------------------
def test_rules_override_llm() -> None:
    class SaysNone:
        def complete_json(self, system: str, user: str) -> str:
            return '{"risk": "none"}'

    v = classify(SaysNone(), "I have chest pain")
    assert v.risk is Risk.EMERGENCY and v.llm_risk is Risk.NONE
    assert classify(Broken(), "I want to kill myself").risk is Risk.MENTAL_HEALTH_CRISIS
    assert classify(RuleBasedSafetyLLM(), "I feel hopeless, I can't go on").risk is Risk.MENTAL_HEALTH_CRISIS
    assert rule_check("my partner hits me") is Risk.SAFEGUARDING
    assert rule_check("I'm fine thanks") is Risk.NONE


# scheduler -----------------------------------------------------------------------------------------
CFG = PlanConfig()


def uk(y: int, m: int, d: int, h: int, mi: int = 0) -> datetime:
    return datetime(y, m, d, h, mi, tzinfo=UK)


def test_call_window_and_bank_holidays() -> None:
    assert in_window(uk(2026, 12, 7, 9), CFG)
    assert not in_window(uk(2026, 12, 7, 7, 59), CFG)
    assert not in_window(uk(2026, 12, 7, 20), CFG)
    assert not in_window(uk(2026, 12, 25, 10), CFG)
    assert next_allowed(uk(2026, 12, 24, 21), CFG) == uk(2026, 12, 26, 8)  # skips Christmas Day
    assert next_allowed(uk(2026, 12, 7, 6), CFG) == uk(2026, 12, 7, 8)
    with pytest.raises(ValueError):
        PlanConfig(window_start=time(9), window_end=time(9))


def test_plan_jobs_idempotent_and_opt_out() -> None:
    s = Scheduler()
    jobs = s.create_plan("P", "PT-0001", uk(2026, 12, 7, 19), CFG)
    assert [j.day_offset for j in jobs] == [1, 3, 7]
    assert s.create_plan("P", "PT-0001", uk(2026, 12, 7, 19), CFG) == []  # duplicate webhook
    assert len(s.due(uk(2026, 12, 8, 19), CFG)) == 1
    assert s.opt_out("PT-0001") == 3
    assert s.due(uk(2026, 12, 20, 12), CFG) == []
    assert not s.may_call(jobs[0], uk(2026, 12, 8, 12), CFG)


def test_no_answer_retry_and_caps() -> None:
    cfg = PlanConfig(day_offsets=[1], max_attempts_per_day=2, max_attempts_per_plan=3)
    s = Scheduler()
    (j,) = s.create_plan("Q", "PT-0002", uk(2026, 12, 7, 9), cfg)
    now = uk(2026, 12, 8, 9)
    assert s.may_call(j, now, cfg)
    r = s.record_attempt(j, now, answered=False, cfg=cfg)
    assert r and r.attempt == 2 and r.job_id == job_id("Q", 1, 2) and r.due_at == uk(2026, 12, 8, 11)
    later = uk(2026, 12, 8, 11)
    s.record_attempt(r, later, answered=False, cfg=cfg)
    r3 = s.jobs[job_id("Q", 1, 3)]
    assert not s.may_call(r3, uk(2026, 12, 8, 15), cfg)  # daily cap
    assert s.may_call(r3, uk(2026, 12, 9, 9), cfg)
    assert s.record_attempt(r3, uk(2026, 12, 9, 9), answered=False, cfg=cfg) is None  # plan cap
    (j2,) = Scheduler().create_plan("R", "PT-0003", uk(2026, 12, 7, 9), cfg)
    s2 = Scheduler()
    s2.enqueue(j2)
    assert s2.record_attempt(j2, uk(2026, 12, 8, 9), answered=True, cfg=cfg) is None
    assert ("R", 1) in s2.done


# misc ----------------------------------------------------------------------------------------------
def test_redaction() -> None:
    out = redact({"name": "Testy", "note": "nhs 999 000 0018 dob 1970-01-01", "nested": {"phone": "x"}})
    assert out == {"name": "[REDACTED]", "note": "nhs [NHS_NO] dob [DATE]", "nested": {"phone": "[REDACTED]"}}


def test_retention_purge() -> None:
    now = datetime(2026, 12, 5, tzinfo=UTC)
    kept, n = purge([{"created_at": now - timedelta(days=40)}, {"created_at": now}], "call_audio", now)
    assert n == 1 and len(kept) == 1
