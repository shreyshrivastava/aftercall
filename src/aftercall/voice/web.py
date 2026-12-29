"""Talk to AfterCall in the browser. The page records the caller; Whisper on this Mac turns it into text
(audio never leaves the machine); replies are read aloud by Azure Neural voices when configured, else by the browser.
Same CallAgent as phone calls.
Local demo only: enabled with VOICE_DEMO=1."""

import os
import tempfile
import uuid
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from threading import Lock

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field

from aftercall.dialogue.agent import CallAgent
from aftercall.dialogue.machine import State
from aftercall.log import correlation_id
from aftercall.store import Store
from aftercall.voice import azure
from aftercall.voice.pipeline import is_backchannel
from aftercall.voice.twilio import record, start_call

PAGE = Path(__file__).parent / "static" / "voice.html"
WHISPER = os.environ.get("WHISPER_MODEL", "mlx-community/whisper-large-v3-mlx")


# Speech to text
def transcribe(audio: bytes, hint: str | None) -> str:
    """Local Whisper. The hint (the patient we are calling) biases spelling of names it has never seen."""
    import mlx_whisper  # optional 'voice' dependency group, Apple Silicon only
    with tempfile.NamedTemporaryFile(suffix=".webm") as f:
        f.write(audio)
        f.flush()
        out = mlx_whisper.transcribe(f.name, path_or_hf_repo=WHISPER, language="en", initial_prompt=hint,
                                     condition_on_previous_text=False)
    # Given only noise, Whisper makes words up (often the hint itself). Measured: speech scores up to 0.2, noise 0.45+.
    return "".join(s["text"] for s in out["segments"] if s["no_speech_prob"] < 0.4).strip()


def hint_for(agent: CallAgent) -> str | None:
    if agent.sm.verified:
        return None  # the name is only needed until we know who it is
    # Name only: never hint the DOB or case number, or Whisper could "hear" the answer and pass the check.
    return f"{agent.p.full_name}. My date of birth is... My case number is..."


class TurnIn(BaseModel):
    text: str = Field(max_length=500)


def web_voice_router(store: Store, opt_out: Callable[[str], object]) -> APIRouter:
    router = APIRouter(prefix="/voice")
    calls: dict[str, CallAgent] = {}  # shortcut: in-memory demo sessions, never used for real patients
    locks: defaultdict[str, Lock] = defaultdict(Lock)  # one thing at a time per call, so a hang-up waits its turn
    spoken: dict[str, set[str]] = {}  # lines each call may have voiced: the speech endpoint is no open TTS proxy

    def enabled() -> None:
        if os.environ.get("VOICE_DEMO") != "1":
            raise HTTPException(404)

    def reply(agent: CallAgent, start: int) -> dict[str, object]:
        record(store, agent, opt_out)
        ended = agent.sm.state is State.CLOSED
        if ended:
            calls.pop(agent.call_id, None)
        say = [t.text for t in agent.turns[start:] if t.speaker == "agent"]
        spoken.setdefault(agent.call_id, set()).update(say)
        return {"azure": azure.configured(), "call_id": agent.call_id, "ended": ended, "state": agent.sm.state,
                "must_hear": agent.pending == "consent",  # no agreeing to recording before hearing about it
                "say": say}

    @router.get("", response_class=HTMLResponse)
    def page() -> str:
        enabled()
        return PAGE.read_text()

    # Start a call
    @router.post("/start")
    def start(patient: str = "PT-0001") -> dict[str, object]:
        enabled()
        agent = start_call(patient, f"WEB-{uuid.uuid4().hex[:8]}")
        calls[agent.call_id] = agent
        return reply(agent, 0)

    @router.post("/{call_id}/turn")
    def turn(call_id: str, body: TurnIn) -> dict[str, object]:
        enabled()
        agent = calls.get(call_id)
        if agent is None:
            raise HTTPException(404, "call ended")
        correlation_id.set(call_id)
        start = len(agent.turns)
        with locks[call_id]:
            if body.text.strip():
                agent.handle(body.text.strip())
        return reply(agent, start)

    # End the call
    @router.post("/{call_id}/hangup", status_code=204)
    def hangup(call_id: str) -> None:
        enabled()
        spoken.pop(call_id, None)
        if agent := calls.pop(call_id, None):
            correlation_id.set(call_id)
            with locks[call_id]:  # let AfterCall finish with the caller's last words first: they may be an emergency
                agent.hang_up()
            record(store, agent, opt_out)

    @router.post("/{call_id}/audio")
    async def audio(call_id: str, request: Request, cut: bool = False) -> dict[str, object]:
        enabled()
        agent = calls.get(call_id)
        if agent is None:
            raise HTTPException(404, "call ended")
        body = await request.body()
        if not 0 < len(body) <= 5_000_000:
            raise HTTPException(413, "audio missing or too long")
        correlation_id.set(call_id)
        start = len(agent.turns)

        def hear() -> str:
            with locks[call_id]:
                heard = transcribe(body, hint_for(agent))
                if cut and is_backchannel(heard):  # "mm" over AfterCall is not a reply: the page says its line again
                    return ""
                if cut and heard:  # staff see that the patient did not hear all of it
                    agent.turns[-1].interrupted = True
                if heard:
                    agent.handle(heard)
                return heard
        heard = await run_in_threadpool(hear)  # speech-to-text and the model both block
        return {**reply(agent, start), "heard": heard}

    # Text to speech
    @router.post("/{call_id}/speech")
    async def speech(call_id: str, body: TurnIn) -> Response:
        """Natural voice for one of AfterCall's own lines in this call."""
        enabled()
        if not azure.configured():
            raise HTTPException(404, "Azure speech not configured")
        if body.text not in spoken.get(call_id, set()):
            raise HTTPException(403, "not a line from this call")
        try:
            mp3 = await run_in_threadpool(azure.synthesize, body.text)
        except httpx.HTTPError as e:
            raise HTTPException(502, "Azure speech failed") from e
        return Response(mp3, media_type="audio/mpeg")

    return router
