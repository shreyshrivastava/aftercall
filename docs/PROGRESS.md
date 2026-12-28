# Progress

Last updated 2026-12-05. Every figure below comes from `make check` on that date.

| ID | Status | Evidence or reason |
|---|---|---|
| B-01 | Done | `make check` passes locally. The CI workflow is written but has **not run on GitHub**, because nothing has been pushed. Dockerfile and compose are written but **not built**; Docker was not run in this session |
| B-02 | Done | `dialogue/machine.py`, 100% line coverage |
| B-03 | Done | 98.3% on the 58-item intent set (offline stand-in, not a real LLM) |
| B-04 | Done, with a known weakness | 100% recall on the 90-item tuned corpus; **25% on the 20-item untuned set** (H-01, R-12) |
| B-05 | Done | Draft and out-of-date items are excluded; a refusal leads to a staff callback |
| B-06 | Done | `mock_api/server.py`, `mock_api/openapi.json` |
| B-07 | Done | 0 duplicate bookings over 1,000 chaos runs (20% injected 500s, 20% lost responses, 30% replays, 10% rival bookings) |
| B-08 | Done (simulated) | Simulated p50 1411 ms, p95 about 1550 ms. This is not real telephony |
| B-09 | Done | `scheduler/planner.py`, 99% line coverage |
| B-10 | Done | 7 of 7 escalation scenarios produced a ticket with a summary |
| B-11 | Done | `evals/reports/latest.md` and `latest.html` |
| B-12 | Done (drafts) | `docs/compliance/`. Every item needs human sign-off |
| B-13 | Done | `docs/system-design.md` |
| B-14 | Done | `make demo` writes `docs/demo-transcript.md` |
| B-15 | Deferred | Needs a vendor contract and keys (hard stop, section 10) |
| B-16 | Deferred | Needs a production telephony contract and numbers (hard stop, section 10) |
| B-17 | Deferred | The proof of concept stores everything in memory; the schema is designed in system-design §6 |
| B-18 | Deferred | The proof of concept has no UI; the console is designed in system-design §3 |
| B-19 | Deferred | No flag service yet; the risky paths to put behind flags are listed in system-design §9 |
| B-20 | Deferred | Infrastructure-level work; designed in system-design §8 |
| B-21 | Deferred | Needs a service decision (R-19) |

## 2026-12-05 — EMMA alignment (ADR-007)
- Read-back confirmations for identity, consent, booking and opt-out; only an explicit yes counts, and backchannels re-ask. An unconfirmed opt-out at hang-up is honoured.
- Lexical turn-detector stub (250–1000 ms around a 500 ms base) and backchannel-aware barge-in. A real model is still to come with the voice pipeline (B-16).
- `ClinicalTools` protocol and `Im1Adapter` (GP Connect shapes, Accurx tasks, EMMA Hub tickets), tested against a fake transport only (R-23). The adapter was removed on 2026-12-28 because nothing used it.
- `make check`: 42 tests, coverage 96.8%, 27/27 scenarios, every gate passing.

## 2026-12-05 — Open-weights LLM provider
- `nlu/providers.py`: `OpenModelLLM` speaks the OpenAI-compatible API (Ollama, vLLM, Groq, Together) via httpx; default `qwen3:8b` on local Ollama (thinking off), temperature 0, JSON mode, 3 s timeout. `LLM_PROVIDER=open` switches both intent and safety; offline stand-ins stay the default so CI needs no model. The earlier Claude adapter was removed at the user's request (cost).
- Errors degrade to UNKNOWN / rule-layer-only risk; tested with a mocked transport. Real-model unseen-safety recall **not measured yet**.
- `make check`: 45 tests, coverage 96.8%, all gates passing (offline).
- First real-model run (`LLM_PROVIDER=open`, qwen3:8b, local Ollama, thinking off), report in `evals/reports/qwen3-8b-2026-12-05.md`: unseen red-flag recall **25% → 75%**; tuned recall 95.6% (FAIL, the offline run's 100% leaned on the stand-in's loose lexicon); intent 94.8%; scenarios 20/27; handover 6/7; p50 3.1 s with a real model in the loop (FAIL). Not pilot-ready.
- 2026-12-06 re-run after the fix (loose lexicon always on in `rule_check`; category definitions in the safety and intent prompts), report `evals/reports/qwen3-8b-2026-12-06.md`: 9 of 10 gates pass; tuned recall 100%, 0% false positives; unseen recall **95%** (missed "I can't stay awake"); intent 94.8%; scenarios 27/27; handover 7/7. Latency p50 3.9 s still FAILS on a laptop. Caveat: the prompt definitions were written after seeing the first run's misses, so the unseen set is no longer fully unseen; a clinician-authored set is still required (R-12).
- 2026-12-06 same model on MLX (`mlx_lm.server`, mlx-community/Qwen3-8B-4bit, thinking off via `--chat-template-args`; no code change, only LLM_BASE_URL/LLM_MODEL), report `evals/reports/qwen3-8b-mlx-2026-12-06.md`: p50 **2.65 s** vs 3.86 s on Ollama (-31%), still FAILS 1.5 s; unseen recall 100%; intent 94.8%; 9/10 gates. Different 4-bit quantisation, so quality differences between the two runs are noise-level, not an MLX effect.

## 2026-12-09 — Staff console
- `DESIGN.md`: tokens, components and rules for the console (NHS-familiar, not NHS-branded).
- API: `/console/*` read model (overview, handover queue sorted by priority then due time, claims with 409 on double-claim, calls, transcripts with rule-flagged red-flag turns, patients). Shared bearer token; unset token closes the console. `CONSOLE_DEMO=1` seeds it with the 27 synthetic scenario calls.
- `console/`: Next.js 16 (Cache Components), server-rendered so the token stays on the server. Overview, handover queue with claim, calls, call transcript, patients, not-found and error pages.
- Gates: 3 API tests; 11 Playwright tests (axe WCAG 2.2 AA on all five pages, claim flow, empty-name error, red flag shown in text, skip link, 404, 320 px reflow). Added to CI as a second job.
- Not done: per-user login and roles (still one shared token), persistence (claims reset on restart), the `/patients/{ref}/*` routes still have no auth.
