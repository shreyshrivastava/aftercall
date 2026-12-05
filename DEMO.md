# Demo

```bash
make demo
```

Runs in under a second, offline. All of it is synthetic. Output goes to the terminal and to [docs/demo-transcript.md](docs/demo-transcript.md).

| Step | What to look for |
|---|---|
| 1. Emma handoff | `POST /handoffs` creates jobs on days 1, 3 and 7; the duplicate webhook returns the same plan |
| 2. No answer | `DIALING → NO_ANSWER → CLOSED`; the retry is scheduled 2 h later, inside the UK call window |
| 3. Verified call + reschedule | Nothing personal is said before name and DOB match; then recording consent, purpose, check-in, and a Tuesday-morning slot is booked with an idempotency key |
| 4. Emergency | "crushing pain in my chest" → 999 script → `SAFETY_CHECK → HANDOVER → CLOSED`; P1 warm transfer, 5-minute SLA, summary of verbatim quotes |
| 5. Failed verification | Two wrong answers → nothing disclosed → callback to the registered number |

Turn latencies in the transcript come from the simulated pipeline (see the eval report notes). They are not real call timings.
