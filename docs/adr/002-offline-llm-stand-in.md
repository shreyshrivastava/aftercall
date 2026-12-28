# ADR-002: Provider-agnostic LLM interface, offline rule-based stand-in

Status: Accepted · Date: 2026-12-05

## Decision
`LLMProvider.complete_json(system, user) -> str`. All output is validated against Pydantic schemas (`IntentResult`, the safety classifier output). Malformed output degrades to `unknown` or `risk=none`; the deterministic rule layer still runs, so a broken LLM can never lower safety. The proof of concept ships `RuleBasedLLM` and `RuleBasedSafetyLLM`, so it needs no network.

## Consequences
The rules alone catch only 4 of the 20 emergencies they were not written for. A real classifier is mandatory before any pilot (hazard H-01). Production candidates: a UK/EEA-hosted model with a zero-retention, no-training contract (sign-off item R-05).
