"""
Agent Adapters for Cross-Domain Roles (Nurse & Pharmacist) Facade.
Re-exports the OOP ClinicalAgent adapters from `core.agents.clinical`.
"""
from core.agents.clinical.nurse_assistant import NurseAssistantAgent
from core.agents.clinical.pharmacist_consultant import PharmacistConsultantAgent

__all__ = [
    "NurseAssistantAgent",
    "PharmacistConsultantAgent",
]
