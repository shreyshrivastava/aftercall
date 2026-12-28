# DPIA (draft) — UK GDPR Art. 35

DRAFT for DPO review (R-02). Not legal advice. A completed and signed DPIA must exist before any live data is used.

## 1. Processing
Outbound AI follow-up calls to patients after an upstream (Emma) interaction: a check-in using approved scripts, appointment changes, and escalation to humans. Data: pseudonymised patient reference, phone number, name and DOB (verification only, compared and not stored by AfterCall), call audio (transient), transcript turns, consent and opt-out, escalation summaries. Health data is special category data (Art. 9).

## 2. Lawful basis (R-01, to confirm)
- Art. 6(1)(e) public task (NHS-commissioned providers), or Art. 6(1)(f) for private providers. The DPO must decide.
- Art. 9(2)(h) health or social care, with DPA 2018 Sch. 1 Part 1 para 2, under a health professional's duty of confidentiality.
- Common law duty of confidentiality: implied consent for direct care (R-06).

## 3. Necessity and proportionality
- Minimisation: identifiers are never sent to the LLM; telemetry uses IDs only; voicemail has no detail; summaries are capped at 150 words of verbatim quotes.
- Purpose limitation: direct care administration only. No marketing, no model training.
- Data subject rights: export (`GET /patients/{id}/export`) and objection/erasure (`DELETE /patients/{id}/followups`) are **built**. Rectification goes through the EHR, which is the source of truth.
- Art. 22: no solely automated decision with significant effect. Bookings are patient-requested, and a human is reachable at every state (R-04). The Data (Use and Access) Act 2025 changes to ADM need review (R-03).

## 4. Risks and mitigations
| Risk | Likelihood | Severity | Mitigation | Residual |
|---|---|---|---|---|
| Disclosure to the wrong person | Medium | High | Two identifiers; nothing disclosed on failure; voicemail rule | Low |
| Missed red flag | **High (proof of concept)** | High | Rules + classifier; untuned recall 25% → **not acceptable for live use** | **High until H-01 is closed** |
| Vendor misuse of data | Low | High | Art. 28 contracts, no training, UK/EEA (R-05) | Low |
| Over-calling or harassment | Low | Medium | Window, caps, immediate opt-out | Low |
| Breach | Low | High | Encryption, RBAC, audit; breach runbook with ICO notice within 72 h (Art. 33) and DSPT incident report (R-18) | Low |

## 5. Breach handling
Detect (alerts on access anomalies or redaction failures) → record in the breach log within 24 h → assess risk → notify the ICO within 72 h if required → notify data subjects if high risk → notify the controller (the provider) without undue delay, as processor.

## 6. Sign-off
DPO: ________ · Caldicott Guardian: ________ · SIRO: ________ · Date: ________
