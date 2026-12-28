# Sign-off checklist

This is an engineering checklist, not legal advice. Every item below needs a named human to sign it off before any live data or pilot.

| ID | Item | Reviewer | Where |
|---|---|---|---|
| R-01 | Lawful basis (Art. 6(1)(e) public task, or (c)) and Art. 9(2)(h) health and social care condition, plus DPA 2018 Sch. 1 Part 1 para 2 | DPO, legal | docs/compliance/dpia.md |
| R-02 | Full DPIA (Art. 35) before any live data | DPO | docs/compliance/dpia.md |
| R-03 | Effect of the Data (Use and Access) Act 2025 amendments, including automated decision-making changes | Legal, DPO | docs/compliance/dpia.md |
| R-04 | Art. 22 position: does a booking or reschedule have a significant effect? A human is always reachable | DPO | docs/compliance/dpia.md |
| R-05 | Art. 28 processor contracts for STT, TTS, LLM, telephony and hosting; no training on patient data; UK/EEA residency; transfer mechanism (IDTA or UK Addendum) | Legal, procurement | docs/compliance/ropa.md |
| R-06 | Common law duty of confidentiality and Caldicott: is implied consent valid for an AI follow-up call? | Caldicott Guardian | docs/compliance/dpia.md |
| R-07 | Call recording: lawful basis, notice wording, retention | DPO, IG lead | docs/compliance/retention-schedule.md |
| R-08 | Medical device qualification under UK MDR 2002 | Regulatory affairs | docs/compliance/mhra-device-assessment.md |
| R-09 | Retention periods per record type against the Records Management Code of Practice 2021 | Records manager | docs/compliance/retention-schedule.md |
| R-10 | Every `CLINICAL_APPROVAL_PENDING` item: greeting, check-in question, red-flag lexicon, emergency, 111, crisis and safeguarding scripts, clinical KB items | Clinical Safety Officer | src/aftercall/safety/engine.py, src/aftercall/dialogue/scripts.py, knowledge/ |
| R-11 | Hazard log and clinical safety case sign-off (DCB0129); deploying organisation DCB0160 | CSO (manufacturer and deployer) | docs/compliance/hazard-log.md |
| R-12 | Safety classifier acceptance: the rule layer catches only 4 of the 20 red flags it was not written for; a real classifier and a clinician-authored corpus are required | CSO | reports/eval/2026-12-28-qwen3-8b.md |
| R-13 | Safeguarding escalation route and out-of-hours cover | Safeguarding lead | src/aftercall/handover/service.py |
| R-14 | SLA values (P1 5 min, P2 60 min, P3 24 h) and warm-transfer staffing | Operations, CSO | src/aftercall/handover/service.py |
| R-15 | Weekend calling (currently allowed; only bank holidays excluded) and the per-day/per-plan attempt caps | Operations, IG | src/aftercall/scheduler/planner.py |
| R-16 | Caller ID presentation, Ofcom persistent-misuse policy, and PECR confirmation that there is no marketing content | Legal | src/aftercall/voice/pipeline.py |
| R-17 | Identity policy: are two identifiers enough? How to handle proxy callers and carers? | IG lead, CSO | src/aftercall/identity.py |
| R-18 | Breach process: detection, 72-hour ICO notification, DSPT incident reporting | DPO, SIRO | docs/compliance/dpia.md |
| R-19 | Accessibility: WCAG 2.2 AA for the staff website (automated checks pass, but no accessibility audit yet), Equality Act duties, interpreter access | Accessibility lead | docs/system-design.md §8 |
| R-20 | DTAC and DSPT submission evidence | IG lead, CISO | docs/compliance/dtac-dspt-evidence.md |
| R-21 | Privacy notice wording | DPO | docs/compliance/privacy-notice.md |
| R-22 | Product name trademark check and NHS identity guidelines (no NHS logo without permission) | Legal, brand | README.md |
| R-23 | IM1 wire format and pairing (partner-only spec); Accurx task and EMMA Hub ticket APIs. No adapter is built yet | QuantumLoopAI integration lead, supplier pairing | docs/adr/007-align-with-emma-platform.md |
