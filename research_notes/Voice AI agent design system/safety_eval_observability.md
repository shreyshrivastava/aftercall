# Safety Guardrails, Evaluation and Observability for Healthcare Voice AI Agents (as of Dec 2026)

Evidence labels used below: [PEER] = peer-reviewed; [PREPRINT] = arXiv/medRxiv, not peer-reviewed; [VENDOR] = company or tool-vendor claim; [PRESS] = university/NHS press release; [BLOG] = third-party blog.
Retrieval date for all sources: 2026-12-05. These notes came from search-result summaries plus limited page reading, so the figures should be checked against the primary sources before anyone quotes them.

## Guardrail architectures (rules + classifiers, cascaded vs S2S, escalation, hallucination control, prompt injection, PHI redaction)

### Takeaway
The best-documented production pattern is a multi-model "constellation": a conversational primary agent plus specialist safety and checker agents, with identity verification required before any PHI is used. Redacting PHI upstream of the LLM, with post-call batch verification, is the common data-protection pattern. Audio prompt injection is an active threat for both cascaded and end-to-end speech models, and published defences are still immature.

### Cited Findings
- [PREPRINT/VENDOR] Hippocratic AI's Polaris (2024) uses a stateful primary agent that drives a patient-friendly conversation. Specialist support agents cover tasks done by nurses, social workers and nutritionists (e.g. medication and lab checks). Nurses rated responses and rewrote bad ones, and those rewrites fed RLHF. — [arXiv 2403.13313, Mar 2024](https://arxiv.org/abs/2403.13313)
- [VENDOR] Hippocratic AI says the design separates conversational fluency from medical reasoning, and PHI enters the conversation only after identity verification succeeds. — [Hippocratic AI Polaris 1 page](https://hippocraticai.com/polaris-1/)
- [PREPRINT/VENDOR] A 2026 Hippocratic AI preprint argues that "healthcare-grade safety cannot rely on a single LLM". It reports more than 10M real patient calls and a "clinical safety score of 99.9%". The methodology is self-reported and I found no independent replication. — [arXiv 2603.29893, 2026](https://arxiv.org/pdf/2603.29893)
- [BLOG/VENDOR] For streaming PHI redaction, the advice is to redact both the audio buffers and the transcripts before text reaches the LLM. Sliding-window buffering catches entities split across chunks. — [dev.to / Vaiu AI](https://dev.to/vaiu-ai/how-to-redact-phi-in-live-voice-streams-before-the-llm-3o2n)
- [VENDOR] Deepgram recommends streaming redaction for live agents plus post-call batch verification. It says no tool detects 100% of identifiers, so human review is still needed for HIPAA. — [Deepgram PII redaction guide](https://deepgram.com/learn/pii-redaction-developer-guide-speech-api-setup)
- [VENDOR] HIPAA Safe Harbor requires removing all 18 identifiers. Voice recordings with identifiable voice characteristics are themselves PHI, so deleting the audio once a redacted transcript exists removes the voice-biometric identifier. — [Bland AI blog](https://www.bland.ai/blog/phi-redaction)
- [VENDOR] AssemblyAI describes built-in "guardrails" that strip or block sensitive information before it reaches downstream systems. — [AssemblyAI blog](https://assemblyai.com/blog/voice-ai-guardrails-built-in-protection-compliance-quality-cost-control)
- [PREPRINT] The "Flanking Attack" hides a harmful instruction among benign spoken questions. It was tested on six audio LLM systems, covering both cascaded STT-to-LLM pipelines and end-to-end models, so cascading alone is not a defence. — [arXiv 2502.00735](https://arxiv.org/pdf/2502.00735)
- [PREPRINT] AudioJailbreak shows a universal, asynchronous audio suffix that jailbreaks end-to-end audio-language models across different prompts. — [arXiv 2505.14103](https://arxiv.org/html/2505.14103v3)
- [PREPRINT] SWhisper (Mar 2026) delivers inaudible jailbreaks as near-ultrasonic audio, which microphone nonlinearity demodulates into a normal command. The authors say it generalises to prompt injection. — [arXiv 2603.13847](https://arxiv.org/abs/2603.13847)
- [PREPRINT] "Auditory prompt injection" needs only access to the audio data, and its perturbations are perceptually stealthy. — [arXiv 2604.14604, Apr 2026](https://arxiv.org/abs/2604.14604)
- [PREPRINT] A 2026 survey proposes a taxonomy of audio jailbreaks (literal, narrative framing, content dilution) and analyses costs and defences. — [arXiv 2605.30031](https://arxiv.org/pdf/2605.30031)

### Inferences
- A cascaded pipeline (STT, then text LLM, then TTS) has one structural advantage: a text transcript exists, so deterministic red-flag keyword rules, text classifiers and PHI redaction can run on it before the LLM sees anything. A speech-to-speech model has no such checkpoint, so these checks have to run on a parallel ASR transcript.
- The pattern that emerges is layered: deterministic rules for emergencies ("chest pain", "can't breathe", suicidal ideation) that trigger a hard-coded escalation script or handoff, then an LLM classifier for fuzzier risk, then a checker agent on outputs. Polaris is the clearest published example of the checker-agent layer.

### Gaps
- I found no published head-to-head comparison of guardrail accuracy between cascaded and S2S architectures in healthcare.
- I found no NeMo Guardrails or Guardrails-AI healthcare deployment case study with metrics.
- I found no peer-reviewed numbers for how well defences hold up against audio prompt injection in clinical agents.
- I did not specifically search for evidence on RAG grounding or constrained scripts reducing hallucinations in voice agents. Ufonia's Dora uses a constrained, protocol-driven call structure (see the deployments section), but I could not confirm the technical details.

## Evidence on LLM accuracy at urgent-symptom and red-flag detection and triage

### Takeaway
LLM triage accuracy is moderate and very sensitive to how the test is set up. The most-cited 2026 result is that ChatGPT Health under-triaged about 52% of physician-agreed emergencies. A critique shows the rate falls to about 17% with structured scaffolding, so the elicitation format is itself a safety control.

### Cited Findings
- [PEER] A systematic review of 19 studies (npj Digital Medicine, Mar 2025) found self-triage accuracy of 57.8–76.0% for LLMs, 11.5–90.0% for symptom-assessment apps and 47.3–62.4% for laypeople. — [PubMed 40133390](https://pubmed.ncbi.nlm.nih.gov/40133390/)
- [PEER] In a 2025 vignette study (BMC Health Services Research), GPs correctly triaged 85.7% of emergency vignettes and online symptom checkers (not LLMs) 76.9%. The difference was not statistically significant, but the authors raised safety concerns. — [UCL Discovery PDF](https://discovery.ucl.ac.uk/10214938/1/s12913-025-13353-w.pdf)
- [PEER] Nature Medicine (published 2026-02-23, Mount Sinai): 60 clinician-written vignettes in a factorial design produced 960 responses. ChatGPT Health under-triaged about 52% (51.6%) of cases that three physicians agreed needed emergency care. Testing ran 9–11 Jan 2026. — [Nature Medicine supplement, DOI 10.1038/s41591-026-04297-7](https://media.springernature.com/original/springer-static/esm/art%3A10.1038%2Fs41591-026-04297-7/MediaObjects/41591_2026_4297_MOESM1_ESM.pdf); [Medical Economics](https://www.medicaleconomics.com/view/chatgpt-health-missed-half-of-medical-emergencies-in-first-independent-safety-test)
- [PREPRINT] In a critique (Fraile Navarro, Magrabi, Coiera, Mar 2026), under-triage was 17% with the exact structured scaffold, 50% with free-text answers and 21% with a forced-letter answer to a naturalistic message. These results come from other models, not ChatGPT Health. — [arXiv 2603.11413](https://arxiv.org/html/2603.11413v1)
- [PREPRINT] A psychiatric-vignette benchmark of 15 chatbots found under-triage in 5.6% of emergency trials. It used different vignettes, so it is not directly comparable. — [arXiv 2604.25415](https://arxiv.org/pdf/2604.25415)
- [PEER] In a randomized study, lay participants using GPT-4o, Llama 3 or Command R+ did not identify the correct disposition any better than a control group. Human-LLM interaction is a failure mode in its own right. — referenced in search results for [PMC11792721 / medRxiv 2024.09.13.24313657](https://medrxiv.org/content/10.1101/2024.09.13.24313657v1.full.pdf)
- Ongoing UK work includes an NIHR-funded Oxford evaluation of AI triage in the NHS and a registered AI Triage Accuracy protocol that compares an LLM with clinician triage (NCT07237919). I found no results yet. — [Oxford NIHR protocol](https://www.phc.ox.ac.uk/files/research/nihr521259-ai-triage-protocol-v1-4.pdf/view); [NCT07237919 protocol](https://cdn.clinicaltrials.gov/large-docs/19/NCT07237919/Prot_SAP_001.pdf)

### Inferences
- Failure modes to design for:
  - Under-triage of emergencies when the input is free-form and unstructured.
  - Inconsistent crisis safeguards. One report said suicidal-ideation safeguards fired inconsistently, but I could not verify this.
  - Users failing to get the right answer out of a capable model.
- Implication for voice: run structured slot-filling or red-flag checklists, plus deterministic escalation rules. Do not rely on free-form LLM judgement for urgency.

### Gaps
- I found no study that directly compares an LLM voice agent with NHS 111 (NHS Pathways) clinicians on red-flag recall.
- I found no published safety-recall figures from spoken (audio) triage, as opposed to text vignettes.
- I could not verify the per-urgency breakdown or the suicide-safeguard counts in the Nature Medicine study. Both came from LinkedIn posts.

## Real healthcare voice agent deployments and their safety controls

### Takeaway
Ufonia's Dora has the strongest peer-reviewed record: narrow-scope cataract follow-up with clinician supervision, and high sensitivity at the cost of low specificity. Hippocratic AI's evidence is large-scale but mostly self-published.

### Cited Findings
- [PEER] Dora R1 (Oxford/Imperial, eClinicalMedicine) called cataract patients about 3 weeks after surgery while an ophthalmologist supervised in real time. Of 117 patients Dora recommended for discharge, 11 (9%) later had unexpected management changes, and the supervising clinician had also recommended discharge for all 11. The authors call for larger real-world evaluation across more Trusts. — [Imperial Spiral record](https://spiral.imperial.ac.uk/entities/publication/a38e0602-857a-444c-a9ed-fcadfe67aa40); [OUH news](https://www.ouh.nhs.uk/news/articles/2102/)
- [PRESS] Newcastle/OUH reported strong agreement between Dora and clinicians, a saving of about £35 per patient, and mostly accepting patients, though some worried about the lack of a "human element" when complications arise. — [Newcastle University press, Jul 2024](https://www.ncl.ac.uk/press/articles/archive/2024/07/aicataractcarepathway)
- [PEER] The Dutch version, Dora-NL1 (JMIR Formative Research, 2025), had 100% sensitivity and 42% specificity against clinician-led telephone calls at week 1, with no missed clinical concerns. At week 4 it missed 4 patients (4.1%) who needed unplanned assessment compared with in-person follow-up. — [JMIR Formative 2025;e72574](https://formative.jmir.org/2025/1/e72574/PDF)
- The registered UK evaluation (ISRCTN16038063 / NCT05213390) measures safety through complications in the health record up to 90 days after surgery and through agreement with face-to-face management. I found no published results. — [ISRCTN16038063](https://www.isrctn.com/ISRCTN16038063)
- [PRESS] A 2026 Newcastle trial is extending Dora to long-term illness. York University is designing a safety framework to monitor the technology during the trial. — [Newcastle press, Nov 2026](https://www.ncl.ac.uk/press/articles/latest/2026/11/dora/)
- A Plymouth University project is investigating the safety of the AI telemedicine system. — [Plymouth news](https://plymouth.ac.uk/news/project-investigates-safety-of-ai-powered-telemedicine-system)
- [PREPRINT/VENDOR] Hippocratic AI reported Polaris as "strikingly close" to US-licensed nurses on medical safety, clinical readiness, conversational quality and bedside manner. It announced phase-3 testing with at least 5,000 nurses and 500 physicians. — [arXiv 2403.13313](https://arxiv.org/abs/2403.13313); 10M+ calls and a 99.9% safety score are self-reported in [arXiv 2603.29893](https://arxiv.org/pdf/2603.29893)

### Inferences
- The controls that recur in deployments are a narrow clinical scope, a protocolised question set, a bias toward over-referral (Dora-NL1 traded specificity for sensitivity), a human clinician in or on the loop at first, follow-up of outcomes in the health record, and an external safety framework.

### Gaps
- I did not research other NHS voice-agent pilots in depth (e.g. NHS 111 AI pilots, or appointment and admin voicebots from vendors such as Infinitus, Assort or Hyro). I found no outcome publications for them in this pass.

## Evaluation (simulated callers, scenario suites, LLM-as-judge, voice metrics, tools)

### Takeaway
Commercial platforms (Coval, Hamming, Cekura, Evalion) run synthetic-caller simulations scored by LLM judges. The only independent comparison of them is a preprint, and it found clear differences between platforms. Academic work (EVA-Bench, 2026) says no benchmark yet covers both realistic simulation and the full range of voice failure modes.

### Cited Findings
- [PREPRINT] "Testing the Testers" compared Evalion, Coval and Cekura against human judgments. Evalion scored highest on simulation quality. Cekura reached perfect precision (1.000) on several metrics. The paper cites healthcare as a mission-critical motivating domain. — [arXiv 2511.04133](https://arxiv.org/html/2511.04133v1)
- [PREPRINT] EVA-Bench (2026) argues that no existing benchmark jointly handles realistic simulated conversations and measurement of the full scope of voice-specific failure modes. — [arXiv 2605.13841](https://arxiv.org/abs/2605.13841)
- [VENDOR] Cekura's healthcare offering places simulated patient calls to a clinical voice agent and scores every transcript for workflow order, tool calls, transcription accuracy and PHI handling. It says it signs BAAs and redacts PII in stored transcripts. — [Cekura healthcare page](https://www.cekura.ai/discover/voice-ai-testing-healthcare)
- [BLOG] Coval generates synthetic callers across thousands of scenarios. Hamming offers high-volume automated call simulation and QA. — [HackerNoon 2026 tools roundup](https://hackernoon.com/best-voice-agent-evaluation-and-testing-tools-in-2026)
- [VENDOR] OpenAI publishes a cookbook for evaluating voice agents. — [OpenAI cookbook](https://developers.openai.com/cookbook/examples/audio/voice_agent_evaluation)

### Inferences
- A sensible eval stack for healthcare:
  - A scenario suite that over-samples red-flag and crisis callers.
  - Adversarial callers covering prompt injection, accents, noise and barge-in.
  - LLM-as-judge with rubrics that are calibrated against clinician labels.
  - Voice metrics: WER on medical terms, p50/p95 latency, interruption and barge-in handling, task success, and correct escalation.
- The format-sensitivity result from the triage section implies that scenario suites should include naturalistic, free-form presentations, not only scaffolded ones.

### Gaps
- I found no published healthcare-specific thresholds (e.g. target p95 latency or a WER ceiling). I did not research Braintrust in this pass.
- I found no peer-reviewed validation of LLM-as-judge agreement with clinicians for voice transcripts.

## Observability (per-turn tracing, recordings, drift, human review)

### Takeaway
Per-turn OpenTelemetry tracing is now built into both major open-source voice frameworks (Pipecat and LiveKit Agents), with spans for STT, LLM, TTS and tools that export to Langfuse or LangSmith. Human review of a sample of calls and outcome linkage come from clinical deployments, not from tooling.

### Cited Findings
- Pipecat has built-in OpenTelemetry spans arranged as conversation, then turn, then stt/llm/tts children. — [Pipecat OTel docs](https://docs.pipecat.ai/api-reference/server/utilities/opentelemetry); [Langfuse Pipecat integration](https://langfuse.com/integrations/frameworks/pipecat) (integration announced [2025-05-29](https://langfuse.com/changelog/2025-05-29-pipecat-integration.md))
- LiveKit Agents instruments each session with OTel spans (the same ones behind "Agent insights"). Langfuse captures session start, agent turns, LLM node runs, function tool calls, TTS processing and end-of-turn detection. Spans can export to Langfuse and LiveKit Cloud at the same time. — [LiveKit tracing docs](https://docs.livekit.io/deploy/observability/tracing/); [Langfuse LiveKit integration](https://langfuse.com/integrations/frameworks/livekit/) (announced [2025-07-25](https://langfuse.com/changelog/2025-07-25-livekit-integration))
- LangSmith also supports Pipecat tracing. — [LangChain docs](https://docs.langchain.com/langsmith/trace-with-pipecat/index.html)
- In clinical practice, Dora's evaluations used real-time clinician supervision and checked 90-day health-record outcomes, a form of outcome-linked monitoring. — [ISRCTN16038063](https://www.isrctn.com/ISRCTN16038063)
- [VENDOR] Deepgram recommends post-call batch re-checks of redaction, alongside human review. — [Deepgram](https://deepgram.com/learn/pii-redaction-developer-guide-speech-api-setup)

### Inferences
- Traces and recordings contain PHI, so redaction has to happen before export to the observability backend, or the backend must be self-hosted or covered by a BAA.
- Drift monitoring should track escalation rate, under-triage found through outcome linkage, and ASR WER by demographic or accent, along with the usual latency.

### Gaps
- I found no published case study of drift monitoring or human-review sampling rates in a production healthcare voice agent.
- Langfuse documentation exists in several SDK-version snapshots, so the setup code needs checking against current versions.
