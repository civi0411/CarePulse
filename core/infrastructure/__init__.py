"""
Core Infrastructure Package.
Consolidates technical services: EMR Repositories, LLM Gateway, Event Store,
Knowledge Graph, FHIR Client, FSM, and Governance/PII Redaction.
"""
from core.infrastructure.events.store import event_store
from core.infrastructure.fhir.validator import validate_fhir_resource
from core.infrastructure.governance.pii_redactor import pii_redactor
from core.infrastructure.in_memory_encounter_repo import (
    InMemoryEncounterRepository,
    encounter_repository,
)
from core.infrastructure.kg.service import kg_service
from core.infrastructure.llm.gateway import llm_gateway

__all__ = [
    "InMemoryEncounterRepository",
    "encounter_repository",
    "event_store",
    "llm_gateway",
    "kg_service",
    "pii_redactor",
    "validate_fhir_resource",
]
