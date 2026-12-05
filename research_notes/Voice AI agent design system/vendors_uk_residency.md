# Vendors for a UK healthcare voice agent — UK/EEA residency focus (researched 2026-12-05)

Method note: findings come from web search result summaries of vendor docs/blogs (pages not fully fetched). Dates are as given in the sources. Pricing, latency benchmarks and UK-accent accuracy figures were NOT verified in this pass and are listed under Gaps.

## STT: which vendors offer UK/EU regions, latency, accent and medical performance?

### Takeaway
Deepgram, AssemblyAI (streaming) and ElevenLabs (Enterprise) have documented EU endpoints. Speechmatics is UK-headquartered with ISO 27001:2022. None of the sources shows a UK-only (not EU) STT region for these vendors except Azure/Google UK regions (not verified here).

### Cited Findings
- Deepgram EU endpoint `api.eu.deepgram.com` is GA; covers STT, TTS, Voice Agent, Text Intelligence; same API keys. Hosted "within the EU" but the country may change; fixed country requires Deepgram Dedicated. Changelog dated 3 Dec 2025 — [Deepgram regional endpoints](https://developers.deepgram.com/reference/regional-endpoints); [changelog](https://developers.deepgram.com/changelog/2025/12/3); [GA blog](https://deepgram.com/learn/deepgram-eu-endpoint-now-generally-available)
- Deepgram Voice Agent "think" LLM runs at a third party; docs say no managed in-region LLM, so the LLM step may run outside the region — [Deepgram regional endpoints](https://developers.deepgram.com/reference/regional-endpoints)
- AssemblyAI streaming EU data zone `wss://streaming.eu.assemblyai.com/v3/ws`, "data stays in the EU". The default is edge routing to the nearest region, so you must pin the EU host. Examples use `universal-3-5-pro` — [AssemblyAI streaming endpoints and data zones](https://assemblyai.com/docs/streaming/endpoints-and-data-zones); [EU FAQ](https://assemblyai.com/docs/faq/do-you-offer-servers-in-the-eu)
- Speechmatics: ISO/IEC 27001:2022, SOC 2 Type II, GDPR, HIPAA; reports via its Trust Center — [Speechmatics docs security](https://docs.speechmatics.com/administration/security-and-compliance); [security page](https://page.speechmatics.com/security)
- No public Speechmatics Cyber Essentials or DSPT evidence was found in search results. That does not mean it lacks them — [same sources as above]
- ElevenLabs EU residency (applies to Scribe STT as well): Enterprise-only, isolated env, `api.eu.residency.elevenlabs.io` — [ElevenLabs data residency](https://elevenlabs.io/docs/overview/administration/data-residency)
- OpenAI EU residency (`eu.api.openai.com`) lists Text, Audio, Voice modes for Europe — [OpenAI data residency](https://developers.openai.com/api/docs/guides/data-residency)
- Azure Speech has a region list that includes UK regions (not opened in detail) — [Azure Speech regions](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/regions)

### Inferences
- For strict UK-only residency, Azure Speech (UK South) or a Speechmatics/Deepgram dedicated/self-hosted deployment is likely needed. Multi-tenant EU endpoints satisfy EEA residency but not UK-only residency.

### Gaps
- Streaming latency, UK English WER, and medical vocabulary/keyterm features for each vendor: no independent benchmark retrieved (e.g. Artificial Analysis STT not checked).
- Google Chirp europe-west2 availability: not checked.
- Pricing per minute for all STT vendors: not checked.

## TTS: TTFB, UK voices, EU residency

### Takeaway
ElevenLabs (Enterprise EU env plus Zero Retention Mode), Cartesia (Enterprise regional endpoints incl. a UK region), and Deepgram Aura (via EU endpoint) have documented EU or UK hosting options.

### Cited Findings
- Cartesia: dedicated regional deployments for Enterprise customers in US, EU, **UK**, India, Australia, with feature parity to api.cartesia.ai — [Cartesia regional endpoints](https://docs.cartesia.ai/enterprise/regional-endpoints)
- Cartesia markets Sonic to healthcare; on-prem available under enterprise contract — [Cartesia Sonic](https://cartesia.ai/sonic)
- ElevenLabs: Zero Retention Mode is separate from residency and must be enabled. ZRM model availability per region must be confirmed with the account team — [ElevenLabs data residency](https://elevenlabs.io/docs/overview/administration/data-residency); [EU residency blog](https://elevenlabs.io/blog/introducing-european-data-residency)
- Deepgram EU endpoint covers TTS (Aura) — [Deepgram regional endpoints](https://developers.deepgram.com/reference/regional-endpoints)
- AssemblyAI also documents TTS endpoints/data zones — [AssemblyAI TTS data zones](https://www.assemblyai.com/docs/tts/endpoints-and-data-zones)

### Inferences
- Cartesia's UK region is the only explicit UK-in-country TTS option found among the startups.

### Gaps
- TTFB numbers, the count of en-GB voices, pricing, Azure/Google UK TTS, PlayHT: not checked.

## LLM: residency, ZDR, latency

### Takeaway
For Claude, AWS Bedrock eu-west-2 (London) is the strongest UK-residency path. The direct Anthropic API offers only "us" or "global" inference geo. OpenAI has EU residency with ZDR (10% uplift). Azure OpenAI's EU Data Zone excludes the UK.

### Cited Findings
- Anthropic API: `inference_geo` values are `global` (default) and `us` only; no EU option documented. ZDR available by arrangement; data residency is eligible for ZDR/HIPAA readiness — [Claude data residency docs](https://platform.claude.com/docs/en/manage-claude/data-residency)
- Bedrock: an AWS blog (Aug 2026) says eu-west-2 is the only Region with in-Region inference for Claude Opus 4.6 / Sonnet 4.6. Opus 4.7/4.8 are Geo-only (EU cross-region). The Mantle endpoint has no London in-Region option — [AWS blog: single-Region Claude Code on Bedrock](https://aws.amazon.com/blogs/machine-learning/enforcing-data-residency-with-single-region-claude-code-on-amazon-bedrock) (UNVERIFIED against the live model table — [Bedrock region table](https://docs.aws.amazon.com/bedrock/latest/userguide/models-region-compatibility.html))
- Requests from London via EU cross-region inference route only between EU Regions and London — [AWS EU CRIS guide](https://aws.amazon.com/blogs/machine-learning/unlocking-ai-flexibility-in-europe-a-guide-to-cross-region-inference-for-eu-data-processing-and-model-access/)
- Vertex AI: regional endpoints are needed for residency (global gives no location guarantee). London is listed for older Claude models. Newer Claude 4.x tables show only europe-west1/west4. Regional endpoints carry a +10% premium — [Vertex data residency](https://cloud.google.com/vertex-ai/generative-ai/docs/learn/data-residency); [Claude on Vertex](https://docs.claude.com/en/api/claude-on-vertex-ai) (conflicting snapshots; verify)
- OpenAI EU residency: per-project, fixed at creation; Feb 2025 announcement says in-region with zero data retention; +10% uplift for models released on/after 5 Mar 2026 — [OpenAI data residency](https://developers.openai.com/api/docs/guides/data-residency); [announcement](https://openai.com/index/introducing-data-residency-in-europe/)
- Azure OpenAI EU Data Zone spans EU member-state regions only; UK South capacity reported limited (community Q&A, Jan 2026, anecdotal) — [Azure data zones blog](https://azure.microsoft.com/blog/enterprise-trust-in-azure-openai-service-strengthened-with-data-zones); [MS Q&A](https://learn.microsoft.com/en-us/answers/questions/5728239/how-to-deploy-an-openai-model-with-data-zone-stand)

### Inferences
- UK South on Azure means Regional Standard deployments, not Data Zone, because the UK falls outside the EU zone. This is inferred, not stated.

### Gaps
- TTFT numbers (Artificial Analysis), Gemini EU/UK residency, Mistral, gpt-realtime availability in UK South / EU residency: not checked.

## Telephony: UK numbers, regions, Ofcom CLI

### Takeaway
Twilio IE1 supports Voice with EU residency, but routing defaults to US1 unless pinned. Telnyx has London/Frankfurt/Amsterdam PoPs with co-located GPUs. Ofcom revised its CLI guidance on 15 Jul 2026, effective 15 Jul 2027.

### Cited Findings
- Twilio Voice GA in Ireland (IE1) since Dec 2021; Studio/TaskRouter/Functions GA in IE1 on 19 Nov 2026; HIPAA only in US1 — [Twilio changelog 2021](https://www.twilio.com/en-us/changelog/regional-voice-is-now-generally-available-in-ireland0); [changelog Nov 2026](https://www.twilio.com/en-us/changelog/taskrouter-studio-functions-ga-ie1); [Twilio blog](https://www.twilio.com/en-us/blog/products/cx-automation-suite-european-residency)
- Twilio numbers route via US1 by default and IE1 must be set explicitly (third-party ElevenLabs doc) — [ElevenLabs Twilio regional routing](https://elevenlabs.io/docs/eleven-agents/phone-numbers/twilio-integration/regional-routing)
- Telnyx: EU GPUs co-located with PoPs in Frankfurt, Amsterdam, London; data can be stored in London/Amsterdam/Frankfurt. A Telnyx article warns of failover to UK/US unless routing is restricted (vendor marketing) — [Telnyx UK](https://telnyx.com/united-kingdom); [Telnyx sovereignty](https://telnyx.com/resources/voice-ai-europe-data-sovereignty)
- Ofcom: CLI must be a valid, dialable number that uniquely identifies the caller. Revised guidance was published 15 Jul 2026 and applies from 15 Jul 2027. A separate statement covers blocking spoofed and abroad-originated UK CLIs — [Ofcom CLI guidance](https://www.ofcom.org.uk/phones-and-broadband/phone-numbers/calling-line-identification); [guidance PDF](https://www.ofcom.org.uk/siteassets/resources/documents/consultations/category-2-6-weeks/232897-improving-accuracy-of-cli-data/associated-documents/cli-guidance.pdf); [scam calls from abroad](https://www.ofcom.org.uk/phones-and-broadband/scam-calls-and-messages/consultation-tackling-scam-calls-from-abroad)

### Inferences
- Outbound calls from an agent hosted outside the UK that present a UK CLI risk being blocked. Originating via a UK carrier or PoP with a number you own is the safer pattern.

### Gaps
- Twilio UK regulatory bundle requirements, Vonage, LiveKit SIP regions, BT, and per-minute pricing: not checked.

## Which vendors publicly have NHS deployments or DTAC/DSPT evidence?

### Takeaway
The NHS evidence sits with application-layer vendors (DrDoctor, X-on Surgery Intellect, G-Cloud listings), not the infrastructure vendors. Each deploying practice still has to run its own DTAC and clinical safety assurance.

### Cited Findings
- DrDoctor agentic voice lists DSPT and "DTAC-aligned" (self-reported) — [DrDoctor agentic voice](https://www.drdoctor.co.uk/platform/hybridos/agentic-voice)
- NE London ICB virtual receptionist notice: each practice does its own clinical safety assurance against DTAC — [NEL ICB PDF, Feb 2026](https://primarycare.northeastlondon.icb.nhs.uk/wp-content/uploads/2026/02/Virutal-Receptionist-comms-to-practices-FINAL.pdf)
- G-Cloud voice front-door listings exist, e.g. — [G-Cloud service](https://www.applytosupply.digitalmarketplace.service.gov.uk/g-cloud/services/827959415977932)
- NHS deployments/trials: Barts AI nurse — [Barts Health](https://www.bartshealth.nhs.uk/news/barts-health-pioneers-ai-nurse-to-help-more-patients-stay-well-at-home-18799); York phone assistant trial — [Univ. of York 2026](https://www.york.ac.uk/news-and-events/news/2026/research/nhs-trials-ai-phone-assistant-long-term-illness/); NHS England Voice as a Channel prototype — [NHS Transformation](https://transform.england.nhs.uk/innovation-lab/voice-as-a-channel-prototype)

### Gaps
- No DSPT or Cyber Essentials evidence was found for any STT, TTS or LLM infrastructure vendor. The DSPT org search was not run. Which underlying vendors DrDoctor and X-on use: unknown.
