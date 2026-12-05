# Retention schedule (draft — R-09)

Periods are placeholders implemented in `src/patientflow/retention.py`. Each must be checked against the NHS Records Management Code of Practice 2021 retention schedule by the records manager.

| Record | Proposed period | Basis to confirm | Disposal |
|---|---|---|---|
| Call audio | 30 days | Quality only; is recording necessary at all? (R-07) | Automated delete |
| Transcript turns | 8 years after last contact (adult) | Part of the GP/health record? | Archive to the EHR, then delete locally |
| Escalation summaries | 8 years | Health record | Archive to the EHR |
| Consent and opt-out | 8 years | Evidence of lawful processing | Delete |
| Audit events | 8 years | DSPT / accountability | Delete |
| Telemetry (IDs only) | 90 days | Operational | Automated delete |
| Idempotency keys | 7 days | Technical | Automated delete |
