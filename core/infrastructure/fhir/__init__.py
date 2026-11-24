"""
FHIR Infrastructure Integration Module.
Exports FHIRClient, validate_fhir_resource, and FHIRMapper.
"""
from core.infrastructure.fhir.client import FHIRClient, fhir_client, FHIREncounterRepository
from core.infrastructure.fhir.validator import validate_fhir_resource
from core.infrastructure.fhir.mapper import FHIRMapper, fhir_mapper
from core.infrastructure.fhir.cds_hooks import CDSHooksService, cds_hooks_service

__all__ = [
    "FHIRClient",
    "fhir_client",
    "FHIREncounterRepository",
    "validate_fhir_resource",
    "FHIRMapper",
    "fhir_mapper",
    "CDSHooksService",
    "cds_hooks_service",
]

