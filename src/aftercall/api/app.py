"""AfterCall public API: Emma handoffs, follow-up plans, call outcomes, data subject requests."""

import os
from datetime import UTC, datetime
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from aftercall.api.console import console_router, require_staff
from aftercall.dialogue.agent import CallResult
from aftercall.log import event
from aftercall.scheduler.planner import Job, PlanConfig, Scheduler
from aftercall.store import Store
from aftercall.synthetic import PATIENTS
from aftercall.voice.twilio import twilio_router
from aftercall.voice.web import web_voice_router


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
    app = FastAPI(title="AfterCall API", version="0.1.0")
    sched = scheduler or Scheduler()
    idem: dict[str, Any] = {}
    plans: dict[str, PlanConfig] = {}
    store = Store()
    staff = [Depends(require_staff)]  # patient data: same token as the console, closed when unset

    def keyed(key: str | None, fn: Any) -> Any:
        if not key:
            raise HTTPException(400, "Idempotency-Key header required")
        if key not in idem:
            idem[key] = fn()
        return idem[key]

    @app.post("/handoffs", status_code=202, dependencies=staff)
    def handoff(body: HandoffIn, idempotency_key: str | None = Header(None)) -> dict[str, Any]:
        if body.patient_ref not in PATIENTS:
            raise HTTPException(404, "unknown patient_ref")

        def create() -> dict[str, Any]:
            plan_id = f"PLAN-{body.emma_call_id}"
            plans[plan_id] = body.plan
            jobs = sched.create_plan(plan_id, body.patient_ref, body.completed_at, body.plan)
            store.audit("plan_created", body.patient_ref)
            event("handoff_accepted", plan_id=plan_id, patient_ref=body.patient_ref, jobs=len(jobs))
            return {"plan_id": plan_id, "jobs": [j.model_dump(mode="json") for j in jobs]}
        return keyed(idempotency_key, create)  # type: ignore[no-any-return]

    app.post("/followup-plans", status_code=202, dependencies=staff)(handoff)  # staff can too

    @app.get("/patients/{patient_ref}/followups", dependencies=staff)
    def followups(patient_ref: str) -> dict[str, Any]:
        store.audit("read_followups", patient_ref)
        jobs = [j.model_dump(mode="json") for j in sched.jobs.values() if j.patient_ref == patient_ref]
        return {"patient_ref": patient_ref, "opted_out": patient_ref in sched.opted_out, "jobs": jobs}

    @app.post("/calls/{call_id}/outcome", dependencies=staff)
    def outcome(call_id: str, body: OutcomeIn, idempotency_key: str | None = Header(None)) -> dict[str, Any]:
        def create() -> dict[str, Any]:
            job: Job | None = sched.jobs.get(body.job_id)
            if job is None:
                raise HTTPException(404, "unknown or already-consumed job")
            retry = sched.record_attempt(job, body.at, body.answered, plans.get(job.plan_id, PlanConfig()))
            return {"call_id": call_id, "retry": retry.model_dump(mode="json") if retry else None}
        return keyed(idempotency_key, create)  # type: ignore[no-any-return]

    @app.post("/patients/{patient_ref}/opt-out", dependencies=staff)
    def opt_out(patient_ref: str) -> dict[str, Any]:
        removed = sched.opt_out(patient_ref)
        store.audit("opt_out", patient_ref)
        return {"patient_ref": patient_ref, "cancelled_jobs": removed}

    @app.get("/patients/{patient_ref}/export", dependencies=staff)
    def export(patient_ref: str) -> dict[str, Any]:
        """Subject access request path (UK GDPR Art. 15). Per-user RBAC still to do."""
        store.audit("sar_export", patient_ref)
        return {"patient_ref": patient_ref, "followups": followups(patient_ref),
                "audit": store.audit_for(patient_ref)}

    @app.delete("/patients/{patient_ref}/followups", dependencies=staff)
    def erase(patient_ref: str) -> dict[str, Any]:
        """Erasure/objection path: stops processing. Clinical record retention still applies (REVIEW_NEEDED)."""
        return opt_out(patient_ref)

    if calls is None and os.environ.get("CONSOLE_DEMO") == "1":
        from aftercall.harness import demo_calls  # demo only: replays synthetic scenarios
        calls = demo_calls(datetime.now(UTC))
    for ref, c in calls or []:  # save_call upserts, so restarting with a shared database adds no duplicates
        store.save_call(ref, c)
    for ref, c in store.calls():  # opt-outs from earlier runs still count
        if c.opted_out:
            sched.opt_out(ref)
    app.include_router(twilio_router(store, sched.opt_out))
    app.include_router(web_voice_router(store, sched.opt_out))
    app.include_router(console_router(store))
    app.state.store = store
    return app
