# Contributing

Run `make check` before you commit. If you change the staff website, run `make console-check` too.

## Code

- Use Python 3.12 with full type hints. `make check` runs mypy and ruff for you.
- Give every outside call a time limit. Give every booking or handover an idempotency key, so a repeat never books twice.
- If you take a shortcut, leave a comment saying where it stops working: `shortcut: <the limit>, <when to upgrade>`.

## Patient safety and privacy

- Use made-up patients only, with obviously fake names, NHS numbers starting 999 and Ofcom's drama phone numbers.
- Never put a patient's details in the logs. `aftercall.log.event` removes them for you.
- Write what patients hear in plain UK English. Mark clinical wording `CLINICAL_APPROVAL_PENDING` until a clinician signs it off.

## Commits

Write the message as one plain sentence. If you change the design, explain why in a short note in `docs/adr/`.
