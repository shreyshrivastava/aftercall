from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from patientflow.api.app import create_app
from patientflow.harness import demo_calls

H = {"Authorization": "Bearer t0ken"}


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app(calls=demo_calls(datetime.now(UTC))))


@pytest.fixture(autouse=True)
def token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CONSOLE_TOKEN", "t0ken")


def test_console_requires_token(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    assert client.get("/console/overview").status_code == 401
    assert client.get("/console/overview", headers={"Authorization": "Bearer wrong"}).status_code == 401
    monkeypatch.setenv("CONSOLE_TOKEN", "")  # unset token must close the console, not open it
    assert client.get("/console/overview", headers={"Authorization": "Bearer "}).status_code == 401


def test_handover_queue_sorted_and_claimable(client: TestClient) -> None:
    q = client.get("/console/handovers", headers=H).json()
    prios = [t["priority"] for t in q]
    assert prios == sorted(prios) and prios[0] == "P1"
    assert any(t["risk"] == "emergency" for t in q)
    cid = q[0]["call_id"]
    assert client.post(f"/console/handovers/{cid}/claim", headers=H, json={"staff_name": "Dr A"}).status_code == 200
    assert client.post(f"/console/handovers/{cid}/claim", headers=H, json={"staff_name": "Dr B"}).status_code == 409
    assert client.get("/console/handovers", headers=H).json()[-1]["call_id"] == cid  # claimed items sink
    assert client.post("/console/handovers/CALL-happy_confirm/claim", headers=H,
                       json={"staff_name": "x"}).status_code == 404


def test_transcript_flags_red_flags_and_overview(client: TestClient) -> None:
    d = client.get("/console/calls/CALL-emergency_after_verify", headers=H).json()
    assert d["ticket"]["priority"] == "P1" and any(t["red_flag"] for t in d["turns"])
    assert client.get("/console/calls/nope", headers=H).status_code == 404
    o = client.get("/console/overview", headers=H).json()
    assert o["calls"] == 27 and o["handovers"]["P1"] >= 1
    pts = client.get("/console/patients", headers=H).json()
    assert all(len(p["nhs_last3"]) == 3 for p in pts)
