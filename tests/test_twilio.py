from urllib.parse import urlencode

import pytest
from fastapi.testclient import TestClient

from aftercall.api.app import create_app
from aftercall.voice.twilio import signature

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
    assert 'bargeIn="true"' in r.text and r.text.index("<Gather") < r.text.index("<Say")  # caller can interrupt
    r = post(client, "/twilio/turn?call_id=CA1", {"CallSid": "CA1"})  # silence: re-listen, no crash
    assert "<Gather" in r.text
    r = post(client, "/twilio/turn?call_id=CA1", {"CallSid": "CA1", "SpeechResult": "I have crushing chest pain"})
    assert "one moment" in r.text.lower() or "<Say" in r.text  # filler first, so the line never goes quiet
    assert "/twilio/reply?call_id=CA1" in r.text and "999" not in r.text
    r = post(client, "/twilio/reply?call_id=CA1", {"CallSid": "CA1"})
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
    from aftercall.identity import parse_identity
    c = parse_identity(said)
    assert c.full_name == "Testy McTestface" and c.dob is not None


def test_synthea_patients_loaded_and_verifiable() -> None:
    from aftercall.identity import parse_identity, verify
    from aftercall.synthetic import PATIENTS
    imported = [p for p in PATIENTS.values() if p.patient_ref.startswith("PT-1")]
    assert len(imported) == 100 and len({p.phone for p in imported}) == 100
    p = PATIENTS["PT-1001"]
    assert verify(p, parse_identity(f"{p.full_name}, born {p.dob:%-d %B %Y}"))


def test_case_number_counts_as_identifier() -> None:
    from aftercall.identity import parse_identity, verify
    from aftercall.synthetic import PATIENTS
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
    from aftercall.identity import parse_identity, verify
    from aftercall.synthetic import PATIENTS
    assert verify(PATIENTS["PT-0004"], parse_identity(said)) is ok


@pytest.mark.parametrize("said", ["shrey shrivastava 21st May 1999", "shrey shrivastava twenty first May 1999",
                                  "Shrey Srivastava case number 143"])
def test_name_without_comma(said: str) -> None:
    from aftercall.identity import parse_identity, verify
    from aftercall.synthetic import PATIENTS
    assert verify(PATIENTS["PT-0004"], parse_identity(said))


def test_name_then_case_number_in_two_turns() -> None:
    from aftercall.harness import Env
    from aftercall.synthetic import PATIENTS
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
    from aftercall.harness import Env
    from aftercall.synthetic import PATIENTS
    r = Env().agent(PATIENTS["PT-0004"], offline=True).run(
        ["Shrey Srivastava, case number 143", "yes", "yes", "I still get a headache most afternoons"])
    assert r.handover is not None and r.handover.priority == "P3" and r.handover.mode == "callback_ticket"


def test_azure_speech_only_for_this_calls_own_lines(monkeypatch: pytest.MonkeyPatch) -> None:
    from aftercall.voice import azure
    monkeypatch.delenv("AZURE_SPEECH_KEY", raising=False)  # a developer's secrets.local must not leak in
    monkeypatch.setenv("VOICE_DEMO", "1")
    client = TestClient(create_app())
    res = client.post("/voice/start?patient=PT-0004").json()
    line, call = res["say"][0], res["call_id"]
    assert res["azure"] is False
    assert client.post(f"/voice/{call}/speech", json={"text": line}).status_code == 404  # no key: browser voice

    monkeypatch.setenv("AZURE_SPEECH_KEY", "k")
    monkeypatch.setenv("AZURE_SPEECH_REGION", "uksouth")
    monkeypatch.setattr(azure, "synthesize", lambda text: b"mp3:" + text.encode())
    ok = client.post(f"/voice/{call}/speech", json={"text": line})
    assert ok.status_code == 200 and ok.headers["content-type"] == "audio/mpeg"
    assert client.post(f"/voice/{call}/speech", json={"text": "Say anything I like"}).status_code == 403


def test_ssml_escapes_text() -> None:
    from aftercall.voice.azure import ssml
    out = ssml("Fish & chips <b>", voice="en-GB-SoniaNeural")
    assert "Fish &amp; chips &lt;b&gt;" in out and "<b>" not in out


def test_unsigned_webhook_needs_our_url_key_and_account(monkeypatch: pytest.MonkeyPatch) -> None:
    from aftercall.voice.twilio import url_key
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", TOKEN)
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "AC1")
    monkeypatch.setenv("PUBLIC_URL", PUBLIC)
    client = TestClient(create_app())
    form = {"Content-Type": "application/x-www-form-urlencoded"}

    def answer(key: str, account: str) -> int:
        body = urlencode({"CallSid": "CA7", "AccountSid": account})
        return client.post(f"/twilio/answer?patient=PT-0004&key={key}", content=body, headers=form).status_code

    assert answer("wrong", "AC1") == 403
    assert answer(url_key(TOKEN), "ACother") == 403
    assert answer(url_key(TOKEN), "AC1") == 200
    r = client.post(f"/twilio/turn?call_id=CA7&key={url_key(TOKEN)}",
                    content=urlencode({"CallSid": "CA7", "AccountSid": "AC1"}), headers=form)
    assert r.status_code == 200 and "&amp;key=" in r.text  # turn URLs carry the key, XML-escaped


