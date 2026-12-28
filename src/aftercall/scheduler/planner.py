"""Decides when to call: UK hours, no bank holidays, limited tries, and never after an opt-out."""

import uuid
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field, model_validator

UK = ZoneInfo("Europe/London")

# shortcut: static England & Wales list; load the gov.uk bank-holidays.json feed in production.
BANK_HOLIDAYS_EW = {date.fromisoformat(d) for d in [
    "2026-01-01", "2026-04-03", "2026-04-06", "2026-05-04", "2026-05-25", "2026-08-31", "2026-12-25",
    "2026-12-28", "2027-01-01", "2027-03-26", "2027-03-29", "2027-05-03", "2027-05-31", "2027-08-30",
    "2027-12-27", "2027-12-28",
]}


class PlanConfig(BaseModel):
    day_offsets: list[int] = [1, 3, 7]
    window_start: time = time(8, 0)
    window_end: time = time(20, 0)
    max_attempts_per_day: int = Field(default=2, ge=1)
    max_attempts_per_plan: int = Field(default=6, ge=1)
    retry_after: timedelta = timedelta(hours=2)

    @model_validator(mode="after")
    def _window(self) -> "PlanConfig":
        if self.window_start >= self.window_end:
            raise ValueError("window_start must be before window_end")
        return self


class Job(BaseModel):
    job_id: str  # idempotency key: same plan/day/attempt always yields the same id
    plan_id: str
    patient_ref: str
    day_offset: int
    attempt: int
    due_at: datetime


def in_window(t: datetime, cfg: PlanConfig) -> bool:
    local = t.astimezone(UK)
    return (local.date() not in BANK_HOLIDAYS_EW
            and cfg.window_start <= local.time() < cfg.window_end)


def next_allowed(t: datetime, cfg: PlanConfig) -> datetime:
    """Earliest time >= t inside the call window (UK local, excluding bank holidays)."""
    local = t.astimezone(UK)
    for _ in range(30):
        if local.date() in BANK_HOLIDAYS_EW or local.time() >= cfg.window_end:
            local = datetime.combine(local.date() + timedelta(days=1), cfg.window_start, UK)
            continue
        if local.time() < cfg.window_start:
            local = datetime.combine(local.date(), cfg.window_start, UK)
        return local
    raise ValueError("no call window found in 30 days")


def job_id(plan_id: str, day_offset: int, attempt: int) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"job/{plan_id}/{day_offset}/{attempt}"))


class Scheduler:
    """In-memory scheduler. shortcut: dict store; production uses Postgres + a durable queue (ADR-005)."""

    def __init__(self) -> None:
        self.jobs: dict[str, Job] = {}
        self.opted_out: set[str] = set()
        self.attempts: dict[str, list[datetime]] = {}  # plan_id -> attempt times
        self.done: set[tuple[str, int]] = set()  # (plan_id, day_offset) reached the patient

    def enqueue(self, job: Job) -> bool:
        """Returns False for a duplicate job id: duplicate jobs never create duplicate calls."""
        if job.job_id in self.jobs:
            return False
        self.jobs[job.job_id] = job
        return True

    # Plan the calls
    def create_plan(self, plan_id: str, patient_ref: str, anchor: datetime, cfg: PlanConfig) -> list[Job]:
        if patient_ref in self.opted_out:
            return []
        jobs = [Job(job_id=job_id(plan_id, d, 1), plan_id=plan_id, patient_ref=patient_ref, day_offset=d,
                    attempt=1, due_at=next_allowed(anchor + timedelta(days=d), cfg)) for d in cfg.day_offsets]
        return [j for j in jobs if self.enqueue(j)]

    # Cancel all calls
    def opt_out(self, patient_ref: str) -> int:
        """Honoured immediately: removes every pending job for the patient."""
        self.opted_out.add(patient_ref)
        pending = [k for k, j in self.jobs.items() if j.patient_ref == patient_ref]
        for k in pending:
            del self.jobs[k]
        return len(pending)

    def due(self, now: datetime, cfg: PlanConfig) -> list[Job]:
        return [j for j in self.jobs.values()
                if j.due_at <= now and in_window(now, cfg) and j.patient_ref not in self.opted_out]

    # Allowed to call?
    def may_call(self, job: Job, now: datetime, cfg: PlanConfig) -> bool:
        if job.patient_ref in self.opted_out or not in_window(now, cfg):
            return False
        times = self.attempts.get(job.plan_id, [])
        today = [t for t in times if t.astimezone(UK).date() == now.astimezone(UK).date()]
        return len(times) < cfg.max_attempts_per_plan and len(today) < cfg.max_attempts_per_day

    # Try again later
    def record_attempt(self, job: Job, now: datetime, answered: bool, cfg: PlanConfig) -> Job | None:
        """Consumes the job. On no answer, returns the follow-up retry job (or None if capped)."""
        self.jobs.pop(job.job_id, None)
        self.attempts.setdefault(job.plan_id, []).append(now)
        if answered:
            self.done.add((job.plan_id, job.day_offset))
            return None
        if len(self.attempts[job.plan_id]) >= cfg.max_attempts_per_plan or job.patient_ref in self.opted_out:
            return None
        retry = Job(job_id=job_id(job.plan_id, job.day_offset, job.attempt + 1), plan_id=job.plan_id,
                    patient_ref=job.patient_ref, day_offset=job.day_offset, attempt=job.attempt + 1,
                    due_at=next_allowed(now + cfg.retry_after * job.attempt, cfg))
        return retry if self.enqueue(retry) else None
