import json

import httpx

from patientflow.nlu.intent import Intent, recognise
from patientflow.nlu.providers import OpenModelLLM
from patientflow.safety.engine import Risk, classify


def _llm(handler):  # type: ignore[no-untyped-def]
    return OpenModelLLM(httpx.Client(base_url="http://test/v1", transport=httpx.MockTransport(handler)))


def _reply(text: str):  # type: ignore[no-untyped-def]
    return lambda req: httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": text}}]})


def test_intent_parses_json() -> None:
    body = json.dumps({"intent": "reschedule", "confidence": 0.9, "slots": {"day": "friday"}})
    r = recognise(_llm(_reply(body)), "can we do friday")
    assert r.intent is Intent.RESCHEDULE and r.slots.day == "friday"


def test_llm_can_raise_safety_risk() -> None:
    assert classify(_llm(_reply('{"risk": "emergency"}')), "my lips have gone a funny blue").risk is Risk.EMERGENCY


def test_errors_degrade_safely() -> None:
    down = _llm(lambda req: httpx.Response(500))
    assert recognise(down, "yes").intent is Intent.UNKNOWN
    assert classify(down, "chest pain").risk is Risk.EMERGENCY  # rule layer still fires
    assert recognise(_llm(lambda req: httpx.Response(200, json={})), "yes").intent is Intent.UNKNOWN
