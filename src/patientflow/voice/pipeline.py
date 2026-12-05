"""Simulated real-time voice: streaming STT with endpointing, streaming TTS with barge-in, telephony adapter.

Runs on a virtual clock so evals are fast and deterministic. Vendor latencies are sampled from configured
distributions (see VoiceLatencyModel); NLU/safety/RAG compute time is measured for real and added.
Production path: replace SimulatedSTT/TTS/Telephony with LiveKit Agents or Pipecat plugins (ADR-003).
"""

import random
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from enum import StrEnum

from pydantic import BaseModel


class VoiceLatencyModel(BaseModel):
    stt_final_ms: tuple[float, float] = (120, 60)  # mean, sd after endpoint
    tts_first_byte_ms: tuple[float, float] = (180, 70)
    llm_ms: tuple[float, float] = (450, 200)  # budget a real LLM call would add; our offline stand-in is ~0ms
    network_ms: tuple[float, float] = (60, 20)
    endpoint_silence_ms: int = 500  # raised to 1000 in slow-speech mode
    seed: int = 7


@dataclass
class SimulatedSTT:
    model: VoiceLatencyModel
    rng: random.Random = field(init=False)

    def __post_init__(self) -> None:
        self.rng = random.Random(self.model.seed)

    def stream(self, utterance: str, words_per_s: float = 2.5) -> Iterator[tuple[float, str, bool]]:
        """Yields (t_ms, transcript, is_final). Partials per word; final after endpoint silence."""
        words, t = utterance.split(), 0.0
        for i in range(len(words)):
            t += 1000 / words_per_s
            yield t, " ".join(words[: i + 1]), False
        t += self.model.endpoint_silence_ms + max(0.0, self.rng.gauss(*self.model.stt_final_ms))
        yield t, utterance, True


@dataclass
class SimulatedTTS:
    model: VoiceLatencyModel
    rng: random.Random = field(init=False)

    def __post_init__(self) -> None:
        self.rng = random.Random(self.model.seed + 1)

    def first_byte_ms(self) -> float:
        return max(20.0, self.rng.gauss(*self.model.tts_first_byte_ms))

    def stream(self, text: str, interrupt_after_chunks: int | None = None) -> tuple[list[str], bool]:
        """Sentence-chunked playback. Barge-in stops playback at the next chunk boundary."""
        chunks = [c for c in re.split(r"(?<=[.?!])\s+", text) if c]
        if interrupt_after_chunks is not None and interrupt_after_chunks < len(chunks):
            return chunks[:interrupt_after_chunks], True
        return chunks, False


class CallOutcome(StrEnum):
    ANSWERED = "answered"
    NO_ANSWER = "no_answer"
    VOICEMAIL = "voicemail"
    BUSY = "busy"


UK_CALLER_ID = re.compile(r"^\+44(1|2|3)\d{8,9}$")  # geographic/non-geographic UK; no mobiles/withheld


class SimulatedTelephony:
    """Twilio-compatible shape (status callbacks: initiated/ringing/answered/completed). Stub: no real numbers."""

    def __init__(self, caller_id: str, outcomes: dict[str, list[CallOutcome]] | None = None) -> None:
        if not UK_CALLER_ID.match(caller_id):
            raise ValueError("outbound calls must present a valid UK caller ID")
        self.caller_id = caller_id
        self.outcomes = outcomes or {}
        self.placed: list[dict[str, str]] = []

    def place_call(self, to: str, call_id: str) -> CallOutcome:
        queue = self.outcomes.get(to, [])
        outcome = queue.pop(0) if queue else CallOutcome.ANSWERED
        self.placed.append({"call_sid": call_id, "to": "[PHONE]", "from": self.caller_id, "status": outcome})
        return outcome


def turn_latency_ms(stt: SimulatedSTT, tts: SimulatedTTS, compute_ms: float, uses_llm: bool,
                    model: VoiceLatencyModel) -> float:
    """Time from caller finishing speaking to first agent audio (excludes the caller's own speech)."""
    rng = stt.rng
    stt_final = max(0.0, rng.gauss(*model.stt_final_ms))
    llm = max(50.0, rng.gauss(*model.llm_ms)) if uses_llm else 0.0
    net = max(0.0, rng.gauss(*model.network_ms))
    return model.endpoint_silence_ms + stt_final + llm + compute_ms + net + tts.first_byte_ms()
