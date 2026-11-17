"""
Condition & Observation Domain Models (FHIR R4).
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from backend.app.domain.models.base import Reference, CodeableConcept, Quantity

class Condition(BaseModel):
    id: str
    resourceType: str = "Condition"
    clinicalStatus: CodeableConcept
    verificationStatus: Optional[CodeableConcept] = None
    category: List[CodeableConcept] = Field(default_factory=list)
    code: CodeableConcept
    subject: Reference
    encounter: Optional[Reference] = None
    onsetDateTime: Optional[str] = None

class Observation(BaseModel):
    id: str
    resourceType: str = "Observation"
    status: str = "final"
    category: List[CodeableConcept] = Field(default_factory=list)
    code: CodeableConcept
    subject: Reference
    encounter: Optional[Reference] = None
    valueQuantity: Optional[Quantity] = None
    valueString: Optional[str] = None
    effectiveDateTime: Optional[str] = None

