"""
Core Infrastructure Package.
Consolidates technical services: EMR Repositories, LLM Gateway, Event Store,
Knowledge Graph, FHIR Client, FSM, Governance/PII Redaction, and Safety Interceptors.
"""
from core.infrastructure.events.store import event_store
from core.infrastructure.fhir.client import FHIRClient, fhir_client
from core.infrastructure.fhir.mapper import FHIRMapper, fhir_mapper
from core.infrastructure.fhir.validator import validate_fhir_resource
from core.infrastructure.governance.pii_redactor import pii_redactor
from core.infrastructure.kg.drug_normalizer import DrugNormalizer, drug_normalizer
from core.infrastructure.kg.service import kg_service
from core.infrastructure.llm.gateway import llm_gateway
from core.infrastructure.repositories.in_memory_encounter_repo import (
    InMemoryEncounterRepository,
)
from core.infrastructure.repositories.sqlite_encounter_repo import (
    SqliteEncounterRepository,
    sqlite_encounter_repository,
)

# Mặc định sử dụng SqliteEncounterRepository (hồ sơ bệnh nhân thật từ SQLite)
encounter_repository = sqlite_encounter_repository

from core.infrastructure.bootstrap import bootstrap_runtime

bootstrap_runtime()

__all__ = [
    "InMemoryEncounterRepository",
    "SqliteEncounterRepository",
    "encounter_repository",
    "event_store",
    "llm_gateway",
    "kg_service",
    "pii_redactor",
    "validate_fhir_resource",
    "FHIRClient",
    "fhir_client",
    "FHIRMapper",
    "fhir_mapper",
    "DrugNormalizer",
    "drug_normalizer",
]
