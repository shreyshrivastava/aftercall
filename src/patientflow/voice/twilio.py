"""Real phone calls over Twilio. Twilio does speech-to-text (<Gather input="speech">) and text-to-speech (<Say>);
each caller turn is one webhook that runs the same CallAgent the evals use.
shortcut: turn-based webhooks (~1-2 s extra per turn, no barge-in), move to Twilio Media Streams + streaming STT/TTS
when latency matters."""

import base64
import hashlib
import hmac
import os
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qsl
from xml.sax.saxutils import escape

import httpx
from fastapi import APIRouter, HTTPException, Request, Response

from patientflow.dialogue.agent import GREETING, CallAgent, CallResult
from patientflow.dialogue.machine import State
from patientflow.log import correlation_id, event
from patientflow.synthetic import PATIENTS

VOICE = 'voice="Polly.Amy-Neural" language="en-GB"'


def signature(token: str, url: str, params: dict[str, str]) -> str:
    """Twilio request signature: HMAC-SHA1 over the full URL plus sorted POST params, base64."""
    data = url + "".join(k + v for k, v in sorted(params.items()))
    return base64.b64encode(hmac.new(token.encode(), data.encode(), hashlib.sha1).digest()).decode()


def twiml(agent: CallAgent, said_from: int) -> str:
    lines = "".join(f"<Say {VOICE}>{escape(t.text)}</Say>"
                    for t in agent.turns[said_from:] if t.speaker == "agent")
    if agent.sm.state is State.CLOSED:
        return f"<Response>{lines}<Hangup/></Response>"
    turn = f"/twilio/turn?call_id={agent.call_id}"
    # speechTimeout=auto is Twilio's own endpointing; Redirect re-listens when the caller says nothing.
    return (f'<Response>{lines}<Gather input="speech" language="en-GB" speechTimeout="auto" action="{turn}"/>'
            f'<Redirect method="POST">{escape(turn)}</Redirect></Response>')


def start_call(patient: str, call_id: str) -> CallAgent:
    """A live call that has just been answered: greeting said, waiting for the caller."""
    from patientflow.harness import Env  # late import: harness pulls in the mock API
    if patient not in PATIENTS:
        raise HTTPException(404, "unknown patient")
    now = datetime.now(UTC)
    # Live calls get two weeks of clinic slots from tomorrow, not the fixed test week.
    tomorrow = (now + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
    agent = Env(n_slots=80, start=tomorrow).agent(PATIENTS[patient], call_id=call_id, now=now)
    correlation_id.set(call_id)
    agent.sm.to(State.IDENTITY_VERIFICATION, "answered")
    agent.say(GREETING)
    return agent


def record(log: list[tuple[str, CallResult]], agent: CallAgent) -> None:
    """Put the live call (newest first) where the staff console reads calls, replacing its previous state."""
    log[:] = [(agent.p.patient_ref, agent.snapshot())] + [x for x in log if x[1].call_id != agent.call_id]


def twilio_router(log: list[tuple[str, CallResult]] | None = None) -> APIRouter:
    log = [] if log is None else log
    router = APIRouter(prefix="/twilio")
    calls: dict[str, CallAgent] = {}  # shortcut: in-memory, one process; move to Redis/Postgres for >1 worker

    async def verified(request: Request) -> dict[str, str]:
        token, public = os.environ.get("TWILIO_AUTH_TOKEN", ""), os.environ.get("PUBLIC_URL", "")
        params = dict(parse_qsl((await request.body()).decode()))
        url = public.rstrip("/") + request.url.path + (f"?{request.url.query}" if request.url.query else "")
        given = request.headers.get("X-Twilio-Signature", "")
        if not token or not public or not hmac.compare_digest(signature(token, url, params), given):
            raise HTTPException(403, "invalid Twilio signature")
        return params

    @router.post("/answer")
    async def answer(request: Request, patient: str = "PT-0001") -> Response:
        params = await verified(request)
        call_id = params.get("CallSid", "")
        agent = start_call(patient, call_id)
        calls[call_id] = agent
        record(log, agent)
        event("twilio_call_answered", call_id=call_id)
        return Response(twiml(agent, 0), media_type="application/xml")

    @router.post("/turn")
    async def turn(request: Request, call_id: str) -> Response:
        params = await verified(request)
        agent = calls.get(call_id)
        if agent is None:
            return Response("<Response><Hangup/></Response>", media_type="application/xml")
        correlation_id.set(call_id)
        start = len(agent.turns)
        if speech := params.get("SpeechResult", "").strip():
            agent.handle(speech)
            record(log, agent)
        if agent.sm.state is State.CLOSED:
            calls.pop(call_id)
        return Response(twiml(agent, start), media_type="application/xml")

    return router


def place_call(to: str, patient: str = "PT-0001") -> str:
    """Dial `to` from your Twilio number; Twilio then fetches /twilio/answer. Returns the CallSid."""
    sid, token = os.environ["TWILIO_ACCOUNT_SID"], os.environ["TWILIO_AUTH_TOKEN"]
    r = httpx.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls.json", auth=(sid, token), data={
        "To": to, "From": os.environ["TWILIO_FROM"],
        "Url": f"{os.environ['PUBLIC_URL'].rstrip('/')}/twilio/answer?patient={patient}"}, timeout=10)
    r.raise_for_status()
    return str(r.json()["sid"])


if __name__ == "__main__":
    import sys
    print(place_call(sys.argv[1], *sys.argv[2:3]))
