"""
FHIR Infrastructure Integration Module.
Exports FHIRClient, validate_fhir_resource, and FHIRMapper.
"""
from core.infrastructure.fhir.client import FHIRClient, fhir_client
from core.infrastructure.fhir.validator import validate_fhir_resource
from core.infrastructure.fhir.mapper import FHIRMapper, fhir_mapper

__all__ = [
    "FHIRClient",
    "fhir_client",
    "validate_fhir_resource",
    "FHIRMapper",
    "fhir_mapper",
]

