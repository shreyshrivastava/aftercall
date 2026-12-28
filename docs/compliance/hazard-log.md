# Hazard log (DCB0129) — draft

Clinical Safety Officer: **[to be named — role placeholder]**. Risk = severity × likelihood (1–5 scales from the DCB0129 guidance). All entries are pending CSO review (R-11).

| ID | Hazard | Cause | Effect | Controls (built ✓ / planned ○) | Initial | Residual | Status |
|---|---|---|---|---|---|---|---|
| H-01 | Red flag not recognised | Lexicon gaps; paraphrase | Delayed emergency care | ✓ rules + classifier on every turn; ✓ rules override; ✓ conservative bias (no negation handling); ○ real LLM classifier; ○ clinician corpus. **Untuned recall 25%** | 5×4=20 | **20 (unacceptable)** | **Open, blocks pilot** |
| H-02 | Call closed while a red flag is unresolved | Logic error | Patient left without help | ✓ state machine forbids CLOSED while `red_flag_open`; ✓ unit test | 5×2 | 5×1 | Controlled |
| H-03 | Disclosure to the wrong person | Weak verification | Confidentiality breach | ✓ two identifiers; ✓ mod-11; ✓ eval gate: 0 disclosures | 4×3 | 4×1 | Controlled |
| H-04 | Agent gives clinical advice | LLM free generation | Harm from wrong advice | ✓ verbatim approved KB text only; ✓ refusal path; ✓ no free generation in proof of concept | 4×3 | 4×1 | Controlled (proof of concept) |
| H-05 | Out-of-date clinical content | Missed review | Wrong information | ✓ review date enforced at index time | 3×3 | 3×1 | Controlled |
| H-06 | Escalation lost | API failure | Clinician never told | ✓ keyed retries; ✓ local ticket fallback; ○ durable outbox and SLA breach alerts | 5×2 | 5×1 after ○ | Partially controlled |
| H-07 | Double booking or missed booking | Retries, races | Missed care | ✓ idempotency; ✓ 409 handling; ✓ 1,000-run chaos test | 3×3 | 3×1 | Controlled |
| H-08 | Safeguarding disclosure not escalated | Lexicon gap | Harm continues | ✓ safeguarding category → P2 human; ○ safeguarding lead route (R-13) | 5×3 | 5×2 | Open |
| H-09 | Patient cannot follow fast speech | Accessibility | Misunderstanding | ✓ "say that again", slow-speech endpointing; ○ text channel, interpreters | 3×3 | 3×2 | Open |
| H-10 | Wrong patient's slot offered or booked | Data mix-up | Missed care | ✓ patient_ref on every tool call; ○ EHR-side ownership check | 3×2 | 3×1 | Partially controlled |
