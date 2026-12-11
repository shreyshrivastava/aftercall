"""Fault-injecting mock FHIR-style healthcare API. Every write honours Idempotency-Key."""

import random
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from patientflow.synthetic import PATIENTS


class Faults(BaseModel):
    error_rate: float = 0.0  # chance of HTTP 500
    timeout_rate: float = 0.0  # chance of a 504 after the write is applied (lost response)
    latency_ms: int = 0
    seed: int | None = None


class BookingIn(BaseModel):
    patient_ref: str
    slot_id: str


class CallbackIn(BaseModel):
    patient_ref: str
    reason_code: str
    priority: str


class EscalationIn(BaseModel):
    patient_ref: str
    priority: str
    summary: str
    sla_minutes: int


def create_app(faults: Faults | None = None, n_slots: int = 20, start: datetime | None = None) -> FastAPI:
    app = FastAPI(title="PatientFlow Mock Healthcare API", version="0.1.0")
    f = faults or Faults()
    rng = random.Random(f.seed)
    base = start or datetime(2026, 12, 7, 9, 0, tzinfo=UTC)  # fixed default keeps tests repeatable
    times = (base + timedelta(days=d, hours=h) for d in range(10_000) for h in range(8)
             if (base + timedelta(days=d)).weekday() < 5)  # weekday clinic hours 09:00-16:00
    slots = {f"SLOT-{i:03d}": t for i, t in zip(range(n_slots), times, strict=False)}
    state: dict[str, Any] = {"bookings": {}, "callbacks": {}, "escalations": {}, "idem": {}}
    app.state.store = state
    app.state.faults = f

    def chaos_before() -> None:
        if f.latency_ms:
            time.sleep(f.latency_ms / 1000)
        if rng.random() < f.error_rate:
            raise HTTPException(500, "injected failure")

    def chaos_after() -> None:
        if rng.random() < f.timeout_rate:
            raise HTTPException(504, "injected timeout after commit")

    def idempotent(key: str | None, kind: str, create: Any) -> Any:
        if not key:
            raise HTTPException(400, "Idempotency-Key header required")
        if key in state["idem"]:
            return state["idem"][key]
        chaos_before()
        result = create()
        state["idem"][key] = result
        chaos_after()
        return result

    @app.exception_handler(HTTPException)
    async def err(_: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse({"error": {"code": exc.status_code, "message": exc.detail}}, exc.status_code)

    @app.get("/Patient/{ref}")
    def patient(ref: str) -> dict[str, str]:
        chaos_before()
        if ref not in PATIENTS:
            raise HTTPException(404, "not found")
        return {"patient_ref": ref, "resourceType": "Patient"}  # minimal: no PHI over the tool boundary

    @app.get("/Slot")
    def free_slots() -> list[dict[str, str]]:
        chaos_before()
        taken = {b["slot_id"] for b in state["bookings"].values() if b["status"] == "booked"}
        return [{"slot_id": s, "start": t.isoformat()} for s, t in slots.items() if s not in taken]

    @app.post("/Appointment", status_code=201)
    def book(body: BookingIn, idempotency_key: str | None = Header(None)) -> dict[str, str]:
        def create() -> dict[str, str]:
            if body.slot_id not in slots:
                raise HTTPException(404, "unknown slot")
            if any(b["slot_id"] == body.slot_id and b["status"] == "booked" for b in state["bookings"].values()):
                raise HTTPException(409, "slot already booked")
            appt = {"appointment_id": f"APT-{uuid.uuid4().hex[:8]}", "status": "booked", **body.model_dump()}
            state["bookings"][appt["appointment_id"]] = appt
            return appt
        return idempotent(idempotency_key, "booking", create)  # type: ignore[no-any-return]

    @app.post("/Appointment/{appt_id}/$cancel")
    def cancel(appt_id: str, idempotency_key: str | None = Header(None)) -> dict[str, str]:
        def create() -> dict[str, str]:
            appt = state["bookings"].get(appt_id)
            if appt is None:
                raise HTTPException(404, "unknown appointment")
            appt["status"] = "cancelled"
            return dict(appt)
        return idempotent(idempotency_key, "cancel", create)  # type: ignore[no-any-return]

    @app.post("/CallbackRequest", status_code=201)
    def callback(body: CallbackIn, idempotency_key: str | None = Header(None)) -> dict[str, str]:
        def create() -> dict[str, str]:
            cb = {"callback_id": f"CB-{uuid.uuid4().hex[:8]}", **body.model_dump()}
            state["callbacks"][cb["callback_id"]] = cb
            return cb
        return idempotent(idempotency_key, "callback", create)  # type: ignore[no-any-return]

    @app.post("/EscalationTicket", status_code=201)
    def escalation(body: EscalationIn, idempotency_key: str | None = Header(None)) -> dict[str, Any]:
        def create() -> dict[str, Any]:
            t = {"ticket_id": f"ESC-{uuid.uuid4().hex[:8]}", **body.model_dump()}
            state["escalations"][t["ticket_id"]] = t
            return t
        return idempotent(idempotency_key, "escalation", create)  # type: ignore[no-any-return]

    return app
