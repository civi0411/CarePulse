"""
MedicationRequest & ServiceRequest Domain Models (FHIR R4).
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from backend.app.domain.models.base import Reference, CodeableConcept

class Dosage(BaseModel):
    text: Optional[str] = None
    timing: Optional[Dict[str, Any]] = None
    route: Optional[CodeableConcept] = None

class MedicationRequest(BaseModel):
    id: str
    resourceType: str = "MedicationRequest"
    status: str = "active"  # draft | active | on-hold | cancelled | completed
    intent: str = "order"   # proposal | plan | order
    medicationCodeableConcept: CodeableConcept
    subject: Reference
    encounter: Optional[Reference] = None
    dosageInstruction: List[Dosage] = Field(default_factory=list)
    authoredOn: Optional[str] = None

class ServiceRequest(BaseModel):
    id: str
    resourceType: str = "ServiceRequest"
    status: str = "active"
    intent: str = "order"
    code: CodeableConcept
    subject: Reference
    encounter: Optional[Reference] = None
    occurrenceDateTime: Optional[str] = None

