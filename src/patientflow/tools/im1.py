"""Practice-system adapter shaped on the EMMA estate (ADR-007).

Appointments use GP Connect Appointment Management (FHIR STU3) resource shapes, which are public.
IM1 pairing specs are partner-only, so the exact IM1 wire format is REVIEW_NEEDED (R-23).
Inherits timeouts, keyed retries and the circuit breaker from ToolGateway.
"""

from typing import Any

from patientflow.tools.gateway import Slot, ToolGateway

# shortcut: one HTTP client and path prefixes for three systems; give each its own client and auth
# (EMIS/SystmOne via IM1, Accurx, EMMA Hub) once the real integration contracts are agreed.
ACCURX_TASKS = "/accurx/tasks"
EMMA_HUB_TICKETS = "/emma-hub/tickets"


class Im1Adapter(ToolGateway):
    def free_slots(self) -> list[Slot]:
        bundle = self._request("GET", "/Slot?status=free&_include=Slot:schedule")
        return [Slot(slot_id=r["id"], start=r["start"]) for e in bundle.get("entry", [])
                if (r := e["resource"])["resourceType"] == "Slot"]

    def book(self, patient_ref: str, slot_id: str, action_id: str) -> dict[str, str]:
        body = {"resourceType": "Appointment", "status": "booked",
                "slot": [{"reference": f"Slot/{slot_id}"}],
                "participant": [{"actor": {"reference": f"Patient/{patient_ref}"}, "status": "accepted"}],
                "description": "PatientFlow follow-up"}
        appt = self._request("POST", "/Appointment", json=body, key=self.key("book", action_id))
        return {"appointment_id": appt["id"], "status": appt["status"], "patient_ref": patient_ref,
                "slot_id": slot_id}

    def cancel(self, appointment_id: str, action_id: str) -> dict[str, str]:
        body = {"resourceType": "Appointment", "id": appointment_id, "status": "cancelled"}
        appt = self._request("PUT", f"/Appointment/{appointment_id}", json=body,
                             key=self.key("cancel", action_id))
        return {"appointment_id": appt["id"], "status": appt["status"]}

    def request_callback(self, patient_ref: str, reason_code: str, priority: str,
                         action_id: str) -> dict[str, str]:
        body = {"patient_ref": patient_ref, "reason": reason_code, "priority": priority, "source": "patientflow"}
        task = self._request("POST", ACCURX_TASKS, json=body, key=self.key("cb", action_id))
        return {"callback_id": task["id"], **{k: str(v) for k, v in body.items()}}

    def escalate(self, patient_ref: str, priority: str, summary: str, sla_minutes: int,
                 action_id: str) -> dict[str, Any]:
        body = {"patient_ref": patient_ref, "priority": priority, "summary": summary,
                "sla_minutes": sla_minutes, "source": "patientflow"}
        ticket = self._request("POST", EMMA_HUB_TICKETS, json=body, key=self.key("esc", action_id))
        return {"ticket_id": ticket["id"], **body}
