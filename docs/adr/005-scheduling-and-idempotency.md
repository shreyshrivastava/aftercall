# ADR-005: Scheduling and idempotency

Status: Accepted · Date: 2026-12-05

- Job IDs are UUIDv5 values built from `(plan_id, day_offset, attempt)`, so a duplicate webhook or a replayed job maps to the same ID and is dropped.
- Every write to an external API carries an `Idempotency-Key` built from UUIDv5 over `(action, call_id)`. Retries are allowed only for GET requests and keyed writes.
- Proof of concept store is in memory; production is Postgres (`follow_up_tasks`, `idempotency_keys` with unique constraints) plus a durable queue (SQS or Postgres `SKIP LOCKED`) with dead-letter.
