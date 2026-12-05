# ADR-006: Single orchestrator, not multi-agent

Status: Accepted · Date: 2026-12-05

A single deterministic orchestrator with an explicit state machine is easier to put through a clinical safety case (DCB0129), because every transition can be enumerated and tested. Multi-agent designs add non-determinism and hand-offs between models that would each need hazard analysis. Revisit only if one call has to handle several unrelated workflows.