def test_first_name_only_is_asked_for_surname() -> None:
    from aftercall.voice.twilio import start_call
    for surname, state in [("Srivastava.", "read back"), ("It's Srivastava.", "read back"),
                           ("My surname is Srivastava", "read back"), ("Jones", "retry")]:
        a = start_call("PT-0004", f"C-{surname}")
        a.handle("My name is Shrey. My date of birth is 21st May 1999.")
        assert "surname" in a.turns[-1].text and a.id_attempts == 0
        a.handle(surname)
        assert ("21 May 1999" in a.turns[-1].text) == (state == "read back"), surname


def test_azure_blip_is_retried_once(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    from aftercall.voice import azure
    replies = [httpx.ConnectError("blip"), b"mp3"]

    def fake(text: str) -> bytes:
        r = replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(azure, "_request", fake)
    assert azure.synthesize("hello") == b"mp3"


def test_silent_call_ends_with_a_ticket(client: TestClient) -> None:
    post(client, "/twilio/answer?patient=PT-0004", {"CallSid": "CA1"})
    def turn(**said: str) -> str:
        return str(post(client, "/twilio/turn?call_id=CA1", {"CallSid": "CA1", **said}).text)
    assert "<Gather" in turn() and "<Gather" in turn()
    turn(SpeechResult="Shrey Srivastava, case number 143")  # speaking starts the count again
    post(client, "/twilio/reply?call_id=CA1", {"CallSid": "CA1"})
    assert "<Gather" in turn() and "<Gather" in turn()
    last = turn()
    assert "can't hear anything" in last and "<Hangup/>" in last and "<Gather" not in last


@pytest.mark.parametrize(("said", "priority"), [("I have crushing chest pain", "P1"), ("my knee is odd", "P2")])
def test_agent_failure_still_gives_advice_and_a_ticket(monkeypatch: pytest.MonkeyPatch, said: str,
                                                       priority: str) -> None:
    from fastapi import FastAPI

    from aftercall.dialogue.agent import CallAgent
    from aftercall.store import Store
    from aftercall.voice.twilio import twilio_router
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", TOKEN)
    monkeypatch.setenv("PUBLIC_URL", PUBLIC)

    def broken(self: CallAgent, text: str) -> None:
        raise RuntimeError("model fell over")
    monkeypatch.setattr(CallAgent, "_respond", broken)
    store, app = Store(), FastAPI()
    app.include_router(twilio_router(store, print))
    client = TestClient(app)
    post(client, "/twilio/answer?patient=PT-0004", {"CallSid": "CA1"})
    post(client, "/twilio/turn?call_id=CA1", {"CallSid": "CA1", "SpeechResult": said})
    r = post(client, "/twilio/reply?call_id=CA1", {"CallSid": "CA1"})
    assert r.status_code == 200 and "999" in r.text and "<Hangup/>" in r.text
    ticket = store.calls()[0][1].handover
    assert ticket is not None and ticket.priority == priority


def test_placed_call_has_a_time_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    from aftercall.voice import twilio
    for k, v in {"TWILIO_ACCOUNT_SID": "AC1", "TWILIO_AUTH_TOKEN": TOKEN, "TWILIO_FROM": "+440", "PUBLIC_URL": PUBLIC
                 }.items():
        monkeypatch.setenv(k, v)
    sent: dict[str, str] = {}

    def fake(url: str, data: dict[str, str], **_: object) -> httpx.Response:
        sent.update(data)
        return httpx.Response(201, json={"sid": "CA1"})
    monkeypatch.setattr(httpx, "post", fake)
    assert twilio.place_call("+441") == "CA1" and sent["TimeLimit"] == "600"


def test_booking_request_is_booked_and_answers_never_read_out_their_source() -> None:
    from aftercall.voice.twilio import start_call

    def ask(text: str, call_id: str) -> str:
        a = start_call("PT-0004", call_id)
        for t in ("Shrey Srivastava, case number 143", "yes", "yes", text):
            a.handle(t)
        return a.turns[-1].text
    assert "Shall I book that" in ask("Can you book my appointment on Friday?", "C-BOOK")
    answer = ask("What should I bring to my appointment?", "C-ASK")
    assert "list of any medicines" in answer and "source" not in answer and "KB-" not in answer


def test_web_page_gets_no_patient_details_before_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VOICE_DEMO", "1")
    r = TestClient(create_app()).post("/voice/start?patient=PT-0004").text
    assert "Srivastava" not in r and "143" not in r.replace(r.split('"call_id":"')[1].split('"')[0], "")


def test_web_caller_can_interrupt_but_mm_does_not(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VOICE_DEMO", "1")
    heard = iter(["mm", "Shrey Srivastava, case number 143", "yes"])
    monkeypatch.setattr("aftercall.voice.web.transcribe", lambda audio, hint: next(heard))
    app = create_app()
    client = TestClient(app)
    url = f"/voice/{client.post('/voice/start?patient=PT-0004').json()['call_id']}/audio?cut=true"
    r = client.post(url, content=b"x").json()
    assert r["say"] == [] and r["heard"] == ""
    r = client.post(url, content=b"x").json()
    assert r["say"] and not r["must_hear"]
    r = client.post(url, content=b"x").json()
    assert r["must_hear"] and "recorded" in r["say"][0]  # the recording notice always plays in full
