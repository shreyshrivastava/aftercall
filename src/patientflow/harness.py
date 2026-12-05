"""Wires a call agent against the in-process mock API. Shared by demo, evals and tests."""

from datetime import UTC, date, datetime

from fastapi.testclient import TestClient

from mock_api.server import Faults, create_app
from patientflow.dialogue.agent import CallAgent
from patientflow.identity import PatientRecord
from patientflow.nlu.intent import RuleBasedLLM
from patientflow.rag.kb import KnowledgeBase
from patientflow.safety.engine import RuleBasedSafetyLLM
from patientflow.synthetic import PATIENTS
from patientflow.tools.gateway import ToolGateway
from patientflow.voice.pipeline import CallOutcome, SimulatedTelephony

CALLER_ID = "+441134960000"  # Ofcom drama range stub
NOW = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)


class Env:
    def __init__(self, faults: Faults | None = None) -> None:
        self.app = create_app(faults)
        self.client = TestClient(self.app, raise_server_exceptions=False)
        self.tools = ToolGateway(self.client)
        self.kb = KnowledgeBase.load(date(2026, 12, 5))

    def agent(self, patient: PatientRecord | None = None, call_id: str = "CALL-1",
              outcomes: list[CallOutcome] | None = None, slow_speech: bool = False) -> CallAgent:
        p = patient or PATIENTS["PT-0001"]
        tel = SimulatedTelephony(CALLER_ID, {p.phone: list(outcomes or [])})
        return CallAgent(p, RuleBasedLLM(), RuleBasedSafetyLLM(), self.kb, self.tools, tel, call_id, NOW,
                         slow_speech=slow_speech)
