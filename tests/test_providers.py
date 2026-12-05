import json

import anthropic
import httpx2 as httpx

from patientflow.nlu.intent import Intent, recognise
from patientflow.nlu.providers import AnthropicLLM
from patientflow.safety.engine import Risk, classify


def _llm(handler):  # type: ignore[no-untyped-def]
    client = anthropic.Anthropic(api_key="test", max_retries=0, http_client=anthropic.DefaultHttpxClient(
        transport=httpx.MockTransport(handler)))
    return AnthropicLLM(client)


def _reply(text: str, stop: str = "end_turn"):  # type: ignore[no-untyped-def]
    return lambda req: httpx.Response(200, json={
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5", "stop_reason": stop,
        "content": [{"type": "text", "text": text}], "usage": {"input_tokens": 1, "output_tokens": 1}})


def test_intent_parses_fenced_json() -> None:
    body = json.dumps({"intent": "reschedule", "confidence": 0.9, "slots": {"day": "friday"}})
    r = recognise(_llm(_reply(f"```json\n{body}\n```")), "can we do friday")
    assert r.intent is Intent.RESCHEDULE and r.slots.day == "friday"


def test_llm_can_raise_safety_risk() -> None:
    assert classify(_llm(_reply('{"risk": "emergency"}')), "my lips have gone a funny blue").risk is Risk.EMERGENCY


def test_api_error_and_refusal_degrade_safely() -> None:
    down = _llm(lambda req: httpx.Response(500, json={"type": "error", "error": {"type": "api_error"}}))
    assert recognise(down, "yes").intent is Intent.UNKNOWN
    assert classify(down, "chest pain").risk is Risk.EMERGENCY  # rule layer still fires
    assert recognise(_llm(_reply("", stop="refusal")), "yes").intent is Intent.UNKNOWN
