"""Open-weights LLM provider and the LLM_PROVIDER switch. Offline stand-ins stay the default for CI.

Speaks the OpenAI-compatible chat-completions API, so the same adapter runs against Ollama or vLLM
self-hosted in a UK region (no per-token cost, data stays on our infrastructure) or a hosted
open-model API (Groq, Together) by changing LLM_BASE_URL.
"""

import os

import httpx

from patientflow.nlu.intent import LLMProvider, RuleBasedLLM
from patientflow.safety.engine import RuleBasedSafetyLLM

BASE_URL = os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1")  # Ollama default
MODEL = os.environ.get("LLM_MODEL", "qwen3:8b")  # Apache-2.0


class OpenModelLLM:
    """Implements LLMProvider. Any failure raises ValueError, which recognise()/classify() already
    turn into a safe default (UNKNOWN / rule-layer-only risk), so a call never crashes."""

    def __init__(self, client: httpx.Client | None = None, model: str = MODEL) -> None:
        key = os.environ.get("LLM_API_KEY", "")  # empty for local Ollama/vLLM
        # 3 s budget: a classification turn must not stall the voice call.
        self.client = client or httpx.Client(base_url=BASE_URL, timeout=3.0,
                                             headers={"Authorization": f"Bearer {key}"} if key else {})
        self.model = model

    def complete_json(self, system: str, user: str) -> str:
        try:
            r = self.client.post("/chat/completions", json={
                "model": self.model,
                "temperature": 0,
                "reasoning_effort": "none",  # Qwen3 thinks by default: ~11 s vs ~0.4 s per turn
                "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": f"<utterance>{user}</utterance>"}],
            })
            r.raise_for_status()
            return str(r.json()["choices"][0]["message"]["content"])
        except (httpx.HTTPError, KeyError, IndexError) as e:
            raise ValueError(f"llm call failed: {type(e).__name__}") from e


def make_llms() -> tuple[LLMProvider, LLMProvider]:
    """(intent_llm, safety_llm) chosen by LLM_PROVIDER: 'offline' (default) or 'open'."""
    if os.environ.get("LLM_PROVIDER", "offline") == "open":
        llm = OpenModelLLM()
        return llm, llm
    return RuleBasedLLM(), RuleBasedSafetyLLM()
