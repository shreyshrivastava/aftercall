"""Single-command demo: Emma handoff -> follow-up with verification + reschedule -> no-answer retry -> emergency.

Run: make demo   (writes docs/demo-transcript.md)
"""

import os
from pathlib import Path

from fastapi.testclient import TestClient

from aftercall.api.app import create_app
from aftercall.dialogue.agent import CallResult
from aftercall.harness import Env
from aftercall.synthetic import PATIENTS
from aftercall.voice.pipeline import CallOutcome

out: list[str] = ["# AfterCall demo transcript\n", "All people, numbers and organisations are synthetic.\n"]


def show(title: str, r: CallResult) -> None:
    out.append(f"\n## {title}\n\nCall `{r.call_id}`, telephony outcome **{r.outcome.value}**\n")
    for t in r.turns:
        who = "**Agent**" if t.speaker == "agent" else "*Caller*"
        lat = f" _(turn latency {t.latency_ms:.0f} ms)_" if t.latency_ms else ""
        out.append(f"- {who} [{t.state.value}]: {t.text}{lat}")
    out.append("\nState path: " + " → ".join([r.transitions[0][0].value] + [b.value for _, b, _ in r.transitions]))
    if r.booking:
        out.append(f"\nBooking: `{r.booking['appointment_id']}` slot `{r.booking['slot_id']}`")
    if r.handover:
        h = r.handover
        out.append(f"\nHandover: **{h.priority.value}** via {h.mode}, SLA due {h.due_by:%H:%M} UTC\n\n> {h.summary}")


os.environ["CONSOLE_TOKEN"] = "demo"
api = TestClient(create_app(), headers={"Authorization": "Bearer demo"})
emma = {"emma_call_id": "EMMA-42", "patient_ref": "PT-0001", "reason": "booking",
        "completed_at": "2026-12-06T10:00:00+00:00"}
plan = api.post("/handoffs", json=emma, headers={"Idempotency-Key": "emma-42"}).json()
dup = api.post("/handoffs", json=emma, headers={"Idempotency-Key": "emma-42"}).json()
out.append("\n## 1. Emma handoff webhook\n")
out.append(f"Plan `{plan['plan_id']}` with jobs on days " + ", ".join(str(j["day_offset"]) for j in plan["jobs"])
           + f". Duplicate webhook returned the same plan: **{dup == plan}**.")

env = Env()
job = plan["jobs"][0]
# 2. First attempt: no answer -> retry scheduled through the public API.
r = env.agent(call_id="CALL-A1", outcomes=[CallOutcome.NO_ANSWER]).run([])
show("2. Day-1 follow-up, attempt 1 (no answer)", r)
retry = api.post("/calls/CALL-A1/outcome", json={"job_id": job["job_id"], "answered": False, "at": job["due_at"]},
                 headers={"Idempotency-Key": "out-A1"}).json()["retry"]
out.append(f"\nRetry scheduled: attempt {retry['attempt']} at {retry['due_at']} (inside the 08:00–20:00 UK window).")

# 3. Retry answered: verification, consent, check-in, reschedule.
r = env.agent(call_id="CALL-A2").run([
    "My name is Testy McTestface, born 1st January 1970",
    "yes",
    "ok",  # a backchannel over the consent question: re-asked, never taken as consent
    "yes, that's fine",
    "I can't make it, could we rearrange for Tuesday morning?",
    "yes",
])
show("3. Day-1 follow-up, attempt 2: identity verification and reschedule", r)

# 4. Emergency: red flag -> 999 script -> warm transfer, call cannot close until handover completes.
r = env.agent(PATIENTS["PT-0002"], call_id="CALL-B1").run([
    "It's Fakey Synthetica, NHS number 999 000 0026",
    "yes",
    "yes",
    "actually I've had a crushing pain in my chest since this morning",
])
show("4. Emergency red flag and handover", r)

# 5. Failed verification: nothing disclosed.
r = env.agent(PATIENTS["PT-0003"], call_id="CALL-C1").run(["I'm Not Them, born 1st May 1999", "I'm Not Them, 1/5/1999"])
show("5. Failed identity verification (no disclosure)", r)

Path("docs/demo-transcript.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
