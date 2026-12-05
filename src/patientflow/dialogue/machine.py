"""Explicit conversation state machine. Every transition is logged; illegal ones raise."""

from enum import StrEnum

from patientflow.log import event


class State(StrEnum):
    DIALING = "DIALING"
    IDENTITY_VERIFICATION = "IDENTITY_VERIFICATION"
    CONSENT = "CONSENT"
    PURPOSE_DISCLOSURE = "PURPOSE_DISCLOSURE"
    CHECK_IN = "CHECK_IN"
    SCHEDULING = "SCHEDULING"
    SAFETY_CHECK = "SAFETY_CHECK"
    HANDOVER = "HANDOVER"
    VOICEMAIL = "VOICEMAIL"
    NO_ANSWER = "NO_ANSWER"
    OPTED_OUT = "OPTED_OUT"
    CLOSED = "CLOSED"


S = State
_ESCAPES = {S.SAFETY_CHECK, S.HANDOVER, S.OPTED_OUT}  # reachable from any live conversational state
ALLOWED: dict[State, set[State]] = {
    S.DIALING: {S.IDENTITY_VERIFICATION, S.VOICEMAIL, S.NO_ANSWER},
    S.IDENTITY_VERIFICATION: {S.IDENTITY_VERIFICATION, S.CONSENT, S.CLOSED} | _ESCAPES,
    S.CONSENT: {S.PURPOSE_DISCLOSURE, S.CLOSED} | _ESCAPES,
    S.PURPOSE_DISCLOSURE: {S.CHECK_IN, S.SCHEDULING} | _ESCAPES,
    S.CHECK_IN: {S.CHECK_IN, S.SCHEDULING, S.CLOSED} | _ESCAPES,
    S.SCHEDULING: {S.SCHEDULING, S.CHECK_IN, S.CLOSED} | _ESCAPES,
    S.SAFETY_CHECK: {S.HANDOVER},  # a red flag always ends in a human handover
    S.HANDOVER: {S.CLOSED},
    S.OPTED_OUT: {S.CLOSED, S.SAFETY_CHECK, S.HANDOVER},
    S.VOICEMAIL: {S.CLOSED},
    S.NO_ANSWER: {S.CLOSED},
    S.CLOSED: set(),
}


class IllegalTransition(Exception):
    pass


class StateMachine:
    def __init__(self, call_id: str) -> None:
        self.call_id = call_id
        self.state = State.DIALING
        self.verified = False
        self.red_flag_open = False
        self.history: list[tuple[State, State, str]] = []

    def to(self, new: State, reason: str = "") -> None:
        if new not in ALLOWED[self.state]:
            raise IllegalTransition(f"{self.state} -> {new}")
        if new is State.CLOSED and self.red_flag_open:
            raise IllegalTransition("cannot close call with unresolved red flag")
        if new is State.SAFETY_CHECK:
            self.red_flag_open = True
        event("state_transition", call_id=self.call_id, frm=self.state, to=new, reason=reason)
        self.history.append((self.state, new, reason))
        self.state = new

    def handover_complete(self) -> None:
        if self.state is not State.HANDOVER:
            raise IllegalTransition("handover can only complete in HANDOVER")
        self.red_flag_open = False
