# Real-time Voice AI Agent Pipeline Architecture, Frameworks and Latency (as of Dec 2026)

Note: Most numbers below are vendor-reported. The one independent head-to-head measurement found is arXiv 2611.19118 (Nov 2026). A search engine summarized several sources; where only the summary was seen, this is flagged.

## Cascaded (STT→LLM→TTS) vs speech-to-speech (OpenAI Realtime/GPT-Live, Gemini Live)

### Takeaway
Speech-to-speech (S2S) trims pipeline hops and handles barge-in on the server. An independent Nov 2026 study found it no faster than a well-tuned Pipecat cascade, but more accurate on spoken numbers. Cascades keep the advantage in control, auditability (text at every stage), model choice and guardrail insertion points. Tool calls cost about 1 s in both architectures.

### Cited Findings
- OpenAI says the Realtime API processes and generates audio directly through a single model and API, unlike pipelines that chain STT and TTS models. The gpt-realtime launch (Aug 2025) also added SIP phone calling. — [OpenAI: Introducing gpt-realtime](https://openai.com/index/introducing-gpt-realtime); [OpenAI dev notes on Realtime API](https://developers.openai.com/blog/realtime-api)
- On ComplexFuncBench audio (function calling), gpt-realtime scores 66.5%, against 49.7% for the Dec 2024 model (vendor-reported). — [OpenAI](https://openai.com/index/introducing-gpt-realtime)
- The current OpenAI telephony guide names the model "GPT-Live". It describes a direct SIP path in which call audio stays on the provider-to-OpenAI media path and the backend still owns call acceptance, session config, authorization and business logic. GPT-Live requires SRTP. On SIP calls, barge-in is handled on OpenAI's servers, while WebSocket bridges must handle it in their own code. Higher reasoning effort increases latency. — [OpenAI Telephony and SIP guide](https://developers.openai.com/api/docs/guides/voice-sip.md)
- Independent study (arXiv 2611.19118, Nov 2026). It ran Spanish freight-rate negotiation by phone, 77 calls per architecture, with a scripted caller replaying 47 recordings. The telephone network was bypassed, and latency was measured on the listener side.
  - Median time to content response: Pipecat cascade 2,616 ms, LiveKit cascade 3,090 ms, GPT-Live 2,444.8 ms. GPT-Live's 171 ms edge over Pipecat has a CI that includes zero.
  - GPT-Live began responding about 800 ms after the caller stopped. About 1,367 ms of the wait was a near-constant audio round trip through OpenAI's service.
  - A tool call added 0.9–1.1 s in every architecture.
  - The frameworks' self-reported latency understated the listener's wait by 9% (Pipecat) and 22% (LiveKit).
  - WER: 6.03% (Pipecat), 4.93% (LiveKit), 1.47% (GPT-Live). On spoken amounts: 13.01% and 12.61% for the cascades vs 2.86% for GPT-Live.
  — [arXiv 2611.19118](https://arxiv.org/abs/2611.19118v1)
- A third-party framing: choose S2S when natural, fast conversation matters most. Choose a cascade for accuracy, control and a reliable record of the call, because you can use the strongest text LLM, read every word the agent heard, and control what it says. — [JustCall: S2S vs cascaded](https://justcall.io/blog/speech-to-speech-vs-cascaded-voice-agents.html) (vendor blog)
- Gemini Live API: the native-audio model is GA and recommended for low-latency voice agents. Vertex lists improved barge-in "even in loud and noisy environments" and an improved function-calling trigger rate. Function calling is sequential by default, with async calling available. No ms figures are published. — [Vertex AI Gemini 2.5 Flash Live API](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/gemini/2-5-flash-live-api); [Gemini API Live tools](https://ai.google.dev/gemini-api/docs/live-tools)

### Inferences
- Guardrail and audit insertion points: a cascade exposes STT text (input filtering, PII redaction) and LLM text before TTS (output moderation, deterministic phrasing of amounts and legal disclosures). S2S exposes only the event stream, tool calls and post-hoc transcripts. This is inferred from the architectures. No source above benchmarks guardrail efficacy.
- Network round trip to the hosted S2S service (~1.4 s in the study) can wipe out the theoretical latency gain of a single model, so region and colocation matter more than architecture.

### Gaps
- No independent cost-per-minute comparison of S2S vs cascade was found.
- No measured Gemini Live latency figures were found.

## Frameworks and platforms

### Takeaway
LiveKit Agents (Apache-2.0) and Pipecat (BSD-2-Clause) are the open-source, self-hostable orchestration frameworks, and both have managed clouds. Vapi, Retell, Bland and Synthflow are managed platforms with per-minute pricing and vendor-advertised (unaudited) latency. Deepgram Voice Agent API is a single managed STT+LLM+TTS WebSocket priced per minute.

### Cited Findings
- Licenses: Pipecat is BSD-2-Clause and LiveKit Agents is Apache-2.0 (secondhand; the repo license files were not checked). GitHub stars as of Nov 2026: about 17.2k (Pipecat) and 15.2k (LiveKit Agents). — [agentpedia: LiveKit Agents vs Pipecat](https://agentpedia.codes/blog/livekit-agents-vs-pipecat); [FutureAGI: Pipecat alternatives 2026](https://futureagi.com/blog/pipecat-alternatives-2026/); [LiveKit Agents repo](https://github.com/livekit/agents)
- LiveKit's turn-detector models are distributed under the "LiveKit Model License", not Apache. — [PyPI livekit-plugins-turn-detector](https://pypi.org/project/livekit-plugins-turn-detector)
- Vapi charges $0.05/min hosting only. STT, LLM, TTS and telephony are billed on top at provider rates. — [Morph: Vapi vs Retell vs Bland vs Synthflow 2026](https://www.morphllm.com/comparisons/vapi-vs-retell-vs-bland-vs-synthflow)
- Retell costs $0.07–$0.31/min depending on voice, LLM and add-ons, with voice infrastructure included. — [Morph](https://www.morphllm.com/comparisons/vapi-vs-retell-vs-bland-vs-synthflow)
- Bland costs $0.14/min (Start, no platform fee) or $0.12/min plus $299/mo (Build), with telephony billed at carrier cost. Bland is described as a closed in-house stack. — [Morph best platforms 2026](https://www.morphllm.com/best-ai-voice-agent-platforms)
- Synthflow is listed "from $0.09/min" by one source, but another says it is sold as an annual enterprise agreement with no public price. The sources conflict. — [Morph](https://www.morphllm.com/comparisons/vapi-vs-retell-vs-bland-vs-synthflow); [Rework](https://resources.rework.com/tools/ai-agents/vapi-vs-retell-vs-bland)
- Advertised latency, which is inconsistent across sources:
  - Bland ~400 ms, Retell ~600 ms, Vapi ~500–800 ms per one comparison.
  - Another source gives Bland ~700, Vapi ~800 and Retell ~900 ms.
  - Retell is cited at ~620 ms out of the box.
  - All are vendor or blog figures, not audits. — [Morph](https://www.morphllm.com/comparisons/vapi-vs-retell-vs-bland-vs-synthflow); [Retell: Vapi vs Bland](https://www.retellai.com/blog/vapi-vs-bland) (competitor-authored)
- Deepgram Voice Agent API costs about $0.075/min PAYG (Standard) and $0.068/min on the Growth plan, billed per minute of WebSocket connection. BYO-TTS pricing is lower. Pricing changed in Q3 2025 (earlier $0.08/min PAYG) and was cut again around Mar 2026. — [Deepgram pricing](https://deepgram.com/pricing); [PricingSaaS 2025Q3](https://pricingsaas.com/companies/deepgram/diffs/2025Q3); [PricingSaaS 2026W14](https://pricingsaas.com/companies/deepgram/diffs/2026W14)

### Inferences
- The managed platforms' headline per-minute prices are not comparable. Vapi's excludes components and Retell's includes them, so compare full-stack cost.

### Gaps
- No reliable information on self-hosting Vapi, Retell, Bland or Synthflow was found. They appear to be SaaS only.
- No independent latency audit of the managed platforms was found. A Cekura "orchestration benchmarks" page surfaced but was not read. — [Cekura](https://www.cekura.ai/blogs/deepgram-pricing)

## Latency budgets

### Takeaway
The common target is roughly 500–800 ms voice-to-voice, and experience is said to degrade above about 800 ms. Real listener-side medians in an independent 2026 test were 2.4–3.1 s once tool calls and network are counted. Endpointing and LLM TTFT dominate the budget. Streaming LLM tokens into TTS is the main fix.

### Cited Findings
- Twilio's cascaded worked example totals about 1.1 s: STT ~350 ms, LLM ~375 ms, TTS ~100 ms, plus network and buffering. — [Twilio: Core latency in AI voice agents](https://www.twilio.com/en-us/blog/developers/best-practices/guide-core-latency-ai-voice-agents)
- ElevenLabs' P50 example totals about 680 ms, including LLM TTFT ~250 ms and TTS time-to-first-audio ~110 ms. It recommends streaming LLM tokens to TTS in sentence or clause chunks. — [ElevenLabs latency optimization](https://elevenlabs.io/blog/voice-agent-latency-optimization)
- VAD and endpointing take 150–400+ ms. STT's main cost is effectively the end-of-utterance delay. — [Soniox latency budget wiki](https://soniox.com/wiki/voice-agent-latency-budget) (labelled illustrative)
- LLM TTFT is the biggest variable, with the widest range and highest P95. — [HF: Voice Agent Latency Playbook](https://huggingface.co/blog/dvalle08/voice-agent-latency-playbook)
- Deepgram Flux detects end of turn at about 260 ms p50 by default (vendor). — [Deepgram: STT-LLM-TTS pipeline design](https://deepgram.com/learn/voice-agent-architecture-stt-llm-tts-pipeline-design)
- Independent figures: medians of 2.4–3.1 s, tool calls adding 0.9–1.1 s, and framework self-reported metrics understating listener latency by 9–22%. — [arXiv 2611.19118](https://arxiv.org/abs/2611.19118v1)
- The per-component figures above were gathered through a search summary. The Twilio, ElevenLabs, Soniox and HF pages themselves were not opened, so verify them before quoting.

### Inferences
- Sub-800 ms is achievable for simple turns without tool calls when the stack is colocated. Budget a filler or "one moment" utterance for tool turns.
- Instrument at the listener side (telephony leg), not via framework metrics.

### Gaps
- No independent measurement of telephony (PSTN) leg latency was found. The arXiv study bypassed the PSTN.

## Turn-taking

### Takeaway
VAD alone (Silero) is being replaced or augmented by model-based end-of-turn detectors: LiveKit's audio and text turn detectors and Pipecat Smart Turn v3.x. Barge-in classifiers that separate backchannels from real interruptions (LiveKit adaptive interruption) are new. Independent testing found default cascades still stop on almost every backchannel.

### Cited Findings
- LiveKit turn detector: the newer audio-based detector encodes what is said and how it is said. "v1" is served on LiveKit Inference and "v1-mini" runs locally on CPU. The older text-based plugin needs ~400 MB RAM and ~25 ms inference (multilingual) and requires STT. — [LiveKit turn detector docs](https://docs.livekit.io/agents/logic/turns/turn-detector); [PyPI](https://pypi.org/project/livekit-plugins-turn-detector)
- Pipecat Smart Turn:
  - v3 announcement: ~12 ms CPU inference, 3.3–6.6 ms on GPU, built on Whisper Tiny.
  - v3.1: 9 ms on AWS c7a.2xlarge, 57 ms (8 MB variant) and 159 ms (32 MB variant) on c8g.medium.
  - Repo, v3.2: ~8M params, ~65 ms on a standard Pipecat Cloud instance. Audio-native, 16 kHz input.
  — [Daily: Smart Turn v3](https://www.daily.co/blog/announcing-smart-turn-v3-with-cpu-inference-in-just-12ms/); [Daily: v3.1](https://www.daily.co/blog/improved-accuracy-in-smart-turn-v3-1/); [GitHub smart-turn](https://github.com/pipecat-ai/smart-turn)
- One evaluation (357 samples) cited 58.9% recall and 68.4% precision for Smart Turn v3. — [AI Engineer World's Fair 2026 talk](https://www.ai.engineer/talks/hMlLw1LeIK8-designing-voice-agents-real-conversations)
- LiveKit adaptive interruption handling distinguishes true barge-ins from backchannels. LiveKit claims ≤30 ms inference, a median of 216 ms of audio to trigger, and faster detection than VAD in 64% of cases. It is on by default in LiveKit Cloud and falls back to VAD when unavailable. — [LiveKit blog](https://livekit.com/blog/adaptive-interruption-handling); [docs](https://docs.livekit.io/agents/logic/turns/adaptive-interruption-handling/)
- Independent results:
  - With defaults, LiveKit stopped on 21 of 22 backchannels.
  - An "ok" spoken over the agent registered as agreement in 3/15 Pipecat calls and 2/15 LiveKit calls, and 0 for GPT-Live.
  - The study does not state whether adaptive interruption was enabled.
  — [arXiv 2611.19118](https://arxiv.org/abs/2611.19118v1)
- Gemini Live returns an "interrupted" flag signalling the client to stop playback. — [Gemini Live API docs](https://ai.google.dev/gemini-api/docs/live-guide)

### Inferences
- Treat backchannel handling as a correctness and safety issue (false agreements), not just a UX one. Confirm critical commitments explicitly.

### Gaps
- No head-to-head accuracy benchmark of the LiveKit turn detector vs Smart Turn was found.
- No Silero VAD-specific parameter benchmarks were collected.

## Telephony and SIP integration

### Takeaway
All major stacks support SIP: OpenAI direct SIP, LiveKit SIP, and Twilio Media Streams via WebSocket. Twilio streams 8 kHz mu-law, which must be declared or transcoded. LiveKit ships built-in LLM-based answering machine detection.

### Cited Findings
- Twilio Media Streams deliver mu-law 8 kHz. Deepgram defaults to linear16, so set encoding=mulaw and sample_rate=8000, or transcode. — [DEV: Deepgram in voice agent pipelines](https://dev.to/callstacktech/integrating-deepgram-for-real-time-asr-in-voice-agent-pipelines-a-developers-journey-1b43)
- OpenAI direct SIP requires SRTP. Barge-in is server-side on SIP but client-side on WebSocket bridges. — [OpenAI SIP guide](https://developers.openai.com/api/docs/guides/voice-sip.md)
- LiveKit AMD is built into core (livekit-agents 1.5.9 Python, 1.4.2 Node). It classifies the call opening with an LLM into human, voicemail or IVR categories and auto-starts IVR navigation by default. Start AMD before creating the SIP participant. — [LiveKit AMD docs](https://docs.livekit.io/telephony/features/answering-machine-detection/); [LiveKit AMD blog](https://livekit.com/blog/answering-machine-detection)

### Inferences
- Smart Turn expects 16 kHz input, so 8 kHz telephony audio is upsampled. The effect on accuracy was not measured in the sources.

### Gaps
- No published WER figures for 8 kHz mu-law vs wideband audio were found for any vendor.
- No Pipecat-native AMD documentation was found.
