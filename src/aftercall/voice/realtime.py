"""Streaming phone calls: Twilio Media Streams -> Pipecat -> the same CallAgent -> natural voice back.

Unlike the turn-by-turn webhooks, audio flows both ways continuously, so AfterCall stops talking the moment
the caller speaks (barge-in) and replies start as soon as the first sentence is ready.

    caller audio -> Silero VAD -> speech-to-text -> AgentBridge (CallAgent, safety, state machine) -> Azure TTS
                     |  caller starts talking while AfterCall speaks: interrupt playback  |

Speech-to-text: Azure (uksouth) when AZURE_SPEECH_KEY is set, else local Whisper on this Mac.
Text-to-speech: Azure Neural voice (required). Optional 'realtime' dependency group.
"""

import asyncio
import os

from fastapi import WebSocket
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    BotStoppedSpeakingFrame,
    EndFrame,
    Frame,
    StartFrame,
    TranscriptionFrame,
    TTSSpeakFrame,
    VADUserStartedSpeakingFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.audio.vad_processor import VADProcessor
from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
from pipecat.serializers.twilio import TwilioFrameSerializer
from pipecat.transcriptions.language import Language
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport

from aftercall.dialogue.agent import CallAgent
from aftercall.dialogue.machine import State
from aftercall.log import correlation_id, event
from aftercall.store import Store
from aftercall.voice import azure


class AgentBridge(FrameProcessor):
    """Feeds final transcripts to the CallAgent and speaks its replies; cuts AfterCall off when the caller talks."""

    def __init__(self, agent: CallAgent, store: Store) -> None:
        super().__init__()
        self.agent, self.store, self.bot_speaking = agent, store, False

    async def say_new(self, start: int) -> None:
        for t in self.agent.turns[start:]:
            if t.speaker == "agent":
                await self.push_frame(TTSSpeakFrame(t.text))
        self.store.save_call(self.agent.p.patient_ref, self.agent.snapshot())
        if self.agent.sm.state is State.CLOSED:
            await self.push_frame(EndFrame())  # plays out what is queued, then hangs up

    async def process_frame(self, frame: Frame, direction: FrameDirection) -> None:
        await super().process_frame(frame, direction)
        if isinstance(frame, StartFrame):
            await self.push_frame(frame, direction)
            await self.say_new(0)  # the greeting start_call queued
            return
        if isinstance(frame, BotStartedSpeakingFrame | BotStoppedSpeakingFrame):
            self.bot_speaking = isinstance(frame, BotStartedSpeakingFrame)
        elif (isinstance(frame, VADUserStartedSpeakingFrame) and self.bot_speaking
              and self.agent.sm.state is not State.CLOSED):  # closing lines (999 advice) always play in full
            await self.broadcast_interruption()  # type: ignore[no-untyped-call]  # barge-in: stop AfterCall mid-sentence
            if self.agent.turns and self.agent.turns[-1].speaker == "agent":
                self.agent.turns[-1].interrupted = True
            event("barge_in", call_id=self.agent.call_id)
        elif isinstance(frame, TranscriptionFrame) and frame.text.strip():
            if self.agent.sm.state is State.CLOSED:
                return
            correlation_id.set(self.agent.call_id)
            start = len(self.agent.turns)
            await asyncio.to_thread(self.agent.handle, frame.text.strip())  # the model call blocks
            await self.say_new(start)
            return  # the transcript is consumed here; TTS only gets AfterCall's own words
        await self.push_frame(frame, direction)


def speech_to_text(agent: CallAgent) -> FrameProcessor:
    if azure.configured():
        from pipecat.services.azure.stt import AzureSTTService
        return AzureSTTService(api_key=os.environ["AZURE_SPEECH_KEY"], region=os.environ["AZURE_SPEECH_REGION"],
                               settings=AzureSTTService.Settings(language=Language.EN_GB))
    from pipecat.services.whisper.stt import WhisperSTTServiceMLX  # shortcut: local dev only, one call at a time
    return WhisperSTTServiceMLX(model=os.environ.get("WHISPER_MODEL", "mlx-community/whisper-large-v3-mlx"),
                                language=Language.EN)


def text_to_speech() -> FrameProcessor:
    from pipecat.services.azure.tts import AzureTTSService
    return AzureTTSService(api_key=os.environ["AZURE_SPEECH_KEY"], region=os.environ["AZURE_SPEECH_REGION"],
                           settings=AzureTTSService.Settings(voice=azure.VOICE))


async def run_stream(websocket: WebSocket, agent: CallAgent, store: Store, stream_sid: str, call_sid: str) -> None:
    serializer = TwilioFrameSerializer(stream_sid=stream_sid, call_sid=call_sid,
                                       account_sid=os.environ.get("TWILIO_ACCOUNT_SID"),
                                       auth_token=os.environ.get("TWILIO_AUTH_TOKEN"))
    transport = FastAPIWebsocketTransport(websocket, FastAPIWebsocketParams(
        audio_in_enabled=True, audio_out_enabled=True, add_wav_header=False, serializer=serializer))
    # stop_secs: how long a pause ends the caller's turn; start_secs: how much speech counts as a barge-in
    vad = VADProcessor(vad_analyzer=SileroVADAnalyzer(params=VADParams(start_secs=0.3, stop_secs=0.6)))
    pipeline = Pipeline([transport.input(), vad, speech_to_text(agent), AgentBridge(agent, store),
                         text_to_speech(), transport.output()])
    task = PipelineTask(pipeline, params=PipelineParams(audio_in_sample_rate=8000, audio_out_sample_rate=8000))

    @transport.event_handler("on_client_disconnected")  # type: ignore[misc]
    async def gone(_transport: object, _ws: object) -> None:
        await task.cancel()

    runner = PipelineRunner(handle_sigint=False)
    await runner.add_workers(task)
    await runner.run()  # auto_end: returns when the call ends
