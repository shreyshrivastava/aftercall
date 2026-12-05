# Conventions

- Python 3.12, `mypy --strict`, ruff (E,F,I,UP,B; 120 cols). Pydantic models at every boundary.
- Telemetry carries `patient_ref` / `call_id` only. Use `patientflow.log.event`, which redacts PHI keys and patterns.
- Every write to an external system carries an idempotency key. Every external call has a timeout (`TOOL_TIMEOUT_S`).
- Patient-facing text is in UK English, and every clinical script is marked `CLINICAL_APPROVAL_PENDING` until signed off.
- Shortcuts are marked `shortcut: <limit>, <when to upgrade>`.
- Conventional Commits. An architecture change needs an ADR in `docs/adr/`.
- Synthetic data only: names that are obviously fake, NHS numbers from the 999 range, phone numbers from the Ofcom drama ranges.
