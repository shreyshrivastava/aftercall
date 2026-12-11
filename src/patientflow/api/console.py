"""Read model for the staff console: handover queue, calls, transcripts, overview. Staff token required."""

import hmac
import os
from collections import Counter
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from patientflow.dialogue.agent import CallResult
from patientflow.handover.service import Priority
from patientflow.log import event
from patientflow.safety.engine import Risk, rule_check
from patientflow.synthetic import PATIENTS
from patientflow.voice.pipeline import CallOutcome

_ORDER = {Priority.P1: 0, Priority.P2: 1, Priority.P3: 2}


def require_staff(authorization: str | None = Header(None)) -> str:
    """shortcut: one shared bearer token, not per-user identity; replace with NHS CIS2 / OIDC + RBAC before pilot."""
    token = os.environ.get("CONSOLE_TOKEN", "")
    given = (authorization or "").removeprefix("Bearer ")
    if not token or not hmac.compare_digest(given.encode(), token.encode()):
        raise HTTPException(401, "staff authentication required")  # unset token = console closed, never open
    return "staff"


class ClaimIn(BaseModel):
    staff_name: str = Field(min_length=1, max_length=80)


def _patient(ref: str) -> dict[str, str]:
    p = PATIENTS[ref]
    return {"patient_ref": ref, "name": p.full_name, "nhs_last3": p.nhs_number[-3:]}


def console_router(calls: list[tuple[str, CallResult]], audit: list[dict[str, Any]]) -> APIRouter:
    r = APIRouter(prefix="/console", dependencies=[Depends(require_staff)])
    def by_id() -> dict[str, tuple[str, CallResult]]:  # calls grows while live calls run
        return {c.call_id: (ref, c) for ref, c in calls}
    claims: dict[str, dict[str, Any]] = {}

    def summary(ref: str, c: CallResult) -> dict[str, Any]:
        return {"call_id": c.call_id, **_patient(ref), "outcome": c.outcome.value, "final_state": c.final_state.value,
                "verified": c.verified, "booked": c.booking is not None, "opted_out": c.opted_out,
                "handover": c.handover.priority.value if c.handover else None, "turns": len(c.turns)}

    def ticket(ref: str, c: CallResult) -> dict[str, Any]:
        assert c.handover
        risk = max((rule_check(t.text) for t in c.turns if t.speaker == "caller"),
                   key=list(Risk).index, default=Risk.NONE)
        return {"call_id": c.call_id, **_patient(ref), "priority": c.handover.priority.value, "risk": risk.value,
                "mode": c.handover.mode, "summary": c.handover.summary, "created_at": c.handover.created_at,
                "due_by": c.handover.due_by, "claimed_by": claims.get(c.call_id)}

    @r.get("/overview")
    def overview() -> dict[str, Any]:
        now = datetime.now(UTC)
        tickets = [c.handover for _, c in calls if c.handover]
        return {"calls": len(calls),
                "answered": sum(c.outcome is CallOutcome.ANSWERED for _, c in calls),
                "verified": sum(c.verified for _, c in calls),
                "booked": sum(c.booking is not None for _, c in calls),
                "opted_out": sum(c.opted_out for _, c in calls),
                "handovers": dict(Counter(t.priority.value for t in tickets)),
                "open_handovers": sum(c.call_id not in claims for _, c in calls if c.handover),
                "overdue": sum(t.breached(now) for _, c in calls if (t := c.handover) and c.call_id not in claims)}

    @r.get("/handovers")
    def handovers() -> list[dict[str, Any]]:
        open_ = [(ref, c) for ref, c in calls if c.handover]
        open_.sort(key=lambda x: (x[1].call_id in claims, _ORDER[x[1].handover.priority],  # type: ignore[union-attr]
                                  x[1].handover.due_by))  # type: ignore[union-attr]
        return [ticket(ref, c) for ref, c in open_]

    @r.post("/handovers/{call_id}/claim")
    def claim(call_id: str, body: ClaimIn) -> dict[str, Any]:
        ref, c = by_id().get(call_id, (None, None))
        if c is None or c.handover is None:
            raise HTTPException(404, "no handover for this call")
        if call_id in claims:
            raise HTTPException(409, f"already claimed by {claims[call_id]['staff_name']}")
        claims[call_id] = {"staff_name": body.staff_name, "at": datetime.now(UTC)}
        audit.append({"action": "handover_claimed", "patient_ref": ref, "call_id": call_id, "at": datetime.now(UTC)})
        event("handover_claimed", call_id=call_id)
        return ticket(ref, c)  # type: ignore[arg-type]

    @r.get("/calls")
    def call_list() -> list[dict[str, Any]]:
        return [summary(ref, c) for ref, c in calls]

    @r.get("/calls/{call_id}")
    def call_detail(call_id: str) -> dict[str, Any]:
        if call_id not in by_id():
            raise HTTPException(404, "unknown call")
        ref, c = by_id()[call_id]
        audit.append({"action": "read_transcript", "patient_ref": ref, "call_id": call_id, "at": datetime.now(UTC)})
        turns = [{"speaker": t.speaker, "text": t.text, "state": t.state.value, "interrupted": t.interrupted,
                  "red_flag": t.speaker == "caller" and rule_check(t.text) is not Risk.NONE} for t in c.turns]
        return {**summary(ref, c), "turns": turns, "ticket": ticket(ref, c) if c.handover else None,
                "booking": c.booking, "rag_answers": c.rag_answers}

    @r.get("/patients")
    def patients() -> list[dict[str, Any]]:
        return [{**_patient(ref), "calls": [summary(ref2, c) for ref2, c in calls if ref2 == ref]}
                for ref in PATIENTS]

    return r
