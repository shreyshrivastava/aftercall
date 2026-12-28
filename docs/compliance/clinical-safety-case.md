# Clinical safety case report (DCB0129): draft outline

1. **Scope:** an administrative follow-up voice agent. It does not diagnose, advise on treatment or medication, or triage.
2. **Clinical risk management system:** tests and safety checks on every change, plus this hazard log, reviewed at every release that changes `safety/`, `dialogue/`, scripts or `knowledge/`.
3. **Claim:** the system is acceptably safe for a *supervised pilot* **only after** H-01 is reduced to an acceptable level (proposed: at least 99% recall on a clinician-authored, held-out corpus with a real classifier).
4. **Arguments and evidence:** eval report (`reports/eval/2026-12-28-qwen3-8b.md`), state machine tests, 27 test calls, and a booking test with faults added on purpose.
5. **Current verdict: NOT SAFE FOR LIVE USE.** H-01 is open with residual risk 20.
6. **Deployment (DCB0160):** the deploying organisation needs its own CSO, hazard log and staffed handover rota (R-11, R-14).

Sign-off: Manufacturer CSO ________ · Deployer CSO ________
