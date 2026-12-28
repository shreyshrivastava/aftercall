# ADR-003: Simulated voice pipeline now, LiveKit Agents in production

Status: Accepted · Date: 2026-12-05

## Decision
The proof of concept simulates streaming STT (word partials, endpointing after 500 ms of silence, or 1000 ms in slow-speech mode), sentence-chunked streaming TTS with barge-in, and a Twilio-shaped telephony adapter on a virtual clock. Vendor latencies are sampled from a configured model, and local compute is measured.

## Production path
LiveKit Agents (self-hostable in UK region) with SIP trunk from a UK carrier; STT/TTS vendors with UK/EEA processing; replace `SimulatedSTT/TTS/Telephony` with plugins that keep the same call shapes. Pipecat is the fallback. Latency must be re-measured on real calls.
