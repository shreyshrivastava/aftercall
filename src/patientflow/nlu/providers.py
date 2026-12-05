"""Real LLM provider (Claude) and the LLM_PROVIDER switch. Offline stand-ins stay the default for CI."""

import os

import anthropic

from patientflow.nlu.intent import LLMProvider, RuleBasedLLM
from patientflow.safety.engine import RuleBasedSafetyLLM

MODEL = os.environ.get("LLM_MODEL", "claude-opus-5-5")


class AnthropicLLM:
    """Implements LLMProvider. Any API failure raises ValueError, which recognise()/classify()
    already turn into a safe default (UNKNOWN / rule-layer-only risk), so the call never crashes.
    Residency: the direct API is global/US inference; UK data needs Bedrock eu-west-2 or Azure (ADR-007)."""

    def __init__(self, client: anthropic.Anthropic | None = None, model: str = MODEL) -> None:
        # 3 s per attempt, one retry: a classification turn must not stall the voice call.
        self.client = client or anthropic.Anthropic(timeout=3.0, max_retries=1)
        self.model = model

    def complete_json(self, system: str, user: str) -> str:
        try:
            msg = self.client.beta.messages.create(
                model=self.model,
                max_tokens=1024,
                system=system,
                messages=[{"role": "user", "content": f"<utterance>{user}</utterance>"}],
                output_config={"effort": "low"},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.APIError as e:
            raise ValueError(f"llm call failed: {type(e).__name__}") from e
        if msg.stop_reason == "refusal":
            raise ValueError("llm refused")
        text = "".join(b.text for b in msg.content if b.type == "text").strip()
        # Models sometimes wrap JSON in a code fence; pydantic does the real validation.
        return text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()


def make_llms() -> tuple[LLMProvider, LLMProvider]:
    """(intent_llm, safety_llm) chosen by LLM_PROVIDER: 'offline' (default) or 'anthropic'."""
    if os.environ.get("LLM_PROVIDER", "offline") == "anthropic":
        llm = AnthropicLLM()
        return llm, llm
    return RuleBasedLLM(), RuleBasedSafetyLLM()
