# ADR-001: Architecture and stack

Status: Accepted (proof of concept) · Date: 2026-12-05

## Context
We need a downstream follow-up agent that is testable offline, typed end to end, and can move to production voice vendors later.

## Decision
- Python 3.12, Pydantic v2 at every boundary, FastAPI for the public API and the mock EHR, pytest, ruff, mypy --strict, uv with a lockfile.
- A single **dialogue orchestrator** with an explicit state machine. It is not a multi-agent system (ADR-006).
- Every vendor sits behind a small interface: `LLMProvider`, simulated STT/TTS/telephony, `ToolGateway`. The proof of concept runs fully offline with deterministic stand-ins.
- Modules: `voice`, `dialogue`, `nlu`, `safety`, `rag`, `tools`, `scheduler`, `handover`, `api`.

## Consequences
- Evals are fast and reproducible, and CI needs no keys.
- The NLU and safety figures describe the stand-ins, not a real LLM. Real-provider evals are BACKLOG B-15 and a pilot gate.
