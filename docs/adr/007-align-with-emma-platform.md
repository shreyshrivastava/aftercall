# ADR-007: Align with EMMA's platform and keep a cascaded pipeline

Status: Proposed, pending confirmation with QuantumLoopAI · Date: 2026-12-05

## Context
Research (`reports/Voice AI agent design system.md`) shows:
- EMMA is an inbound GP receptionist on Azure UK, with data kept in England. It integrates through IM1, GP Connect and FHIR with EMIS Web, SystmOne and Accurx, and staff use EMMA Hub. It is registered with the MHRA as a Class I medical device.
- QuantumLoopAI already sells outbound reminder and recall calls and SOPHIA SMS follow-up.
- Independent testing found no reliable latency gain from speech-to-speech models over a tuned cascade.

## Decision
1. Scope AfterCall to clinical-pathway follow-up, not generic reminders.
2. Target Azure UK South (UK West paired), EMMA Hub as the staff console, and IM1/GP Connect/Accurx as the tool surface.
3. Keep the cascaded STT→LLM→TTS pipeline on Pipecat or LiveKit Agents, with a model-based turn detector and read-back confirmations. Evaluate speech-to-speech in shadow only.
4. Plan for registration as an MHRA Class I medical device.

## Consequences
- The mock FHIR API stays for tests, but the production tool adapters target IM1.
- The proof of concept's own admin console (B-18) is dropped in favour of EMMA Hub.
- To verify: LLM model availability in Azure UK South, Azure Speech UK region coverage, IM1 pairing for write access, and EMMA Hub's API for tickets.
