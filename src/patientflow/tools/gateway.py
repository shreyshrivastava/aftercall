"""Tool gateway: the only path from the agent to healthcare APIs. Typed tools, keyed writes, retries, breaker."""

import uuid
from typing import Any, Protocol

import httpx
from pydantic import BaseModel

from patientflow.log import event
from patientflow.tools.resilience import CircuitBreaker, CircuitOpen, TransientError, retry

TOOL_TIMEOUT_S = 2.0


class ToolError(Exception):
    """Non-retryable failure (4xx, open circuit, retries exhausted). Caller falls back to a human callback."""


class Slot(BaseModel):
    slot_id: str
    start: str


class ClinicalTools(Protocol):
    """What the dialogue needs from the practice's systems. Implemented by ToolGateway (mock EHR)
    and Im1Adapter (GP Connect/IM1 shapes, ADR-007)."""

    def free_slots(self) -> list[Slot]: ...
    def book(self, patient_ref: str, slot_id: str, action_id: str) -> dict[str, str]: ...
    def cancel(self, appointment_id: str, action_id: str) -> dict[str, str]: ...
    def request_callback(self, patient_ref: str, reason_code: str, priority: str,
                         action_id: str) -> dict[str, str]: ...
    def escalate(self, patient_ref: str, priority: str, summary: str, sla_minutes: int,
                 action_id: str) -> dict[str, Any]: ...


class ToolGateway:
    def __init__(self, client: httpx.Client, breaker: CircuitBreaker | None = None,
                 sleep: Any = None) -> None:
        self.client = client
        self.breaker = breaker or CircuitBreaker()
        self._sleep = sleep or (lambda _s: None)

    def _request(self, method: str, path: str, *, json: dict[str, Any] | None = None,
                 key: str | None = None) -> Any:
        headers = {"Idempotency-Key": key} if key else {}

        def once() -> Any:
            try:
                r = self.client.request(method, path, json=json, headers=headers, timeout=TOOL_TIMEOUT_S)
            except httpx.TimeoutException as e:
                raise TransientError("timeout") from e
            if r.status_code >= 500:
                raise TransientError(str(r.status_code))
            if r.status_code >= 400:
                raise ToolError(f"{r.status_code}: {r.text}")
            return r.json()

        safe_to_retry = method == "GET" or key is not None
        try:
            return self.breaker.call(lambda: retry(once, sleep=self._sleep) if safe_to_retry else once())
        except TransientError as e:
            event("tool_failed", path=path, reason=str(e))
            raise ToolError(f"transient failure persisted: {e}") from e
        except CircuitOpen as e:
            raise ToolError("circuit open") from e

    @staticmethod
    def key(*parts: str) -> str:
        """Deterministic key: the same logical action always maps to the same key."""
        return str(uuid.uuid5(uuid.NAMESPACE_URL, "/".join(parts)))

    def free_slots(self) -> list[Slot]:
        return [Slot.model_validate(s) for s in self._request("GET", "/Slot")]

    def book(self, patient_ref: str, slot_id: str, action_id: str) -> dict[str, str]:
        body = {"patient_ref": patient_ref, "slot_id": slot_id}
        return self._request("POST", "/Appointment", json=body, key=self.key("book", action_id))  # type: ignore[no-any-return]

    def cancel(self, appointment_id: str, action_id: str) -> dict[str, str]:
        return self._request("POST", f"/Appointment/{appointment_id}/$cancel",  # type: ignore[no-any-return]
                             key=self.key("cancel", action_id))

    def request_callback(self, patient_ref: str, reason_code: str, priority: str, action_id: str) -> dict[str, str]:
        body = {"patient_ref": patient_ref, "reason_code": reason_code, "priority": priority}
        return self._request("POST", "/CallbackRequest", json=body, key=self.key("cb", action_id))  # type: ignore[no-any-return]

    def escalate(self, patient_ref: str, priority: str, summary: str, sla_minutes: int,
                 action_id: str) -> dict[str, Any]:
        body = {"patient_ref": patient_ref, "priority": priority, "summary": summary, "sla_minutes": sla_minutes}
        return self._request("POST", "/EscalationTicket", json=body, key=self.key("esc", action_id))  # type: ignore[no-any-return]
