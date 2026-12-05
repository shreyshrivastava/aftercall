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
| B-17 | Deferred | The prototype stores everything in memory; the schema is designed in system-design §6 |
| B-18 | Deferred | The prototype has no UI; the console is designed in system-design §3 |
| B-19 | Deferred | No flag service yet; the risky paths to put behind flags are listed in system-design §9 |
| B-20 | Deferred | Infrastructure-level work; designed in system-design §8 |
| B-21 | Deferred | Needs a service decision (R-19) |
