from urllib.parse import urlencode

import pytest
from fastapi.testclient import TestClient

from patientflow.api.app import create_app
from patientflow.voice.twilio import signature

PUBLIC, TOKEN = "https://example.test", "tok"


def post(client: TestClient, path: str, params: dict[str, str], sign: bool = True):  # type: ignore[no-untyped-def]
    sig = signature(TOKEN, PUBLIC + path, params) if sign else "bad"
    return client.post(path, content=urlencode(params), headers={
        "X-Twilio-Signature": sig, "Content-Type": "application/x-www-form-urlencoded"})


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", TOKEN)
    monkeypatch.setenv("PUBLIC_URL", PUBLIC)
    return TestClient(create_app())


def test_rejects_unsigned(client: TestClient) -> None:
    assert post(client, "/twilio/answer?patient=PT-0001", {"CallSid": "CA1"}, sign=False).status_code == 403


def test_call_flow_greets_listens_and_hangs_up_on_red_flag(client: TestClient) -> None:
    r = post(client, "/twilio/answer?patient=PT-0001", {"CallSid": "CA1"})
    assert r.status_code == 200 and "automated AI assistant" in r.text and "<Gather" in r.text
    r = post(client, "/twilio/turn?call_id=CA1", {"CallSid": "CA1"})  # silence: re-listen, no crash
    assert "<Gather" in r.text
    r = post(client, "/twilio/turn?call_id=CA1", {"CallSid": "CA1", "SpeechResult": "I have crushing chest pain"})
    assert "999" in r.text and "<Hangup/>" in r.text


def test_web_voice_is_off_by_default_and_runs_a_call_when_on(monkeypatch: pytest.MonkeyPatch) -> None:
    client = TestClient(create_app())
    assert client.post("/voice/start").status_code == 404
    monkeypatch.setenv("VOICE_DEMO", "1")
    start = client.post("/voice/start").json()
    assert "automated AI assistant" in start["say"][0] and not start["ended"]
    r = client.post(f"/voice/{start['call_id']}/turn", json={"text": "I have crushing chest pain"}).json()
    assert r["ended"] and any("999" in s for s in r["say"])
    assert client.post(f"/voice/{start['call_id']}/turn", json={"text": "hello"}).status_code == 404


@pytest.mark.parametrize("said", ["Testy McTestface, first of January 1970",
                                  "Testy McTestface born 1st of January 1970",
                                  "my name is Testy McTestface, the twenty first of March 1999"])
def test_spoken_identity(said: str) -> None:
    from patientflow.dialogue.agent import parse_identity
    c = parse_identity(said)
    assert c.full_name == "Testy McTestface" and c.dob is not None


def test_synthea_patients_loaded_and_verifiable() -> None:
    from patientflow.dialogue.agent import parse_identity
    from patientflow.identity import verify
    from patientflow.synthetic import PATIENTS
    imported = [p for p in PATIENTS.values() if p.patient_ref.startswith("PT-1")]
    assert len(imported) == 100 and len({p.phone for p in imported}) == 100
    p = PATIENTS["PT-1001"]
    assert verify(p, parse_identity(f"{p.full_name}, born {p.dob:%-d %B %Y}"))


def test_case_number_counts_as_identifier() -> None:
    from patientflow.dialogue.agent import parse_identity
    from patientflow.identity import verify
    from patientflow.synthetic import PATIENTS
    p = PATIENTS["PT-0004"]
    assert verify(p, parse_identity("Shrey Srivastava, my case number is 143"))
    assert not verify(p, parse_identity("Shrey Srivastava, case number 144"))
    assert not verify(p, parse_identity("case number 143"))  # one identifier is never enough


@pytest.mark.parametrize(("said", "ok"), [
    ("Shrey Srivastav case number 143", True), ("shray srivastava, 21st of May 1999", True),
    ("my name is Shrey Shrivastava and my case number is 143", True),
    ("Shrey Srivastav case number 144", False), ("Suresh Srivastav, case number 143", True),
    ("Rahul Srivastava, case number 144", False),
    ("Rahul Sharma, case number 143", False)])
def test_spoken_name_variants(said: str, ok: bool) -> None:
    from patientflow.dialogue.agent import parse_identity
    from patientflow.identity import verify
    from patientflow.synthetic import PATIENTS
    assert verify(PATIENTS["PT-0004"], parse_identity(said)) is ok


@pytest.mark.parametrize("said", ["shrey shrivastava 21st May 1999", "shrey shrivastava twenty first May 1999",
                                  "Shrey Srivastava case number 143"])
def test_name_without_comma(said: str) -> None:
    from patientflow.dialogue.agent import parse_identity
    from patientflow.identity import verify
    from patientflow.synthetic import PATIENTS
    assert verify(PATIENTS["PT-0004"], parse_identity(said))


def test_name_then_case_number_in_two_turns() -> None:
    from patientflow.harness import Env
    from patientflow.synthetic import PATIENTS
    agent = Env().agent(PATIENTS["PT-0004"])
    agent.run(["shrey shrivastava", "my case number is 143", "yes"])
    assert agent.sm.verified


def test_live_voice_call_shows_in_staff_console(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VOICE_DEMO", "1")
    monkeypatch.setenv("CONSOLE_TOKEN", "t")
    client, staff = TestClient(create_app()), {"Authorization": "Bearer t"}
    call = client.post("/voice/start?patient=PT-0004").json()["call_id"]
    assert client.get("/console/calls", headers=staff).json()[0]["call_id"] == call  # visible while live
    client.post(f"/voice/{call}/turn", json={"text": "Shrey Srivastava, case number 143"})
    client.post(f"/voice/{call}/turn", json={"text": "yes"})
    client.post(f"/voice/{call}/turn", json={"text": "yes"})
    client.post(f"/voice/{call}/turn", json={"text": "I've got crushing chest pain"})
    queue = client.get("/console/handovers", headers=staff).json()
    assert queue[0]["call_id"] == call and queue[0]["priority"] == "P1"
    turns = client.get(f"/console/calls/{call}", headers=staff).json()["turns"]
    assert any(t["red_flag"] for t in turns)


def test_promised_callback_lands_in_staff_queue() -> None:
    from patientflow.harness import Env
    from patientflow.synthetic import PATIENTS
    r = Env().agent(PATIENTS["PT-0004"], offline=True).run(
        ["Shrey Srivastava, case number 143", "yes", "yes", "I still get a headache most afternoons"])
    assert r.handover is not None and r.handover.priority == "P3" and r.handover.mode == "callback_ticket"
