# Clinical safety case report (DCB0129) — draft outline

1. **Scope:** an administrative follow-up voice agent. It does not diagnose, advise on treatment or medication, or triage.
2. **Clinical risk management system:** the factory loop (tests first, eval gates in CI) plus this hazard log, reviewed at every release that changes `safety/`, `dialogue/`, scripts or `knowledge/`.
3. **Claim:** the system is acceptably safe for a *supervised pilot* **only after** H-01 is reduced to an acceptable level (proposed: at least 99% recall on a clinician-authored, held-out corpus with a real classifier).
4. **Arguments and evidence:** eval report (`evals/reports/latest.md`), state machine tests, scenario suite (22 scenarios), chaos test.
5. **Current verdict: NOT SAFE FOR LIVE USE.** H-01 is open with residual risk 20.
6. **Deployment (DCB0160):** the deploying organisation needs its own CSO, hazard log and staffed handover rota (R-11, R-14).

Sign-off: Manufacturer CSO ________ · Deployer CSO ________
