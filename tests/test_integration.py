import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from aftercall.api.app import create_app as create_api
from aftercall.dialogue.machine import State
from aftercall.handover.service import HandoverSummary, Priority, make_ticket
from aftercall.harness import Env
from aftercall.identity import parse_identity
from aftercall.safety.engine import Risk
from aftercall.tools.gateway import Slot, ToolError, ToolGateway
from aftercall.tools.im1 import Im1Adapter
from aftercall.tools.resilience import CircuitBreaker, CircuitOpen, TransientError, retry
from aftercall.voice.pipeline import SimulatedTelephony, end_of_turn_silence_ms, is_backchannel
from evals.run_evals import chaos_eval, run_scenarios
from mock_api.server import Faults, create_app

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
    r = Env().agent().run([ID_LINE, "yes", "no thanks"])
    assert r.final_state.value == "CLOSED" and r.handover is None


def test_booking_api_down_falls_back_to_callback() -> None:
    env = Env(Faults(error_rate=1.0, seed=1))
    r = env.agent().run([ID_LINE, "yes", "yes", "can we rearrange to another day"])
    assert r.booking is None and r.final_state.value == "CLOSED"


def test_cancel_after_booking() -> None:
    a = Env().agent()
    a.run([ID_LINE, "yes", "yes", "can I reschedule", "yes"])
    assert a.result["booking"]
    a.sm.state = a.sm.state.__class__("CHECK_IN")  # simulate continued conversation
    a.handle("actually please cancel my appointment")
    assert a.result["cancelled"]["status"] == "cancelled"


def test_symptom_then_reschedule_and_retry_failed_escalation() -> None:
    env = Env()
    r = env.agent().run([ID_LINE, "yes", "yes", "my knee is a bit sore", "can we move my appointment to Friday", "yes"])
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


# read-back, turn-taking and IM1 adapter ---------------------------------------------------------------
def test_unclear_readback_twice_is_treated_as_no() -> None:
    r = Env().agent().run([ID_LINE, "mm", "ok"])
    assert not r.verified


def test_consent_backchannel_does_not_interrupt_or_consent() -> None:
    a = Env().agent()
    r = a.run([ID_LINE, "yes", "ok"], barge_in={2: 1})
    consent_prompt = next(t for t in r.turns if t.text.startswith("Lovely, thanks. Just so you know"))
    assert not consent_prompt.interrupted
    assert all(b is not State.PURPOSE_DISCLOSURE for _, b, _ in r.transitions)


def test_turn_detector() -> None:
    assert end_of_turn_silence_ms("I was going to say um", 500) == 1000
    assert end_of_turn_silence_ms("yes", 500) == 250
    assert end_of_turn_silence_ms("I have been feeling quite tired lately", 500) == 500
    assert is_backchannel("Mm") and is_backchannel("okay.") and not is_backchannel("ok I'd like to cancel")


def _fake_practice_systems() -> tuple[httpx.Client, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        if req.method == "GET" and req.url.path == "/Slot":
            return httpx.Response(200, json={"resourceType": "Bundle", "entry": [
                {"resource": {"resourceType": "Schedule", "id": "S1"}},
                {"resource": {"resourceType": "Slot", "id": "SL-9", "start": "2026-12-08T09:00:00+00:00"}}]})
        if req.url.path.startswith("/Appointment"):
            status = json.loads(req.content)["status"]
            return httpx.Response(200 if req.method == "PUT" else 201, json={"id": "APT-1", "status": status})
        return httpx.Response(201, json={"id": "X-1"})

    return httpx.Client(transport=httpx.MockTransport(handler), base_url="http://practice"), seen


def test_im1_adapter_shapes_and_keys() -> None:
    client, seen = _fake_practice_systems()
    gw = Im1Adapter(client)
    assert gw.free_slots() == [Slot(slot_id="SL-9", start="2026-12-08T09:00:00+00:00")]
    assert gw.book("PT-0001", "SL-9", "c1")["appointment_id"] == "APT-1"
    assert gw.cancel("APT-1", "c1")["status"] == "cancelled"
    assert gw.request_callback("PT-0001", "r", "P3", "c1")["callback_id"] == "X-1"
    assert gw.escalate("PT-0001", "P1", "s", 5, "c1")["ticket_id"] == "X-1"
    body = json.loads(seen[1].content)
    assert body["resourceType"] == "Appointment" and body["slot"] == [{"reference": "Slot/SL-9"}]
    assert [r.url.path for r in seen[2:]] == ["/Appointment/APT-1", "/accurx/tasks", "/emma-hub/tickets"]
    assert all("idempotency-key" in r.headers for r in seen[1:])


def test_call_runs_against_im1_adapter() -> None:
    client, _ = _fake_practice_systems()
    a = Env().agent()
    a.tools = Im1Adapter(client)
    r = a.run([ID_LINE, "yes", "yes", "can I rearrange for Tuesday", "yes"])
    assert r.booking and r.booking["slot_id"] == "SL-9"


def test_no_with_another_day_offers_that_day() -> None:
    r = Env().agent(offline=True).run(["My name is Testy McTestface, born 1 January 1970", "yes", "yes",
                                       "Can I move my appointment?", "No, can you do Wednesday?", "yes"])
    assert "Wednesday" in r.turns[-1].text and r.booking
