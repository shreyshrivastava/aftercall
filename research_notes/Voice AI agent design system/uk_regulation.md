# UK regulatory and assurance requirements: AI voice agent making outbound patient follow-up calls (as of Dec 2026)

Not legal advice. Researched 5 Dec 2026. Some findings come from search-result summaries and secondary sources (law firms, trade press), and are flagged where that matters. Verify against the primary pages before you rely on them.

## NHS assurance: DTAC, DSPT, DCB0129/DCB0160, NHS England AI/voice guidance

### Takeaway
To be bought by the NHS, the supplier needs a DTAC v2 submission (new form introduced 24 Feb 2026), a DSPT "Standards Met" status (now aligned to the Cyber Assessment Framework, CAF) and DCB0129 clinical safety documentation. The deploying organisation needs DCB0160. Both DCB standards were under review through 2026 with no revised version confirmed. NHS England's 2026 ambient-scribe guidance is the closest official AI-voice analogue, but it covers clinician-patient recording, not outbound agents.

### Cited Findings
- NHS England introduced an updated DTAC form (v2) on 24 Feb 2026. Buyers and manufacturers should switch from the old form before 6 Apr 2026. — [NHS Innovation Service](https://innovation.nhs.uk/news/updated-nhs-england-digital-technology-assessment-criteria-dtac-form-and-guidance/); [HTN, 25 Feb 2026](https://htn.co.uk/2026/02/25/digital-technology-assessment-criteria-refreshed-to-create-simpler-more-trusted-pathway-for-nhs-digital-innovation/)
- DTAC v2 changes reported: scope now follows NICE's definition of digital health technologies; fewer questions; the requirement for the Clinical Safety Officer to have NHS Digital training was dropped; the DPIA must follow NHS England's template; suppliers must provide transparency materials and terms. — [HTN](https://htn.co.uk/2026/02/25/digital-technology-assessment-criteria-refreshed-to-create-simpler-more-trusted-pathway-for-nhs-digital-innovation/); [Burges Salmon](https://www.burges-salmon.com/articles/102mnjh/new-nhs-digital-technology-assessment-criteria-what-health-tech-suppliers-need-t) (secondary)
- techUK/DHSC describe v2 as an interim step pending larger reform. The transition is advisory, and procurements already under way do not need to resubmit. — [techUK roundup](https://www.techuk.org/resource/event-roundup-dtac-reform-joint-policy-unit-webinar-with-the-department-of-health-and-social-care-and-nhs-england.html)
- The DTAC page on transform.england.nhs.uk stopped being updated from 31 Mar 2026; content is moving to digital.nhs.uk. — [NHS Transformation Directorate](https://transform.england.nhs.uk/key-tools-and-info/digital-technology-assessment-criteria-dtac)
- DCB0129 (manufacturer) and DCB0160 (deployer) are mandatory information standards under s.250 of the Health and Social Care Act 2012. Current versions date from 2018 (DCB0129 v4.2, DCB0160 v3.2). — [NHS England supporting information](https://england.nhs.uk/long-read/national-review-of-clinical-risk-management-standardsdcb0129-and-dcb0160-supporting-information/)
- The national review began Dec 2024, ran 11 focus groups Jan–Jul 2025, and held a public consultation from 29 Jun to 11 Sep 2026 (now closed). — [NHS England Engage](https://www.engage.england.nhs.uk/patient-safety/national-review-of-clinical-risk-management-standa/); [Digital Health](https://www.digitalhealth.net/2024/12/nhs-england-launches-digital-clinical-safety-standards-review/)
- DSPT 2025-26 (v8) is aligned to CAF, with independent assessment guides covering IT suppliers (deadline 30 Jun 2026). v9 aligns to CAF v4.0. — [DSPT Help](https://www.dsptoolkit.nhs.uk/Help/64); [DSPT News](https://dsptoolkit.nhs.uk/News/DSPT-Changes); [CAF-aligned DSPT supply chain guidance](https://digital.nhs.uk/cyber-and-data-security/guidance-and-resources/caf-aligned-dspt-guidance/objective-a/supply-chain)
- NHS standard terms reportedly require suppliers to hold and maintain DSPT "Standards Met". — [FOI response, CLCH](https://clch.nhs.uk/about-us/foi/foi-requests/foi202526296) (secondary); [NHSBSA T&Cs Apr 2026](https://www.nhsbsa.nhs.uk/sites/default/files/2026-06/NHSBSA%20Standard%20Terms%20and%20Conditions%20April%202026.pdf)
- NHS England's guidance on AI-enabled ambient scribing (v2, 24 Mar 2026) was developed with the ICO and the National Data Guardian. It says patients must be informed at the start of the session, a patient's dissent means the tool cannot be used, and outputs must be checked for errors. It complements the self-certified AVT Supplier Registry. — [NHS England](https://www.england.nhs.uk/long-read/guidance-on-the-use-of-ai-enabled-ambient-scribing-products-in-health-and-care-settings); [Digital Health, Apr 2026](https://www.digitalhealth.net/2026/04/nhse-publishes-fresh-guidance-on-safe-use-of-ambient-scribes/)

### Inferences
- Evidence pack to plan for: completed DTAC v2 form; DSPT Standards Met (supplier); DCB0129 Clinical Safety Case Report and Hazard Log signed by a registered clinician acting as CSO; support for the deploying trust's DCB0160; NHS-template DPIA; transparency materials; DCB0160-ready safety case. Lead time: hazard log entries covering mis-recognition, missed escalation, wrong-patient calls and failed handover to a human.
- By analogy with the ambient-scribe guidance, tell the patient at the start of the call that it is an AI and offer an opt-out or a human route. Reasonable, but not a direct mandate for outbound agents.
- DCB0129/0160 may be revised in 2027. Design the safety process so it can move to a new version.

### Gaps
- No NHS England guidance found that specifically covers outbound AI voice agents or automated patient-communication calls.
- The outcome of the DCB review and any publication date for revised standards are unknown.
- The exact DSPT v9 supplier assertions were not read from the primary spreadsheets.

## MHRA: software/AI as a medical device

### Takeaway
Whether the agent is a medical device depends on its intended purpose. Reminders, scheduling and administrative follow-up are likely not devices. Symptom checking, triage, risk-scoring, or deciding escalation or care pathway without clinician review likely are. GB post-market surveillance rules have applied since 16 Jun 2025, and a broader reform was in draft in 2026.

### Cited Findings
- Software and AI are regulated as medical devices under the Medical Devices Regulations 2002 when the intended purpose meets the device definition. The MHRA's intended-purpose guidance is the starting point. — [MHRA: crafting an intended purpose for SaMD](https://www.gov.uk/government/publications/crafting-an-intended-purpose-in-the-context-of-software-as-a-medical-device-samd/crafting-an-intended-purpose-in-the-context-of-software-as-a-medical-device-samd); [MHRA SaMD/AIaMD guidance](https://www.gov.uk/government/publications/software-and-artificial-intelligence-ai-as-a-medical-device/software-and-artificial-intelligence-ai-as-a-medical-device)
- MHRA AVT guidance (29 Jul 2026, with NHS England): transcription, summarisation, letter drafting and code suggestion alone are not devices. Products intended to support diagnosis, treatment or prevention, or to "take automated action such as placing orders without clinician review", are devices. The guidance does not cover triage or patient-facing use. — [MHRA press release](https://www.gov.uk/government/news/mhra-clarifies-regulatory-status-of-ambient-voice-technologies-used-in-the-nhs); [AVT guidance](https://www.gov.uk/government/publications/ambient-voice-technology-enabled-products/ambient-voice-technology-enabled-products); [NHS England AVT device page](https://www.england.nhs.uk/long-read/medical-device-regulation-for-ambient-voice-technology-products/)
- The GB PMS Regulations took effect 16 Jun 2025. They require a PMS plan and system proportionate to risk, plus stricter incident reporting and corrective-action duties. — [MHRA news](https://www.gov.uk/government/news/mhra-guidance-on-new-medical-devices-post-market-surveillance-requirements); [CMS](https://cms.law/en/gbr/legal-updates/new-post-market-medical-device-surveillance-regulations-take-effect-in-great-britain)
- Draft amending regulations were reportedly published May 2026, described as the biggest overhaul since Brexit. A further 2026 SI on pre-market requirements and international reliance was planned. — [Brodies](https://brodies.com/insights/healthcare-and-life-sciences/mhra-clarifies-that-ai-scribes-are-not-automatically-medical-devices/) (secondary); [gov.uk implementation](https://www.gov.uk/government/publications/implementation-of-the-future-regulation-of-medical-devices)
- AI Airlock: Phase 2 report (Jun 2026) recommends a lifecycle approach with PMS designed in from the start, and covers predetermined change control plans (PCCPs). Phase 3 was announced 6 Oct 2026 and focuses on PMS and lifecycle oversight. Reports are not formal MHRA policy. — [AI Airlock collection](https://www.gov.uk/government/collections/ai-airlock-a-regulatory-sandbox-for-ai-enabled-medical-devices); [Phase 2 report](https://assets.publishing.service.gov.uk/media/6a676af523e57bd0a0ea6852/AI_Airlock_Phase_2_Programme_Report_v2.pdf)
- Software and AI as a Medical Device Change Programme roadmap. — [gov.uk](https://www.gov.uk/government/publications/software-and-ai-as-a-medical-device-change-programme/software-and-ai-as-a-medical-device-change-programme-roadmap)

### Inferences
- Write a narrow intended purpose, e.g. "administrative follow-up and structured information capture; all clinical content routed to a clinician". It is the main lever on device status. If the agent asks about symptoms and decides urgency or signposting (for example "go to A&E" or "no action needed"), assume it is a device. Under UK MDR 2002 that is likely Class I by default, but expect up-classification under the reforms. A UKCA/CE route, PMS plan and PCCP would then be needed.
- Even if it is not a device, apply the device-style lifecycle monitoring recommended by AI Airlock, since it also feeds DCB0129.

### Gaps
- No MHRA guidance found specifically on triage/signposting chatbots or voice agents in 2025–26. The status of the promised dedicated AIaMD framework and the final reform SI was not confirmed.

## ICO / data protection: UK GDPR, DUAA 2025, special category data, call recording

### Takeaway
DUAA data-protection changes are in force. The automated decision-making (ADM) reforms and recognised legitimate interest took effect 5 Feb 2026. Health data is still special category data. NHS follow-up calls would normally rely on public task plus the Art 9(2)(h) health/social care condition, with a DPIA, transparency information, and meaningful human involvement for any significant decision.

### Cited Findings
- DUAA received Royal Assent 19 Jun 2025. The main Part 5 data protection changes, including ADM amendments that remove the qualifying-lawful-basis restriction for most ADM, commenced 5 Feb 2026. The ICO says all DUAA data protection provisions are now in force. — [gov.uk commencement plans](https://www.gov.uk/guidance/data-use-and-access-act-2025-plans-for-commencement); [gov.uk DP changes](https://www.gov.uk/guidance/data-use-and-access-act-2025-data-protection-and-privacy-changes); [ICO](https://ico.org.uk/about-the-ico/what-we-do/legislation-we-cover/data-use-and-access-act-2025/the-data-use-and-access-act-2025-what-does-it-mean-for-organisations); [DLA Piper](https://privacymatters.dlapiper.com/2026/02/uk-commencement-of-the-data-protection-provisions-in-the-data-use-and-access-act/)
- The ICO consulted on draft ADM/profiling guidance. Final publication was not confirmed. The ICO describes ADM as a decision made "without any meaningful human involvement". — [ICO consultations, Aug 2025](https://ico.org.uk/about-the-ico/media-centre/news-and-blogs/2025/08/ico-launches-consultations-for-data-use-and-access-act-2025-amendments/); [ICO individual rights](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/individual-rights)
- Recognised legitimate interest: a new lawful basis with five pre-approved conditions and no balancing test, though necessity must still be shown and recorded. Final ICO guidance 23 Mar 2026. — [ICO RLI guidance](https://ico.org.uk/for-organisations/recognised-legitimate-interest-guidance/what-is-the-recognised-legitimate-interest-basis/)
- Ambient-scribe guidance (with ICO/NDG input): explicit consent is not needed for individual care, but patients must be informed and an objection must be respected. — [NHS England](https://www.england.nhs.uk/long-read/guidance-on-the-use-of-ai-enabled-ambient-scribing-products-in-health-and-care-settings)

### Inferences
- RLI is a UK GDPR Art 6 basis only. It does not supply an Art 9 condition for health data. Public authorities performing their tasks cannot rely on legitimate-interest-type bases, so NHS deployers would still use Art 6(1)(e) plus Art 9(2)(h)/DPA 2018 Sch 1. This is reasoning, not a cited ICO statement.
- Post-DUAA, ADM on special category data still carries restrictions and safeguards: information about the decision, the right to human intervention, and the right to contest. Clinical escalation decisions should therefore have a clinician in the loop and be designed so that human involvement is genuinely meaningful.
- Call recording and transcripts: tell the patient at the start of the call, state the purpose and retention period, include it in the DPIA, and keep it as part of the health record per the Records Management Code (see below).

### Gaps
- Final ICO ADM guidance status unconfirmed. The ICO's AI and data protection guidance was not re-checked for post-DUAA updates this session.
- No ICO statement found specifically on AI voice call recording.

## Ofcom / PECR: automated outbound calls, persistent misuse, CLI, AI disclosure

### Takeaway
PECR reg 19, which requires prior specific consent for automated calls, applies only to recorded direct-marketing calls. Genuine care or service follow-up calls are not marketing, but any promotional content would bring the call into scope. Ofcom's persistent misuse policy (automated calling, silent/abandoned calls, CLI misuse) applies regardless of content. Its updated CLI guidance took effect 29 Jan 2025.

### Cited Findings
- Reg 19 covers recorded matter for direct marketing via an automated calling system and needs specific prior consent. Rules are stricter than for live calls. — [legislation.gov.uk reg 19](https://www.legislation.gov.uk/uksi/2003/2426/regulation/19/made); [ICO telephone marketing](https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guide-to-pecr/electronic-and-telephone-marketing/telephone-marketing/)
- The ICO has warned (Sep 2025) that robo-call technology makes automated calls harder for the public to spot. — [ICO news](https://ico.org.uk/about-the-ico/media-centre/news-and-blogs/2025/09/warning-over-robo-calls-as-energy-firms-fined-half-a-million-pounds-for-unlawful-marketing-calls)
- Ofcom's persistent misuse policy (2016, applies from 1 Mar 2017) covers misuse of automated calling systems, silent/abandoned calls and CLI misuse. Penalties up to £2m. — [Ofcom statement](https://www.ofcom.org.uk/__data/assets/pdf_file/0024/96135/Persistent-Misuse-Policy-Statement.pdf); [Ofcom silent/abandoned calls](https://www.ofcom.org.uk/phones-and-broadband/unwanted-calls-and-messages/refresher-messaging-on-silent-and-abandoned-calls)
- Updated CLI guidance took effect 29 Jan 2025: a valid, dialable CLI is required, and 09 numbers are prohibited as CLI. A statement on scam calls from abroad was issued 21 Jul 2025. — [Ofcom CLI statement](https://www.ofcom.org.uk/__data/assets/pdf_file/0031/247486/statement-improving-accuracy-CLI-data.pdf); [Ofcom Jul 2025](https://www.ofcom.org.uk/phones-and-broadband/scam-calls-and-messages/consultation-tackling-scam-calls-from-abroad)

### Inferences
- Design requirements: present a valid UK CLI that the patient can call back and that reaches the provider; play an information message if no agent is available, and avoid silent calls (low connect latency); limit call attempts; never mix in marketing.
- I found no UK law that explicitly requires disclosure that the caller is an AI. Disclosure is still strongly indicated by UK GDPR transparency, the ambient-scribe guidance pattern, and the risk of impersonation and scam concerns.

### Gaps
- No ICO/Ofcom guidance found on whether a conversational AI counts as an "automated calling system" under reg 19. No explicit UK AI-disclosure rule for calls was found. Ofcom's abandoned-call numerical thresholds were not verified.

## Other: CQC, Caldicott, Records Management Code, accessibility/Equality Act

### Takeaway
These apply to the deploying provider and were not re-verified this session. They are listed as known frameworks to cite in the design doc after checking.

### Cited Findings
- None verified this session. (Search budget spent on the core regimes.)

### Inferences
- CQC: the provider remains accountable for safe care (Regulation 12 safe care and treatment, Regulation 17 good governance). Expect inspectors to want DCB0160 evidence, incident handling, and human oversight of AI outputs.
- Caldicott Principles (8 principles, including the 2020 principle on informing patients about how their information is used): apply to data minimisation on calls and to identity verification before disclosing information.
- NHS Records Management Code of Practice (NHS England/Transformation Directorate): call recordings and transcripts that inform care are part of the health record. Set retention schedules accordingly.
- Equality Act 2010 (reasonable adjustments, public sector equality duty) and the NHS Accessible Information Standard: provide alternatives for patients with hearing or speech impairment, limited English, or cognitive impairment; test speech recognition across accents. An Equality Impact Assessment is expected.

### Gaps
- Primary-source URLs and current versions for CQC guidance on AI, the Caldicott Principles, the Records Management Code (last major version 2023) and the Accessible Information Standard (reviewed 2024–25) are not verified here. Check them before citing.
