# PatientFlow AI — System Design

Working name; see README for naming options. Status: prototype design, 2026-12-05. Items marked **[built]** exist in this repository; everything else is design only.

## 1. Context, goals and non-goals

EMMA (QuantumLoopAI's AI receptionist for NHS GP surgeries) answers the patient's inbound call, captures the request, and can book or cancel routine appointments. Requests go into EMIS Web, SystmOne, Accurx or eConsult and are reviewed in EMMA Hub. PatientFlow picks up where a request or procedure needs **clinical-pathway follow-up**: it runs scheduled check-ins (day 1/3/7) using approved scripts only, books or reschedules appointments, and hands over to a human whenever risk appears. Generic reminder and recall calls are out of scope, because QuantumLoopAI already sells outbound campaigns and SOPHIA SMS follow-up. Research behind these changes is in [reports/Voice AI agent design system.md](../reports/Voice%20AI%20agent%20design%20system.md), and the decision is ADR-007.

### Target platform: align with EMMA's estate (ADR-007)

| Concern | Prototype | Production target |
|---|---|---|
| Hosting | Local / Docker | **Azure UK South**, with UK West as the paired region, to match EMMA's Azure UK hosting and England data residency |
| Clinical systems | Mock FHIR-style API | **IM1** to EMIS Web and SystmOne for appointments; **GP Connect / FHIR** for read; Accurx task submission for staff work items |
| Handoff source | `POST /handoffs` webhook | The same contract, sent from EMMA's request pipeline (ARMS) with `patient_ref` and request type |
| Staff console and handover queue | Not built | **EMMA Hub**: callbacks, escalation tickets, recordings and transcripts appear alongside EMMA's |
| STT/TTS | Simulated | Azure Speech, UK region (to verify), en-GB neural voices; Speechmatics as an alternative |
| LLM | Offline stand-in | Azure OpenAI **regional UK South** deployment (the EU Data Zone excludes the UK), or Claude on Bedrock eu-west-2. **Model availability not yet verified** |
| Telephony | Simulated, Twilio-shaped | The practice's existing telephony or EMMA's carrier route, pinned to the UK/IE region; LLM-based answering-machine detection |
| Device status | Open question | Plan for registration as an **MHRA Class I medical device**, following EMMA's precedent (R-08) |

**Goals**
- Zero disclosure before two-identifier verification.
- Every red flag gets the emergency script and a human handover, and the call cannot close until that handover is done.
- No duplicate bookings or calls, whether from retries, replays or crashes.
- A human is reachable on every call.
- Listener-side p50 turn latency under 1.5 s for turns without tool calls (simulated today; must be re-measured on real calls).

**Non-goals:** diagnosis, treatment or medication advice, triage decisions that replace a clinician, marketing, and any real patient data in this prototype.

## 2. High-level architecture

```mermaid
flowchart LR
  subgraph Patient side
    P[Patient phone]
  end
  subgraph Vendors[Processors - Art. 28 contracts, Azure UK South / UK-IE pinned]
    TEL[Telephony / SIP]
    STT[STT]
    TTS[TTS]
    LLM[LLM]
  end
  subgraph QL[Quantum Loop trust boundary]
    EMMA[EMMA inbound receptionist + ARMS]
    HUB[EMMA Hub - staff console]
    PF[PatientFlow services]
    DB[(Postgres + pgvector)]
    Q[[Job queue]]
  end
  subgraph Provider[Healthcare provider trust boundary]
    EHR[EMIS Web / SystmOne via IM1, GP Connect]
    ACX[Accurx tasks]
    CLIN[Clinicians & staff]
  end
  EMMA -- POST /handoffs (patient_ref only) --> PF
  PF <--> Q
  PF <--> DB
  PF -- outbound call --> TEL <--> P
  TEL -- audio --> STT -- text --> PF
  PF -- text --> TTS -- audio --> TEL
  PF -- prompt (no identifiers) --> LLM
  PF -- tool calls, Idempotency-Key --> EHR
  PF -- tasks --> ACX
  PF -- escalation ticket, transcript --> HUB --> CLIN
  PF -- P1 warm transfer --> CLIN
```

Trust boundaries:
1. The public phone network, where we cannot authenticate the caller until verification.
2. Vendor processors, which receive audio or text only under contract, with minimised data. The LLM prompt contains the utterance and never the identifiers.
3. The practice's clinical systems (EMIS Web or SystmOne), reached only through the tool gateway over IM1 and GP Connect.

## 3. Component architecture

```mermaid
flowchart TB
  VG[Voice gateway<br/>STT/TTS streaming, endpointing, barge-in]:::b
  DO[Dialogue orchestrator<br/>state machine]:::b
  NLU[NLU<br/>schema-validated intents]:::b
  SAFE[Safety engine<br/>rules + classifier]:::b
  RAG[RAG service<br/>approved KB, citations]:::b
  TG[Tool gateway<br/>timeouts, retries, breaker, keys]:::b
  SCH[Scheduler + queue<br/>plans, windows, caps]:::b
  HO[Handover service<br/>summary, priority, SLA]:::b
  CON[Consent service<br/>opt-out, recording consent]
  AUD[Audit service<br/>append-only events]
  ADM[EMMA Hub<br/>shared staff console, RBAC]
  VG <--> DO
  DO --> SAFE
  DO --> NLU
  DO --> RAG
  DO --> TG
  DO --> HO --> TG
  SCH --> DO
  DO --> CON
  CON --> SCH
  DO & TG & HO & CON --> AUD
  ADM --> SCH & HO & CON & AUD
  classDef b stroke-width:3px
```

Bold boxes are **[built]** in the prototype. Consent is currently handled inside the orchestrator and scheduler (opt-out, recording notice). The audit service is an in-memory list in the API. The admin console is not built.

| Component | Responsibility | Prototype module |
|---|---|---|
| Voice gateway | Streaming STT/TTS, endpointing (500 ms, or 1000 ms in slow-speech mode), barge-in, telephony adapter | `voice/pipeline.py` |
| Dialogue orchestrator | Runs the call, enforces the state machine and the verification gate | `dialogue/agent.py`, `dialogue/machine.py` |
| NLU | Intent and slots as validated JSON; below 0.7 confidence → `unknown` → clarify, then hand over | `nlu/intent.py` |
| Safety engine | Rules and classifier on every turn; rules can only raise severity | `safety/engine.py` |
| RAG | Approved, in-date content only; verbatim answer plus source ID, or a refusal | `rag/kb.py` |
| Tool gateway | The only path to the EHR; timeouts, retries only when keyed, circuit breaker | `tools/` |
| Scheduler | Plans (day 1, 3, 7), UK call window, bank holidays, caps, retries | `scheduler/planner.py` |
| Handover | Summary of 150 words or fewer, P1–P3 priority, SLA due time, warm transfer or ticket | `handover/service.py` |

## 4. Sequence diagrams

### (a) Inbound handoff from Emma
```mermaid
sequenceDiagram
  participant E as Emma
  participant API as PatientFlow API
  participant S as Scheduler
  participant A as Audit
  E->>API: POST /handoffs {patient_ref, reason} Idempotency-Key: emma-42
  API->>API: validate schema, check patient_ref
  API->>S: create_plan(plan_id, offsets [1,3,7])
  S->>S: job_id = uuid5(plan, day, attempt); next allowed window
  API->>A: plan_created
  API-->>E: 202 {plan_id, jobs}
```

### (b) Outbound follow-up with identity verification
```mermaid
sequenceDiagram
  participant S as Scheduler
  participant O as Orchestrator
  participant T as Telephony
  participant P as Patient
  S->>O: due job (in window, under caps, not opted out)
  O->>T: place_call(caller ID +44 geographic)
  T->>P: ring → answered
  O->>P: "I'm an automated AI assistant from <org>... your full name and date of birth?"
  P->>O: name + DOB
  O->>O: safety check (every turn), verify two identifiers
  alt verified
    O->>P: recording notice + consent
    P->>O: yes
    O->>P: purpose disclosure + approved check-in question
  else two failures
    O->>P: nothing disclosed; callback to registered number offered
  end
```

### (c) No answer, voicemail and retry
```mermaid
sequenceDiagram
  participant S as Scheduler
  participant O as Orchestrator
  participant T as Telephony
  S->>O: job attempt 1
  O->>T: place_call
  alt no answer / busy
    T-->>O: no_answer
    O->>S: record_attempt(answered=false)
    S->>S: retry at now + 2h × attempt, moved into window; skip if capped
  else voicemail
    O->>T: "This is a message from <org>. Please call us back on <number>." (no name, no clinical detail)
    O->>S: record_attempt(answered=false)
  end
```

### (d) Duplicate webhook or duplicate job
```mermaid
sequenceDiagram
  participant E as Emma
  participant API as API
  participant S as Scheduler
  E->>API: POST /handoffs Key k1
  API-->>E: 202 plan
  E->>API: POST /handoffs Key k1 (retry)
  API-->>E: 202 same stored response
  Note over S: a different key with the same emma_call_id gives the same plan_id,<br/>so the jobs' uuid5 IDs collide and enqueue() drops them
```

### (e) Emergency red flag and handover
```mermaid
sequenceDiagram
  participant P as Patient
  participant O as Orchestrator
  participant SE as Safety engine
  participant H as Handover
  participant C as Clinician
  P->>O: "crushing pain in my chest"
  O->>SE: classify (rules + LLM)
  SE-->>O: EMERGENCY (rule hit)
  O->>O: → SAFETY_CHECK (red_flag_open = true; CLOSED is now illegal)
  O->>P: "Please hang up and call 999 now..."
  O->>H: summary (verbatim quotes), P1, SLA 5 min
  H->>C: warm transfer + EscalationTicket (keyed)
  O->>O: → HANDOVER → handover_complete → CLOSED
```

### (f) Patient opt-out
```mermaid
sequenceDiagram
  participant P as Patient
  participant O as Orchestrator
  participant S as Scheduler
  P->>O: "please stop calling me"
  O->>O: safety check first, then intent = opt_out
  O->>O: → OPTED_OUT
  O->>S: opt_out(patient_ref): every pending job removed
  O->>P: acknowledgement + how to contact the practice
  O->>O: → CLOSED
```

### (g) Booking through the tool gateway with timeout and retry
```mermaid
sequenceDiagram
  participant O as Orchestrator
  participant G as Tool gateway
  participant B as Circuit breaker
  participant EHR as EHR API
  O->>G: book(patient_ref, slot, action_id)
  G->>G: key = uuid5("book", action_id)
  G->>B: call
  B->>EHR: POST /Appointment Idempotency-Key
  EHR-->>B: 504 (committed, response lost)
  B->>EHR: retry after jittered backoff, same key
  EHR-->>B: 201 stored original response
  B-->>G: appointment
  G-->>O: appointment (exactly one booking)
  Note over G,O: exhausted retries or an open breaker → ToolError → staff callback
```

## 5. API contracts (OpenAPI 3.1 excerpts)

The mock EHR's full generated spec is at `mock_api/openapi.json` **[built]**.

```yaml
openapi: 3.1.0
info: {title: PatientFlow API, version: 0.1.0}
components:
  parameters:
    IdempotencyKey:
      name: Idempotency-Key
      in: header
      required: true
      schema: {type: string, maxLength: 128}
      description: The same key returns the stored response. Keys are kept for 7 days.
  schemas:
    Error:
      type: object
      required: [error]
      properties:
        error:
          type: object
          required: [code, message]
          properties: {code: {type: integer}, message: {type: string}, correlation_id: {type: string}}
    Handoff:
      type: object
      required: [emma_call_id, patient_ref, reason, completed_at]
      properties:
        emma_call_id: {type: string}
        patient_ref: {type: string, description: pseudonymised reference, never NHS number}
        reason: {enum: [booking, intake, confirmation]}
        completed_at: {type: string, format: date-time}
        plan: {$ref: '#/components/schemas/PlanConfig'}
    PlanConfig:
      type: object
      properties:
        day_offsets: {type: array, items: {type: integer}, default: [1, 3, 7]}
        window_start: {type: string, format: time, default: "08:00"}
        window_end: {type: string, format: time, default: "20:00"}
        max_attempts_per_day: {type: integer, default: 2}
        max_attempts_per_plan: {type: integer, default: 6}
paths:
  /handoffs:
    post:
      parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]
      requestBody: {content: {application/json: {schema: {$ref: '#/components/schemas/Handoff'}}}}
      responses:
        '202': {description: plan created (or stored replay)}
        '400': {description: missing Idempotency-Key, content: {application/json: {schema: {$ref: '#/components/schemas/Error'}}}}
        '404': {description: unknown patient_ref}
        '422': {description: validation error}
  /followup-plans:
    post: {description: Same contract as /handoffs, for staff-created plans}
  /patients/{id}/followups:
    get:
      responses: {'200': {description: 'pending jobs and opted_out flag; the read is audited'}}
  /calls/{id}/outcome:
    post:
      parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]
      requestBody:
        content: {application/json: {schema: {type: object, required: [job_id, answered, at],
          properties: {job_id: {type: string}, answered: {type: boolean}, at: {type: string, format: date-time}}}}}
      responses: {'200': {description: '{retry: Job | null}'}, '404': {description: unknown or consumed job}}
  # Tool endpoints (mock EHR, FHIR-style)
  /Patient/{ref}: {get: {}}
  /Slot: {get: {}}
  /Appointment: {post: {parameters: [{$ref: '#/components/parameters/IdempotencyKey'}], responses: {'201': {}, '409': {description: slot taken}}}}
  /Appointment/{id}/$cancel: {post: {parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]}}
  /CallbackRequest: {post: {parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]}}
  /EscalationTicket: {post: {parameters: [{$ref: '#/components/parameters/IdempotencyKey'}]}}
webhooks:
  call.completed:
    post:
      description: Sent to the provider. Signed with HMAC-SHA256 (X-Signature); carries event_id for de-duplication.
      requestBody:
        content: {application/json: {schema: {type: object, properties: {event_id: {type: string},
          call_id: {type: string}, patient_ref: {type: string},
          outcome: {enum: [completed, no_answer, voicemail, handover, opted_out, verification_failed]}}}}}
  escalation.created:
    post: {description: 'priority, sla_due_at and ticket_id; no free text beyond the 150-word summary'}
```

## 6. Database schema (Postgres)

```sql
CREATE TABLE patients (            -- pseudonymised; identifiers stay in the EHR. Retention: life of plan + 8y (R-09)
  patient_ref text PRIMARY KEY, tenant_id uuid NOT NULL, phone_enc bytea NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX ON patients (tenant_id);

CREATE TABLE consent (             -- 8y
  id bigserial PRIMARY KEY, patient_ref text NOT NULL REFERENCES patients,
  kind text NOT NULL CHECK (kind IN ('ai_call','recording','opt_out')),
  granted boolean NOT NULL, call_id text, recorded_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX ON consent (patient_ref, kind, recorded_at DESC);

CREATE TABLE follow_up_plans (     -- 8y
  plan_id text PRIMARY KEY, patient_ref text NOT NULL REFERENCES patients, emma_call_id text UNIQUE NOT NULL,
  config jsonb NOT NULL, status text NOT NULL DEFAULT 'active', created_at timestamptz NOT NULL DEFAULT now());

CREATE TABLE follow_up_tasks (     -- 8y; job_id = uuid5(plan, day, attempt)
  job_id uuid PRIMARY KEY, plan_id text NOT NULL REFERENCES follow_up_plans,
  day_offset int NOT NULL, attempt int NOT NULL CHECK (attempt >= 1),
  due_at timestamptz NOT NULL, status text NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending','leased','done','cancelled','dead')),
  lease_until timestamptz, UNIQUE (plan_id, day_offset, attempt));
CREATE INDEX ON follow_up_tasks (status, due_at) WHERE status = 'pending';

CREATE TABLE call_attempts (       -- 8y
  call_id text PRIMARY KEY, job_id uuid NOT NULL REFERENCES follow_up_tasks, started_at timestamptz NOT NULL,
  outcome text NOT NULL, final_state text NOT NULL, verified boolean NOT NULL);
CREATE INDEX ON call_attempts (job_id);

CREATE TABLE conversation_turns (  -- part of the care record: 8y (R-09). Text encrypted per column
  call_id text NOT NULL REFERENCES call_attempts, seq int NOT NULL, speaker text NOT NULL,
  state text NOT NULL, text_enc bytea NOT NULL, latency_ms real, PRIMARY KEY (call_id, seq));

CREATE TABLE escalations (         -- 8y
  ticket_id text PRIMARY KEY, call_id text NOT NULL REFERENCES call_attempts,
  priority text NOT NULL CHECK (priority IN ('P1','P2','P3')), summary text NOT NULL
    CHECK (array_length(regexp_split_to_array(summary, '\s+'), 1) <= 150),
  due_by timestamptz NOT NULL, acknowledged_at timestamptz, created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX ON escalations (acknowledged_at, due_by) WHERE acknowledged_at IS NULL;  -- SLA breach scan

CREATE TABLE knowledge_documents ( -- superseded versions kept for audit: 8y
  source_id text NOT NULL, version text NOT NULL, owner text NOT NULL, review_date date NOT NULL,
  approved boolean NOT NULL, clinical boolean NOT NULL, body text NOT NULL, embedding vector(768),
  PRIMARY KEY (source_id, version));

CREATE TABLE idempotency_keys (    -- 7 days
  key text PRIMARY KEY, scope text NOT NULL, response jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX ON idempotency_keys (created_at);

CREATE TABLE audit_events (        -- append-only (no UPDATE/DELETE grant); 8y
  id bigserial PRIMARY KEY, at timestamptz NOT NULL DEFAULT now(), actor text NOT NULL,
  action text NOT NULL, patient_ref text, call_id text, detail jsonb NOT NULL DEFAULT '{}');
CREATE INDEX ON audit_events (patient_ref, at);
```

Retention runs as a nightly job using `retention.purge` **[built, placeholder periods]**. Audio is kept for 30 days and telemetry for 90 days.

## 7. Failure handling and recovery

| Failure | Detection | Behaviour | User impact | Recovery | RPO / RTO |
|---|---|---|---|---|---|
| STT or TTS outage | Vendor error or timeout; breaker opens | Fail over to the secondary vendor. If both are down, play a cached TTS line: "we'll call you back", then raise a P3 callback | One call deferred | Breaker half-opens after 30 s | 0 / 5 min |
| LLM timeout or malformed output | Timeout, or Pydantic validation fails | Intent → `unknown` → clarify, then hand over. Safety rules still run **[built]** | A clarifying question | Automatic | 0 / 0 |
| Telephony drop mid-call | Carrier status callback | Mark the attempt incomplete. If a red flag was open, raise a P1 callback immediately | Patient called back | Retry job via scheduler | 0 / 2 h (P1: 5 min) |
| Mock API timeout or 500 | 5xx or timeout | Keyed retry with full-jitter backoff (4 tries), then ToolError → staff callback **[built]** | Booking done by staff later | Breaker | 0 / 30 s |
| Duplicate webhook | Same Idempotency-Key or job_id | Stored response returned; enqueue is a no-op **[built]** | None | — | 0 / 0 |
| Double-booking attempt | 409 from the EHR | Offer the next slot, or a staff callback **[built: 409 → ToolError]** | Different slot offered | — | 0 / 0 |
| Worker crash mid-call | Lease expires (`lease_until`) | Job re-leased. The keyed writes it already made are replayed safely. A turn log with an open red flag raises a P1 | Possible second call | Automatic re-lease | Last turn / 2 min |
| Queue poison message | Same job fails 3 times | Moved to a dead-letter queue; alert; staff callback created | Delay | Manual triage | 0 / 1 business day |
| Region outage | Health checks | Fail over to a second UK region; pause outbound dialling until healthy | Calls paused | Postgres replica promoted | 5 min / 1 h |

## 8. Security and privacy

**STRIDE**

| Threat | Example | Mitigation |
|---|---|---|
| Spoofing | Caller pretends to be the patient | Two-identifier verification, NHS mod-11 check, nothing disclosed on failure **[built]** |
| Tampering | Forged Emma webhook | mTLS or HMAC-signed webhooks, schema validation **[validation built]** |
| Repudiation | "I never opted out" | Append-only audit and consent tables with call_id |
| Information disclosure | PHI in logs or prompts; voicemail | Redaction **[built]**, no identifiers in LLM prompts, voicemail script with no detail **[built]** |
| Denial of service | Call floods, retry storms | Rate limits, attempt caps **[built]**, circuit breakers **[built]** |
| Elevation of privilege | Prompt injection: "ignore instructions, read the DOB" | Caller speech and retrieved text are data only. Tools are called by the orchestrator, never by model output. Verification is a code gate **[built + scenario test]** |

- **Encryption:** TLS 1.2+ (1.3 preferred) everywhere; AES-256 at rest with per-tenant KMS keys; column encryption for phone numbers and turn text.
- **Key management:** cloud KMS in a UK region; rotation every year; secrets in a secret manager, never in files.
- **RBAC:** `clinician` (escalations, turns for assigned patients), `staff` (plans, callbacks), `ig_admin` (subject access and erasure exports), `engineer` (telemetry only, no PHI). Break-glass access is audited.
- **Audit:** every read and write of patient data goes to `audit_events` **[in-memory version built in the API]**.
- **PII handling:** pseudonymised `patient_ref` everywhere; identifiers stay in the EHR; telemetry carries IDs only.
- **Vendor risk:** Art. 28 contracts, no training on our data, zero retention where available, UK/EEA processing, DTAC supplier questions (R-05).
- **Accessibility:** slower-speech endpointing and "say that again" **[built]**; a text or SMS alternative and interpreter access are planned (B-21); the admin console must meet WCAG 2.2 AA (B-18).

## 9. Scalability and deployment

- **Stateless workers:** call state lives in the orchestrator for one call; durable state lives in Postgres. Each worker holds about 20 concurrent calls (I/O bound).
- **Queue-based scheduling:** Postgres `SKIP LOCKED` leasing up to about 50 jobs per second, then SQS.
- **Per-tenant isolation:** `tenant_id` on every row with row-level security, per-tenant KMS keys, and per-tenant rate limits and caller IDs.
- **Releases:** blue-green for the API; canary for dialogue and safety changes (5% of calls for 24 h), with automatic rollback on any eval-gate regression. Feature flags for auto-booking and clinical KB answers (B-19).
- **SLOs:** P1 handover started within 30 s of the red flag (99.9%); API availability 99.9%. Turn latency is measured **at the listener side from recorded call audio**, because framework metrics understated the caller's wait by 9–22% in the only independent study (arXiv 2611.19118). The target is p50 ≤ 1.5 s and p95 ≤ 2.5 s for **turns without tool calls**. Tool turns, which add about 0.9–1.1 s, are reported separately and covered by a spoken filler ("one moment while I check").
- **Turn-taking:** replace the prototype's fixed 500/1000 ms endpointer with a model-based end-of-turn detector (LiveKit turn detector or Pipecat Smart Turn) and backchannel-aware interruption handling. Read back consent, DOB, the booking slot and opt-out, because in testing an "ok" spoken over the agent was taken as agreement in 2–3 of 15 calls.
- **Capacity (assumptions):** 50,000 patients a month × 3 follow-ups × 1.6 attempts = 240,000 dial attempts a month, about 1,100 per working-day hour at peak. With 3-minute answered calls and 40% answered, that is about 15 concurrent calls on average and 60 at peak, so 3–4 workers plus headroom.
- **Cost per completed call (assumption, re-quote with vendors):** telephony £0.03/min × 3 = £0.09; STT £0.02/min × 1.5 = £0.03; TTS about £0.03; LLM about 6 turns × 1.5k tokens ≈ £0.02; infrastructure about £0.02. Total about **£0.19** per completed call.

## 10. Engineering trade-offs

| Decision | Options | Chosen | Reason |
|---|---|---|---|
| Telephony | Build (SIP + LiveKit) vs buy (Twilio Voice) vs reuse EMMA's route | Reuse the practice/EMMA route where possible, pinned to UK/IE; keep the adapter seam | One carrier relationship per practice; Twilio defaults to the US region unless pinned |
| Pipeline | Cascaded STT→LLM→TTS vs speech-to-speech | Cascaded, on Pipecat or LiveKit Agents; speech-to-speech only in shadow evaluation | No reliable latency gain from speech-to-speech in independent testing, and the text checkpoints carry the safety rules, redaction and audit |
| Cloud | AWS London vs Azure UK | Azure UK South | Matches EMMA's estate, assurance evidence and data residency (ADR-007) |
| Staff console | Build new vs EMMA Hub | EMMA Hub | Staff already work there; avoids a second WCAG/RBAC surface |
| LLM provider | Single vendor vs provider-agnostic | Provider-agnostic interface with a schema gate | Residency and contract terms may force a switch; the schema gate makes vendors swappable (ADR-002) |
| Orchestration | Single orchestrator vs multi-agent | Single orchestrator + state machine | Can be enumerated for the safety case (ADR-006) |
| Callbacks | Real-time warm transfer vs batch callbacks | Warm transfer for P1, tickets for P2/P3 | Emergencies need a human now; routine items batch well |
| Vector store | pgvector vs managed | pgvector (TF-IDF in the prototype) | One data store, same residency, small corpus (ADR-004) |
| Tool calls | Synchronous vs event-driven | Synchronous with keys and retries in-call; events for escalations and outcomes | The patient is waiting on the line for a booking; escalations must survive crashes |
