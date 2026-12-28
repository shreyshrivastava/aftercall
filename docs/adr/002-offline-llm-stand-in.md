# ADR-002: Provider-agnostic LLM interface, offline rule-based stand-in

Status: Accepted · Date: 2026-12-05

## Decision
`LLMProvider.complete_json(system, user) -> str`. All output is validated against Pydantic schemas (`IntentResult`, the safety classifier output). Malformed output degrades to `unknown` or `risk=none`; the deterministic rule layer still runs, so a broken LLM can never lower safety. The proof of concept ships `RuleBasedLLM` and `RuleBasedSafetyLLM`, so it needs no network.

## Consequences
On an untuned paraphrase set the rule layer catches only 25% of red flags (see the eval report). A real classifier is mandatory before any pilot (hazard H-01). Production candidates: a UK/EEA-hosted model with a zero-retention, no-training contract (REVIEW_NEEDED R-05).
