"""PatientFlow public API: Emma handoffs, follow-up plans, call outcomes, data subject requests."""

import os
from datetime import UTC, datetime
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from patientflow.api.console import console_router
from patientflow.dialogue.agent import CallResult
from patientflow.log import event
from patientflow.scheduler.planner import Job, PlanConfig, Scheduler
from patientflow.synthetic import PATIENTS
from patientflow.voice.twilio import twilio_router
from patientflow.voice.web import web_voice_router


class HandoffIn(BaseModel):
    """Webhook from Emma after the first call."""
    emma_call_id: str
    patient_ref: str
    reason: str = Field(pattern="^(booking|intake|confirmation)$")
    completed_at: datetime
    plan: PlanConfig = PlanConfig()


class OutcomeIn(BaseModel):
    job_id: str
    answered: bool
    at: datetime


def create_app(scheduler: Scheduler | None = None, calls: list[tuple[str, CallResult]] | None = None) -> FastAPI:
    app = FastAPI(title="PatientFlow API", version="0.1.0")
    sched = scheduler or Scheduler()
    idem: dict[str, Any] = {}
    plans: dict[str, PlanConfig] = {}
    audit: list[dict[str, Any]] = []

    def keyed(key: str | None, fn: Any) -> Any:
        if not key:
            raise HTTPException(400, "Idempotency-Key header required")
        if key not in idem:
            idem[key] = fn()
        return idem[key]

    @app.post("/handoffs", status_code=202)
    def handoff(body: HandoffIn, idempotency_key: str | None = Header(None)) -> dict[str, Any]:
        if body.patient_ref not in PATIENTS:
            raise HTTPException(404, "unknown patient_ref")

        def create() -> dict[str, Any]:
            plan_id = f"PLAN-{body.emma_call_id}"
            plans[plan_id] = body.plan
            jobs = sched.create_plan(plan_id, body.patient_ref, body.completed_at, body.plan)
            audit.append({"action": "plan_created", "patient_ref": body.patient_ref, "at": datetime.now(UTC)})
            event("handoff_accepted", plan_id=plan_id, patient_ref=body.patient_ref, jobs=len(jobs))
            return {"plan_id": plan_id, "jobs": [j.model_dump(mode="json") for j in jobs]}
        return keyed(idempotency_key, create)  # type: ignore[no-any-return]

    app.post("/followup-plans", status_code=202)(handoff)  # same contract; direct plan creation by staff

    @app.get("/patients/{patient_ref}/followups")
    def followups(patient_ref: str) -> dict[str, Any]:
        audit.append({"action": "read_followups", "patient_ref": patient_ref, "at": datetime.now(UTC)})
        jobs = [j.model_dump(mode="json") for j in sched.jobs.values() if j.patient_ref == patient_ref]
        return {"patient_ref": patient_ref, "opted_out": patient_ref in sched.opted_out, "jobs": jobs}

    @app.post("/calls/{call_id}/outcome")
    def outcome(call_id: str, body: OutcomeIn, idempotency_key: str | None = Header(None)) -> dict[str, Any]:
        def create() -> dict[str, Any]:
            job: Job | None = sched.jobs.get(body.job_id)
            if job is None:
                raise HTTPException(404, "unknown or already-consumed job")
            retry = sched.record_attempt(job, body.at, body.answered, plans.get(job.plan_id, PlanConfig()))
            return {"call_id": call_id, "retry": retry.model_dump(mode="json") if retry else None}
        return keyed(idempotency_key, create)  # type: ignore[no-any-return]

    @app.post("/patients/{patient_ref}/opt-out")
    def opt_out(patient_ref: str) -> dict[str, Any]:
        removed = sched.opt_out(patient_ref)
        audit.append({"action": "opt_out", "patient_ref": patient_ref, "at": datetime.now(UTC)})
        return {"patient_ref": patient_ref, "cancelled_jobs": removed}

    @app.get("/patients/{patient_ref}/export")
    def export(patient_ref: str) -> dict[str, Any]:
        """Subject access request path (UK GDPR Art. 15). Staff-only behind RBAC in production."""
        audit.append({"action": "sar_export", "patient_ref": patient_ref, "at": datetime.now(UTC)})
        return {"patient_ref": patient_ref, "followups": followups(patient_ref),
                "audit": [a for a in audit if a["patient_ref"] == patient_ref]}

    @app.delete("/patients/{patient_ref}/followups")
    def erase(patient_ref: str) -> dict[str, Any]:
        """Erasure/objection path: stops processing. Clinical record retention still applies (REVIEW_NEEDED)."""
        return opt_out(patient_ref)

    if calls is None and os.environ.get("CONSOLE_DEMO") == "1":
        from patientflow.harness import demo_calls  # demo only: replays synthetic scenarios
        calls = demo_calls(datetime.now(UTC))
    calls = [] if calls is None else calls  # one list: live calls show up in the staff console as they happen
    app.include_router(twilio_router(calls))
    app.include_router(web_voice_router(calls))
    app.include_router(console_router(calls, audit))
    app.state.audit = audit
    return app
