"""
Core Domain Layer.
Pure Domain Entities, Value Objects, Aggregates, Domain Events, and Hexagonal Ports.
Framework-agnostic.
"""
from core.domain.encounter import (
    ClinicalDiagnosis,
    ClinicalOrder,
    Encounter,
    LabValue,
    VitalSigns,
)
from core.domain.events import Actor, DomainEvent, Provenance
from core.domain.gates import GATE_MAPPING, GATE_ORDER, GateStatus
from core.domain.ports import EncounterRepository

__all__ = [
    "Encounter",
    "VitalSigns",
    "LabValue",
    "ClinicalDiagnosis",
    "ClinicalOrder",
    "DomainEvent",
    "Actor",
    "Provenance",
    "GateStatus",
    "GATE_ORDER",
    "GATE_MAPPING",
    "EncounterRepository",
]
