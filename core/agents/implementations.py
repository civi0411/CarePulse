"""
Concrete Clinical Agent Implementations (OOP Agents) Facade.
Re-exports the specialized clinical workflow agents and cross-domain adapters
from their dedicated modular files in `core.agents.clinical`.
"""
from core.agents.clinical.care_note_drafter import CareNoteDrafterAgent
from core.agents.clinical.delta_monitoring import DeltaMonitoringAgent
from core.agents.clinical.diagnostic import DiagnosticAgent
from core.agents.clinical.discharge import DischargeAgent
from core.agents.clinical.nurse_assistant import NurseAssistantAgent
from core.agents.clinical.nursing_planner import NursingPlannerAgent
from core.agents.clinical.order_builder import OrderBuilderAgent
from core.agents.clinical.pharmacist_consultant import PharmacistConsultantAgent

__all__ = [
    "CareNoteDrafterAgent",
    "DiagnosticAgent",
    "OrderBuilderAgent",
    "NursingPlannerAgent",
    "DeltaMonitoringAgent",
    "DischargeAgent",
    "NurseAssistantAgent",
    "PharmacistConsultantAgent",
]
