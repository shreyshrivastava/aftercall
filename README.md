# PatientFlow AI (working name)

A downstream follow-up voice assistant for Quantum Loop AI. After the upstream agent, Emma, finishes the first call, PatientFlow:
- places scheduled follow-up calls and retries when nobody answers,
- verifies identity before saying anything personal,
- checks in using approved scripts,
- books or reschedules appointments through a mock EHR,
- hands over to a human when anything looks risky.

> **Prototype. Synthetic data only. Not safe for live use:** hazard H-01 is open. See `docs/compliance/clinical-safety-case.md`.

## Setup
Needs Python 3.12 and [uv](https://docs.astral.sh/uv/).
```bash
uv sync --python 3.12
```

## Run
| Command | What it does |
|---|---|
| `make demo` | Single-command demo: Emma handoff → no-answer retry → verified call with a reschedule → emergency handover → failed verification. Writes `docs/demo-transcript.md` |
| `make evals` | Eval gates → `evals/reports/latest.md` and `latest.html`; exits non-zero on failure |
| `make check` | Lint, `mypy --strict`, tests with the ≥90% coverage gate, then evals (this is what CI runs) |
| `make console-api` then `make console` | Staff console at http://localhost:3000 (handover queue, calls, transcripts) against the API seeded with the 27 synthetic scenario calls. Needs Node 22+; run `npm ci` in `console/` first. Design rules: `DESIGN.md` |
| `make console-check` | Console typecheck, lint, then Playwright end-to-end tests with an axe WCAG 2.2 AA check on every page |
| `make api` / `make mock` | Run the PatientFlow API (:8000) or the mock EHR (:8001) |
| `docker compose up` | Same two services in containers (Dockerfile written but not yet built or tested) |

## Architecture
```
src/patientflow/
  voice/       simulated streaming STT/TTS, endpointing, barge-in, Twilio-shaped telephony
  dialogue/    state machine (machine.py) + orchestrator (agent.py)
  nlu/         schema-validated intents, confidence threshold, LLMProvider interface
  safety/      red-flag rules + classifier (rules override), emergency/111/crisis scripts
  rag/         approved, in-date knowledge only; cites source IDs or refuses
  tools/       tool gateway: timeouts, keyed retries with jitter, circuit breaker
  scheduler/   day 1/3/7 plans, 08:00–20:00 UK window, bank holidays, caps, opt-out
  handover/    summaries of 150 words or fewer, P1–P3 priority, SLA timers
  api/         /console/* (staff read model, bearer token), /handoffs, /followup-plans, /patients/{id}/followups, /calls/{id}/outcome, export, erasure
console/       Next.js staff console (server-rendered; token never reaches the browser)
mock_api/      fault-injecting FHIR-style EHR + openapi.json
knowledge/     synthetic KB with owner, version, review date, source ID
evals/         scenarios, safety corpora, intent set, runner, reports
docs/          system-design.md, adr/, compliance/
```
Full design: [docs/system-design.md](docs/system-design.md). Decisions: [docs/adr/](docs/adr/).

## Production path
1. Real LLM adapters behind `LLMProvider` (UK/EEA hosting, zero retention), then re-run the evals with a clinician-authored safety corpus (B-15, H-01).
2. LiveKit Agents + a UK SIP trunk or Twilio replace the simulated voice classes (ADR-003). Re-measure latency on real calls.
3. Postgres + pgvector, durable queue, worker processes (B-17); KMS, secret manager, RBAC, admin console (B-18, B-20).
4. Sign-offs in `REVIEW_NEEDED.md`: DPIA, CSO, Caldicott, MHRA qualification, DTAC/DSPT.

## Name ideas
"PatientFlow" is a working name. Candidates below. **None has had a trademark or domain check** (R-22). Avoid "NHS" in the name, and avoid clinical-sounding names that imply diagnosis.

| Name | Why it fits |
|---|---|
| **Aftercall** | Says exactly what it does: the call after Emma's call |
| **Relay** | A handoff from Emma, then on to a human. Pairs well with an Emma brand family |
| **Tether** | Keeps patients connected between appointments |
| **Kindred** | Warm and human; suits check-ins |
| **Waypoint** | The follow-up checkpoints on day 1, 3 and 7 |
| **Nora** | A persona name to pair with Emma (Emma books, Nora follows up) |
| **Onward** | Moves the patient on to the next step or the right person |
| **CareLoop** | Ties to the Quantum Loop brand: closing the loop after care |

## Real phone calls (Twilio)

Twilio handles the phone line, speech-to-text and text-to-speech; AfterCall answers each turn via webhook.

1. Create a Twilio account and buy a UK number (trial accounts can only call your verified number).
2. `make api` then `ngrok http 8000`, and copy the https URL.
3. Export `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM` (your Twilio number) and `PUBLIC_URL` (the ngrok URL) in the shell running both.
4. `make call TO=+447...` (your own phone). Answer as synthetic patient PT-0001.

Requests without a valid Twilio signature are rejected. Call only your own phone: patients are synthetic.

## Storage and running more than one server

Call results, handover claims and the audit log are kept in a database (`src/patientflow/store.py`), so any
number of API servers can share them and a restart loses nothing.

- **`DATABASE_URL` unset:** an in-memory SQLite database. Fine for tests and a one-process demo; gone on restart.
- **Postgres:** `make db` starts one in Docker, then
  `export DATABASE_URL=postgresql+psycopg://postgres:devpw@localhost:55432/postgres` before `make voice`.
- A handover can only be claimed once, even when two staff click Claim on different servers at the same moment.
- Run the shared-database test against Postgres with `TEST_DATABASE_URL=<that url> uv run pytest tests/test_store.py`.

Still per process: a call that is in progress (its conversation state), the follow-up scheduler and
idempotency keys. Until those move to Redis, route each phone call to one server (sticky sessions).
