"""Two API processes on one database: both see every call, a handover is claimed once, restarts lose nothing."""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from aftercall.api.app import create_app

STAFF = {"Authorization": "Bearer t"}


@pytest.fixture(params=["sqlite", "postgres"])
def db_url(request: pytest.FixtureRequest, tmp_path: Path) -> str:
    if request.param == "sqlite":
        return f"sqlite:///{tmp_path / 'af.db'}"
    url = os.environ.get("TEST_DATABASE_URL")  # e.g. postgresql+psycopg://postgres:pw@localhost:5432/postgres
    if not url:
        pytest.skip("set TEST_DATABASE_URL to run against Postgres")
    from sqlalchemy import create_engine

    from aftercall.store import meta
    meta.drop_all(create_engine(url))
    return url


def test_servers_share_calls_and_claims(db_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    for k, v in {"DATABASE_URL": db_url, "VOICE_DEMO": "1", "CONSOLE_TOKEN": "t"}.items():
        monkeypatch.setenv(k, v)
    a, b = TestClient(create_app()), TestClient(create_app())
    call = a.post("/voice/start?patient=PT-0004").json()["call_id"]
    for text in ["Shrey Srivastava, case number 143", "yes", "yes", "I've got crushing chest pain"]:
        a.post(f"/voice/{call}/turn", json={"text": text})

    queue = b.get("/console/handovers", headers=STAFF).json()  # call ran on server a, staff read server b
    assert queue[0]["call_id"] == call and queue[0]["priority"] == "P1"
    assert a.post(f"/console/handovers/{call}/claim", headers=STAFF, json={"staff_name": "Dr Lee"}).status_code == 200
    taken = b.post(f"/console/handovers/{call}/claim", headers=STAFF, json={"staff_name": "Nurse Ali"})
    assert taken.status_code == 409 and "Dr Lee" in taken.json()["detail"]

    restarted = TestClient(create_app())
    assert restarted.get("/console/handovers", headers=STAFF).json()[0]["claimed_by"]["staff_name"] == "Dr Lee"
    actions = [x["action"] for x in restarted.get("/patients/PT-0004/export", headers=STAFF).json()["audit"]]
    assert "handover_claimed" in actions


def test_in_memory_store_is_safe_with_calls_and_console_at_once() -> None:
    from concurrent.futures import ThreadPoolExecutor

    from aftercall.harness import Env
    from aftercall.store import Store
    store = Store("sqlite://")
    result = Env().agent(offline=True).run(["My name is Testy McTestface, born 1st January 1970", "yes"])

    def busy(n: int) -> int:  # what a live call and an open staff console do at the same moment
        store.save_call("PT-0001", result.model_copy(update={"call_id": f"C{n}"}))
        store.audit("read_transcript", "PT-0001")
        return len(store.calls())
    with ThreadPoolExecutor(8) as pool:
        assert min(pool.map(busy, range(200))) >= 1
    assert len(store.calls()) == 200 and len(store.audit_for("PT-0001")) == 200
