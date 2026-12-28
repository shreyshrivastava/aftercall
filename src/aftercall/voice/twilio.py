"""Real phone calls over Twilio. Twilio does speech-to-text (<Gather input="speech">) and text-to-speech (<Say>);
each caller turn is one webhook that runs the same CallAgent the evals use.
With REALTIME=1 the answer webhook instead connects the call to a Media Stream (voice/realtime.py): continuous
audio, barge-in, Azure voice. The turn-based webhooks stay as the fallback that needs no extra services."""

import base64
import hashlib
import hmac
import os
import secrets
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from urllib.parse import parse_qsl
from xml.sax.saxutils import escape

import httpx
from fastapi import APIRouter, HTTPException, Request, Response, WebSocket
from fastapi.concurrency import run_in_threadpool

from aftercall.dialogue.agent import CallAgent
from aftercall.dialogue.machine import State
from aftercall.dialogue.scripts import GREETING, NO_REPLY, SYSTEM_FAULT
from aftercall.log import correlation_id, event
from aftercall.safety.engine import Risk, rule_check
from aftercall.synthetic import PATIENTS

VOICE = 'voice="Polly.Amy-Neural" language="en-GB"'
# Said straight away while the agent thinks, so the caller knows the line is still alive. Rotated per turn.
FILLERS = ("Thanks, one moment.", "Okay, let me just check that.", "Right, bear with me a second.", "Mm-hm, one sec.")


if TYPE_CHECKING:
    from aftercall.store import Store


def signature(token: str, url: str, params: dict[str, str]) -> str:
    """Twilio request signature: HMAC-SHA1 over the full URL plus sorted POST params, base64."""
    data = url + "".join(k + v for k, v in sorted(params.items()))
    return base64.b64encode(hmac.new(token.encode(), data.encode(), hashlib.sha1).digest()).decode()


def url_key(token: str) -> str:
    """Secret we put in our own webhook URLs: proves a request comes from a call we set up, when Twilio sends
    no X-Twilio-Signature (seen on some accounts). Derived from the Auth Token, so nothing extra to store."""
    return hmac.new(token.encode(), b"aftercall-webhook", hashlib.sha256).hexdigest()[:32]


def twiml(agent: CallAgent, said_from: int) -> str:
    lines = "".join(f"<Say {VOICE}>{escape(t.text)}</Say>"
                    for t in agent.turns[said_from:] if t.speaker == "agent")
    if agent.sm.state is State.CLOSED:
        return f"<Response>{lines}<Hangup/></Response>"
    base = os.environ.get("PUBLIC_URL", "").rstrip("/")  # absolute: Twilio has nothing to resolve
    turn = f"{base}/twilio/turn?call_id={agent.call_id}&key={url_key(os.environ.get('TWILIO_AUTH_TOKEN', ''))}"
    # Say inside Gather + bargeIn: Twilio listens while AfterCall talks and cuts it off when the caller speaks.
    # Closing lines (999 advice, goodbyes) stay outside, above, so they always play in full.
    # speechTimeout=auto is Twilio's own endpointing; Redirect re-listens when the caller says nothing.
    return (f'<Response><Gather input="speech" language="en-GB" speechTimeout="auto" bargeIn="true" '
            f'action="{escape(turn)}">{lines}</Gather><Redirect method="POST">{escape(turn)}</Redirect></Response>')


def start_call(patient: str, call_id: str) -> CallAgent:
    """A live call that has just been answered: greeting said, waiting for the caller."""
    from aftercall.harness import Env  # late import: harness pulls in the mock API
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


def record(store: "Store", agent: CallAgent) -> None:
    """Save the call so far where the staff console reads calls, so staff see it while it is live."""
    store.save_call(agent.p.patient_ref, agent.snapshot())


