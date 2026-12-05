import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from evals.run_evals import chaos_eval, run_scenarios
from mock_api.server import Faults, create_app
from patientflow.api.app import create_app as create_api
from patientflow.dialogue.agent import parse_identity
from patientflow.handover.service import HandoverSummary, Priority, make_ticket
from patientflow.harness import Env
from patientflow.safety.engine import Risk
from patientflow.tools.gateway import ToolError, ToolGateway
from patientflow.tools.resilience import CircuitBreaker, CircuitOpen, TransientError, retry
from patientflow.voice.pipeline import SimulatedTelephony

ID_LINE = "My name is Testy McTestface, born 1st January 1970"


def test_all_scenarios_meet_expectations() -> None:
    for s in run_scenarios():
        assert not s["fails"], (s["id"], s["fails"])
        assert s["valid_transitions"], s["id"]
        assert s["result"].unverified_disclosures == 0, s["id"]


def test_voicemail_has_no_identifying_or_clinical_detail() -> None:
    r = next(s for s in run_scenarios() if s["id"] == "voicemail")["result"]
    msg = " ".join(t.text for t in r.turns)
    assert "Fakey" not in msg and "appointment" not in msg and "1985" not in msg


def test_parse_identity_formats() -> None:
    assert parse_identity("born 1970-01-01").dob is not None
    assert parse_identity("it's 01/01/1970").dob is not None
    assert parse_identity("born 1st Smarch 1970").dob is None


def test_hangup_mid_call_closes() -> None:
    r = Env().agent().run([ID_LINE])
    assert r.final_state.value == "CLOSED"


def test_consent_declined() -> None:
    r = Env().agent().run([ID_LINE, "no thanks"])
    assert r.final_state.value == "CLOSED" and r.handover is None


def test_booking_api_down_falls_back_to_callback() -> None:
    env = Env(Faults(error_rate=1.0, seed=1))
    r = env.agent().run([ID_LINE, "yes", "can we rearrange to another day"])
    assert r.booking is None and r.final_state.value == "CLOSED"


def test_cancel_after_booking() -> None:
    a = Env().agent()
    a.run([ID_LINE, "yes", "can I reschedule", "yes"])
    assert a.result["booking"]
    a.sm.state = a.sm.state.__class__("CHECK_IN")  # simulate continued conversation
    a.handle("actually please cancel my appointment")
    assert a.result["cancelled"]["status"] == "cancelled"


def test_symptom_then_reschedule_and_retry_failed_escalation() -> None:
    env = Env()
    r = env.agent().run([ID_LINE, "yes", "my knee is a bit sore", "can we move my appointment to Friday", "yes"])
    assert r.booking and r.callback


def test_escalation_api_failure_still_produces_ticket() -> None:
    r = Env(Faults(error_rate=1.0, seed=3)).agent().run(["I can't breathe"])
    assert r.handover and r.handover.priority is Priority.P1


# tools & resilience --------------------------------------------------------------------------------
def test_chaos_zero_duplicates_small() -> None:
    assert chaos_eval(runs=200, seed=9)["duplicate_bookings"] == 0


def test_double_booking_rejected() -> None:
    gw = ToolGateway(TestClient(create_app()))
    gw.book("A", "SLOT-001", "a1")
    with pytest.raises(ToolError):
        gw.book("B", "SLOT-001", "b1")
    assert gw.book("A", "SLOT-001", "a1")["patient_ref"] == "A"  # replay returns original


def test_write_without_key_refused_by_api() -> None:
    c = TestClient(create_app())
    assert c.post("/Appointment", json={"patient_ref": "A", "slot_id": "SLOT-000"}).status_code == 400


def test_circuit_breaker_opens_and_half_opens() -> None:
    t = [0.0]
    cb = CircuitBreaker(failure_threshold=2, reset_after_s=10, clock=lambda: t[0])

    def boom() -> None:
        raise TransientError()

    for _ in range(2):
        with pytest.raises(TransientError):
            cb.call(boom)
    with pytest.raises(CircuitOpen):
        cb.call(lambda: 1)
    t[0] = 11
    assert cb.call(lambda: 1) == 1


def test_gateway_maps_timeout_and_open_circuit() -> None:
    def timeout(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("t")

    gw = ToolGateway(httpx.Client(transport=httpx.MockTransport(timeout), base_url="http://x"),
                     CircuitBreaker(failure_threshold=1))
    with pytest.raises(ToolError):
        gw.free_slots()
    with pytest.raises(ToolError, match="circuit open"):
        gw.free_slots()


def test_retry_gives_up() -> None:
    calls = []

    def f() -> None:
        calls.append(1)
        raise TransientError()

    with pytest.raises(TransientError):
        retry(f, attempts=3, sleep=lambda s: None)
    assert len(calls) == 3


def test_patient_lookup_and_404() -> None:
    gw = TestClient(create_app())
    assert gw.get("/Patient/PT-0001").json() == {"patient_ref": "PT-0001", "resourceType": "Patient"}
    assert gw.get("/Patient/NOPE").status_code == 404


def test_uk_caller_id_required() -> None:
    with pytest.raises(ValueError):
        SimulatedTelephony("+15550100")


def test_handover_summary_capped_and_sla() -> None:
    s = HandoverSummary(patient_ref="PT-1", call_id="C", trigger="t", risk=Risk.URGENT, identity_verified=True,
                        caller_said=["word " * 80] * 5, actions_taken=[])
    now = datetime(2026, 12, 7, tzinfo=UTC)
    t = make_ticket(s, now)
    assert len(t.summary.split()) <= 150 and t.priority is Priority.P2 and t.mode == "callback_ticket"
    assert not t.breached(now) and t.breached(datetime(2026, 12, 8, tzinfo=UTC))


# public API ----------------------------------------------------------------------------------------
def test_handoff_idempotent_then_outcome_retry_and_opt_out() -> None:
    c = TestClient(create_api())
    body = {"emma_call_id": "E1", "patient_ref": "PT-0001", "reason": "booking",
            "completed_at": "2026-12-07T10:00:00+00:00"}
    r1 = c.post("/handoffs", json=body, headers={"Idempotency-Key": "k1"}).json()
    r2 = c.post("/handoffs", json=body, headers={"Idempotency-Key": "k1"}).json()
    assert r1 == r2 and len(r1["jobs"]) == 3
    assert c.post("/handoffs", json=body).status_code == 400
    assert c.post("/handoffs", json={**body, "patient_ref": "X"}, headers={"Idempotency-Key": "k2"}).status_code == 404
    job = r1["jobs"][0]
    out = c.post("/calls/C1/outcome", json={"job_id": job["job_id"], "answered": False, "at": job["due_at"]},
                 headers={"Idempotency-Key": "o1"}).json()
    assert out["retry"]["attempt"] == 2
    assert c.post("/calls/C1/outcome", json={"job_id": "nope", "answered": True, "at": job["due_at"]},
                  headers={"Idempotency-Key": "o2"}).status_code == 404
    assert len(c.get("/patients/PT-0001/followups").json()["jobs"]) == 3
    assert c.delete("/patients/PT-0001/followups").json()["cancelled_jobs"] == 3
    exp = c.get("/patients/PT-0001/export").json()
    assert exp["followups"]["opted_out"] and exp["audit"]


def test_openapi_spec_checked_in_matches() -> None:
    spec = json.loads(Path("mock_api/openapi.json").read_text())
    assert set(spec["paths"]) == set(create_app().openapi()["paths"])
