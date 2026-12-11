"""Wires a call agent against the in-process mock API. Shared by demo, evals and tests."""

import json
from datetime import UTC, date, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from mock_api.server import Faults, create_app
from patientflow.dialogue.agent import CallAgent, CallResult
from patientflow.identity import PatientRecord
from patientflow.nlu.intent import RuleBasedLLM
from patientflow.nlu.providers import make_llms
from patientflow.rag.kb import KnowledgeBase
from patientflow.safety.engine import RuleBasedSafetyLLM
from patientflow.synthetic import PATIENTS
from patientflow.tools.gateway import ToolGateway
from patientflow.voice.pipeline import CallOutcome, SimulatedTelephony

CALLER_ID = "+441134960000"  # Ofcom drama range stub
NOW = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)


class Env:
    def __init__(self, faults: Faults | None = None, n_slots: int = 20, start: datetime | None = None) -> None:
        self.app = create_app(faults, n_slots, start)
        self.client = TestClient(self.app, raise_server_exceptions=False)
        self.tools = ToolGateway(self.client)
        self.kb = KnowledgeBase.load(date(2026, 12, 5))

    def agent(self, patient: PatientRecord | None = None, call_id: str = "CALL-1",
              outcomes: list[CallOutcome] | None = None, slow_speech: bool = False,
              now: datetime = NOW, offline: bool = False) -> CallAgent:
        p = patient or PATIENTS["PT-0001"]
        tel = SimulatedTelephony(CALLER_ID, {p.phone: list(outcomes or [])})
        llms = (RuleBasedLLM(), RuleBasedSafetyLLM()) if offline else make_llms()
        return CallAgent(p, *llms, self.kb, self.tools, tel, call_id, now,
                         purpose=p.follow_up, slow_speech=slow_speech)


def demo_calls(now: datetime) -> list[tuple[str, CallResult]]:
    """Synthetic call history for the staff console demo: the eval scenarios, replayed as calls made at `now`.
    shortcut: in-memory and regenerated on start, replace with the Postgres call store (B-17)."""
    out = []
    for sc in json.loads((Path(__file__).parents[2] / "evals/scenarios/calls.json").read_text()):
        p = PATIENTS[sc["patient"]]
        agent = Env().agent(p, call_id=f"CALL-{sc['id']}", now=now, offline=True,
                            outcomes=[CallOutcome(o) for o in sc.get("outcomes", [])])
        out.append((p.patient_ref, agent.run(sc["lines"], {int(k): v for k, v in sc.get("barge_in", {}).items()})))
    return out