def twilio_router(store: "Store") -> APIRouter:
    router = APIRouter(prefix="/twilio")
    calls: dict[str, CallAgent] = {}  # shortcut: in-memory, one process; move to Redis/Postgres for >1 worker
    streams: dict[str, CallAgent] = {}  # one-time token -> call, issued only from a signed /answer
    thinking: dict[str, tuple[Future[None], int]] = {}  # call -> agent working on the caller's words
    silent: dict[str, int] = {}  # call -> silent turns in a row
    workers = ThreadPoolExecutor(max_workers=8)  # the model call blocks; runs while the filler plays

    def token() -> str:
        return os.environ.get("TWILIO_AUTH_TOKEN", "")

    async def verified(request: Request) -> dict[str, str]:
        token, public = os.environ.get("TWILIO_AUTH_TOKEN", ""), os.environ.get("PUBLIC_URL", "")
        params = dict(parse_qsl((await request.body()).decode()))
        url = public.rstrip("/") + request.url.path + (f"?{request.url.query}" if request.url.query else "")
        given = request.headers.get("X-Twilio-Signature")
        if not token or not public:
            raise HTTPException(403, "Twilio not configured")
        if given is not None:
            ok = hmac.compare_digest(signature(token, url, params), given)
        else:  # unsigned: only our own URL key, and only for our account
            ok = (hmac.compare_digest(request.query_params.get("key", ""), url_key(token))
                  and params.get("AccountSid") == os.environ.get("TWILIO_ACCOUNT_SID"))
        if not ok:
            event("twilio_webhook_rejected", signed=given is not None)
            raise HTTPException(403, "invalid Twilio signature")
        return params

    @router.post("/answer")
    async def answer(request: Request, patient: str = "PT-0001") -> Response:
        params = await verified(request)
        call_id = params.get("CallSid", "")
        agent = start_call(patient, call_id)
        calls[call_id] = agent
        record(store, agent)
        event("twilio_call_answered", call_id=call_id)
        if os.environ.get("REALTIME") == "1":
            calls.pop(call_id)
            token = secrets.token_urlsafe(24)
            streams[token] = agent
            ws = os.environ["PUBLIC_URL"].rstrip("/").replace("https://", "wss://", 1) + "/twilio/stream"
            return Response(f'<Response><Connect><Stream url="{escape(ws)}"><Parameter name="token" '
                            f'value="{token}"/></Stream></Connect></Response>', media_type="application/xml")
        return Response(twiml(agent, 0), media_type="application/xml")

    @router.post("/turn")
    async def turn(request: Request, call_id: str) -> Response:
        params = await verified(request)
        agent = calls.get(call_id)
        if agent is None:
            return Response("<Response><Hangup/></Response>", media_type="application/xml")
        correlation_id.set(call_id)
        start = len(agent.turns)
        speech = params.get("SpeechResult", "").strip()
        if not speech:  # silence: re-listen, but never forever (voicemail, or a phone left on the side)
            silent[call_id] = silent.get(call_id, 0) + 1
            if silent[call_id] >= 3:
                agent.end_early(NO_REPLY, "no reply on the call")
                record(store, agent)
                calls.pop(call_id)
                silent.pop(call_id)
            return Response(twiml(agent, start), media_type="application/xml")
        silent.pop(call_id, None)
        thinking[call_id] = (workers.submit(agent.handle, speech), start)
        reply = f"{os.environ['PUBLIC_URL'].rstrip('/')}/twilio/reply?call_id={call_id}&key={url_key(token())}"
        filler = FILLERS[len(agent.turns) % len(FILLERS)]
        return Response(f"<Response><Say {VOICE}>{filler}</Say><Redirect method=\"POST\">{escape(reply)}</Redirect>"
                        "</Response>", media_type="application/xml")

    @router.post("/reply")
    async def reply(request: Request, call_id: str) -> Response:
        """Twilio comes here after the filler; the agent has usually finished thinking by then."""
        await verified(request)
        agent, job = calls.get(call_id), thinking.pop(call_id, None)
        if agent is None or job is None:
            return Response("<Response><Hangup/></Response>", media_type="application/xml")
        future, start = job
        correlation_id.set(call_id)
        try:
            await run_in_threadpool(future.result, 10)  # Twilio itself gives up at about 15 s
        except Exception as e:  # whatever broke, the caller still hears 999/111 advice and staff get a ticket
            event("agent_failed", call_id=call_id, error=type(e).__name__)
            risk = rule_check(agent.turns[start].text) if len(agent.turns) > start else Risk.NONE
            agent.end_early(SYSTEM_FAULT, "system fault during the call", Risk.URGENT if risk is Risk.NONE else risk)
        record(store, agent)
        if agent.sm.state is State.CLOSED:
            calls.pop(call_id)
        return Response(twiml(agent, start), media_type="application/xml")

    @router.websocket("/stream")
    async def stream(websocket: WebSocket) -> None:
        from pipecat.runner.utils import parse_telephony_websocket

        from aftercall.voice.realtime import run_stream  # optional 'realtime' dependency group
        await websocket.accept()
        _, data = await parse_telephony_websocket(websocket)
        agent = streams.pop(str(data.get("body", {}).get("token", "")), None)
        if agent is None:  # no token from a signed /answer: not a call we placed
            await websocket.close(code=1008)
            return
        await run_stream(websocket, agent, store, str(data["stream_id"]), str(data["call_id"]))

    return router


def place_call(to: str, patient: str = "PT-0004") -> str:
    """Dial `to` from your Twilio number; Twilio then fetches /twilio/answer. Returns the CallSid."""
    sid, token = os.environ["TWILIO_ACCOUNT_SID"], os.environ["TWILIO_AUTH_TOKEN"]
    if not sid.startswith("AC"):
        raise SystemExit("TWILIO_ACCOUNT_SID must be your Account SID (starts with AC, on the Twilio Console home "
                         "page), not an API key (SK...).")
    r = httpx.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls.json", auth=(sid, token), data={
        "To": to, "From": os.environ["TWILIO_FROM"],
        "Url": f"{os.environ['PUBLIC_URL'].rstrip('/')}/twilio/answer?patient={patient}&key={url_key(token)}",
        "TimeLimit": "600",  # seconds: a stuck call can't run up the bill
    }, timeout=10)
    if r.is_error:  # Twilio's message says what is wrong: unverified number, geo permission, bad token
        raise SystemExit(f"Twilio refused the call ({r.status_code}): {r.json().get('message', r.text)}")
    return str(r.json()["sid"])


if __name__ == "__main__":
    import sys
    print(place_call(sys.argv[1], *sys.argv[2:3]))
