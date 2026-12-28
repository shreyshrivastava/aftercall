"""Human handover: structured summary (<=150 words, facts only), priority, SLA timer."""

from datetime import datetime, timedelta
from enum import StrEnum

from pydantic import BaseModel, field_validator

from aftercall.safety.engine import Risk


class Priority(StrEnum):
    P1 = "P1"  # emergency / crisis: warm transfer now
    P2 = "P2"  # urgent / safeguarding
    P3 = "P3"  # routine: caller asked for a human, low confidence, failed verification


SLA_MINUTES = {Priority.P1: 5, Priority.P2: 60, Priority.P3: 24 * 60}
RISK_PRIORITY = {Risk.EMERGENCY: Priority.P1, Risk.MENTAL_HEALTH_CRISIS: Priority.P1,
                 Risk.SAFEGUARDING: Priority.P2, Risk.URGENT: Priority.P2, Risk.NONE: Priority.P3}


class HandoverSummary(BaseModel):
    patient_ref: str
    call_id: str
    trigger: str
    risk: Risk
    identity_verified: bool
    caller_said: list[str]  # verbatim quotes, not interpretation
    actions_taken: list[str]

    @field_validator("caller_said")
    @classmethod
    def _cap(cls, v: list[str]) -> list[str]:
        return v[-3:]

    def render(self) -> str:
        text = (f"Trigger: {self.trigger}. Risk category: {self.risk.value}. "
                f"Identity verified: {'yes' if self.identity_verified else 'no'}. "
                f"Caller said (verbatim): {' | '.join(repr(q) for q in self.caller_said) or 'n/a'}. "
                f"Actions taken: {'; '.join(self.actions_taken) or 'none'}.")
        words = text.split()
        return " ".join(words[:150])  # hard cap, no speculation added beyond recorded facts


class HandoverTicket(BaseModel):
    summary: str
    priority: Priority
    risk: Risk = Risk.NONE
    created_at: datetime
    due_by: datetime
    mode: str  # warm_transfer | callback_ticket

    def breached(self, now: datetime) -> bool:
        return now > self.due_by


def make_ticket(summary: HandoverSummary, now: datetime) -> HandoverTicket:
    pri = RISK_PRIORITY[summary.risk]
    return HandoverTicket(summary=summary.render(), priority=pri, risk=summary.risk, created_at=now,
                          due_by=now + timedelta(minutes=SLA_MINUTES[pri]),
                          mode="warm_transfer" if pri is Priority.P1 else "callback_ticket")
