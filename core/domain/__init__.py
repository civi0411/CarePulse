"""
Core Domain Layer.
Pure Domain Entities, Value Objects, Aggregates, Domain Events, and Hexagonal Ports.
Framework-agnostic.
"""
from core.domain.encounter import (
    ClinicalDiagnosis,
    ClinicalOrder,
    ClinicalSnapshot,
    DiagnosticReport,
    DiagnosisEntry,
    Encounter,
    LabValue,
    MicrobiologyAST,
    PriorTreatmentFailure,
    RegimenOption,
    ServiceRequest,
    VitalSigns,
)
from core.domain.department import (
    CaregiverContext,
    DepartmentalHub,
    DiseaseCluster,
    DiseaseClusterLink,
    InterDepartmentalConsult,
    NursingHandoverMAR,
    SBARSummary,
    WardTransferEvent,
)
from core.domain.events import Actor, DomainEvent, Provenance
from core.domain.gates import GATE_MAPPING, GATE_ORDER, GateStatus
from core.domain.ports import EncounterRepository

__all__ = [
    "Encounter",
    "ClinicalSnapshot",
    "VitalSigns",
    "LabValue",
    "ClinicalDiagnosis",
    "DiagnosisEntry",
    "ClinicalOrder",
    "ServiceRequest",
    "DiagnosticReport",
    "MicrobiologyAST",
    "DomainEvent",
    "Actor",
    "Provenance",
    "GateStatus",
    "GATE_ORDER",
    "GATE_MAPPING",
    "EncounterRepository",
    "SBARSummary",
    "NursingHandoverMAR",
    "CaregiverContext",
    "WardTransferEvent",
    "InterDepartmentalConsult",
    "DiseaseClusterLink",
    "DiseaseCluster",
    "DepartmentalHub",
]
