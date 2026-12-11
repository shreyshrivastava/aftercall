"""Talk to AfterCall in the browser. The page records the caller; Whisper on this Mac turns it into text
(audio never leaves the machine); the browser reads replies aloud. Same CallAgent as phone calls.
Local demo only: enabled with VOICE_DEMO=1."""

import os
import tempfile
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from patientflow.dialogue.agent import CallAgent, CallResult
from patientflow.dialogue.machine import State
from patientflow.log import correlation_id
from patientflow.voice.twilio import record, start_call

PAGE = Path(__file__).parent / "static" / "voice.html"
WHISPER = os.environ.get("WHISPER_MODEL", "mlx-community/whisper-large-v3-mlx")


def transcribe(audio: bytes, hint: str) -> str:
    """Local Whisper. The hint (the patient we are calling) biases spelling of names it has never seen."""
    import mlx_whisper  # type: ignore[import-untyped]  # optional 'voice' dependency group, Apple Silicon only
    with tempfile.NamedTemporaryFile(suffix=".webm") as f:
        f.write(audio)
        f.flush()
        out = mlx_whisper.transcribe(f.name, path_or_hf_repo=WHISPER, language="en", initial_prompt=hint,
                                     condition_on_previous_text=False)
    return str(out["text"]).strip()


def hint_for(agent: CallAgent) -> str:
    # Name only: never hint the DOB or case number, or Whisper could "hear" the answer and pass the check.
    return f"{agent.p.full_name}. My date of birth is... My case number is..."


class TurnIn(BaseModel):
    text: str = Field(max_length=500)


def web_voice_router(log: list[tuple[str, CallResult]] | None = None) -> APIRouter:
    log = [] if log is None else log
    router = APIRouter(prefix="/voice")
    calls: dict[str, CallAgent] = {}  # shortcut: in-memory demo sessions, never used for real patients

    def enabled() -> None:
        if os.environ.get("VOICE_DEMO") != "1":
            raise HTTPException(404)

    def reply(agent: CallAgent, start: int) -> dict[str, object]:
        record(log, agent)
        ended = agent.sm.state is State.CLOSED
        if ended:
            calls.pop(agent.call_id, None)
        return {"call_id": agent.call_id, "ended": ended, "state": agent.sm.state,
                "patient": {"name": agent.p.full_name, "dob": agent.p.dob.strftime("%-d %B %Y"),
                            "case_number": agent.p.case_number},
                "say": [t.text for t in agent.turns[start:] if t.speaker == "agent"]}

    @router.get("", response_class=HTMLResponse)
    def page() -> str:
        enabled()
        return PAGE.read_text()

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
        if body.text.strip():
            agent.handle(body.text.strip())
        return reply(agent, start)

    @router.post("/{call_id}/audio")
    async def audio(call_id: str, request: Request) -> dict[str, object]:
        enabled()
        agent = calls.get(call_id)
        if agent is None:
            raise HTTPException(404, "call ended")
        body = await request.body()
        if not 0 < len(body) <= 5_000_000:
            raise HTTPException(413, "audio missing or too long")
        heard = await run_in_threadpool(transcribe, body, hint_for(agent))
        correlation_id.set(call_id)
        start = len(agent.turns)
        if heard:
            agent.handle(heard)
        return {**reply(agent, start), "heard": heard}

    return router
