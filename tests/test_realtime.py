"""Streaming calls: the agent bridge speaks replies, barge-in interrupts, and the stream needs a signed answer."""

import asyncio

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

pytest.importorskip("pipecat")
from pipecat.frames.frames import (  # noqa: E402
    BotStartedSpeakingFrame,
    InterruptionFrame,
    TranscriptionFrame,
    TTSSpeakFrame,
    VADUserStartedSpeakingFrame,
)
from pipecat.tests.utils import run_test  # noqa: E402

from aftercall.api.app import create_app  # noqa: E402
from aftercall.store import Store  # noqa: E402
from aftercall.voice.realtime import AgentBridge  # noqa: E402
from aftercall.voice.twilio import start_call  # noqa: E402
from tests.test_twilio import post  # noqa: E402


def test_bridge_greets_answers_and_stops_when_caller_talks() -> None:
    store, agent = Store(), start_call("PT-0004", "CA-RT")
    down, _ = asyncio.run(run_test(AgentBridge(agent, store), frames_to_send=[
        TranscriptionFrame("Shrey Srivastava, case number 143", "caller", "now"),
    ]))
    said = [f.text for f in down if isinstance(f, TTSSpeakFrame)]
    assert "automated AI assistant" in said[0] and "case number as 143" in said[1]
    assert not any(isinstance(f, InterruptionFrame) for f in down)  # caller talking while AfterCall is quiet

    # System frames skip the queue, so barge-in runs as its own step: AfterCall speaking, caller starts talking
    down, _ = asyncio.run(run_test(AgentBridge(agent, store), frames_to_send=[
        BotStartedSpeakingFrame(), VADUserStartedSpeakingFrame()]))
    assert any(isinstance(f, InterruptionFrame) for f in down)
    assert agent.turns[-1].interrupted
    assert store.calls()[0][1].call_id == "CA-RT"  # staff see the streaming call


def test_emergency_advice_cannot_be_interrupted(monkeypatch: pytest.MonkeyPatch) -> None:
    from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

    async def ignore(*_: object) -> None: ...
    monkeypatch.setattr(FrameProcessor, "process_frame", ignore)
    monkeypatch.setattr(FrameProcessor, "push_frame", ignore)
    cut: list[bool] = []

    async def interrupt(_: object) -> None:
        cut.append(True)
    monkeypatch.setattr(FrameProcessor, "broadcast_interruption", interrupt)

    async def caller_talks_over(said: str) -> int:
        agent = start_call("PT-0004", "CA-999")
        agent.handle(said)
        bridge, turns = AgentBridge(agent, Store()), len(agent.turns)
        for f in (BotStartedSpeakingFrame(), VADUserStartedSpeakingFrame(), TranscriptionFrame("ow", "caller", "now")):
            await bridge.process_frame(f, FrameDirection.DOWNSTREAM)
        return len(agent.turns) - turns
    assert asyncio.run(caller_talks_over("I have crushing chest pain")) == 0 and not cut  # 999 advice plays in full
    assert asyncio.run(caller_talks_over("hello")) > 0 and cut  # anything else can be interrupted


def test_answer_connects_media_stream_and_stream_needs_its_token(monkeypatch: pytest.MonkeyPatch) -> None:
    for k, v in {"TWILIO_AUTH_TOKEN": "tok", "PUBLIC_URL": "https://example.test", "REALTIME": "1"}.items():
        monkeypatch.setenv(k, v)
    client = TestClient(create_app())
    r = post(client, "/twilio/answer?patient=PT-0004", {"CallSid": "CA9"})
    assert '<Stream url="wss://example.test/twilio/stream">' in r.text and 'name="token"' in r.text
    with client.websocket_connect("/twilio/stream") as ws:
        ws.send_json({"event": "connected"})
        ws.send_json({"event": "start", "start": {"streamSid": "MZ1", "callSid": "CA9",
                                                   "customParameters": {"token": "forged"}}})
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_text()
    assert closed.value.code == 1008
