"""
Patient & AllergyIntolerance Domain Models (FHIR R4).
"""
from typing import Optional, List
from pydantic import BaseModel, Field
from backend.app.domain.models.base import Identifier, CodeableConcept

class HumanName(BaseModel):
    use: Optional[str] = "official"
    family: str
    given: List[str] = Field(default_factory=list)

class Patient(BaseModel):
    id: str
    resourceType: str = "Patient"
    identifier: List[Identifier] = Field(default_factory=list)
    active: bool = True
    name: List[HumanName] = Field(default_factory=list)
    gender: Optional[str] = None
    birthDate: Optional[str] = None

class AllergyIntolerance(BaseModel):
    id: str
    resourceType: str = "AllergyIntolerance"
    clinicalStatus: CodeableConcept
    verificationStatus: CodeableConcept
    type: Optional[str] = "allergy"
    category: List[str] = Field(default_factory=list)
    criticality: Optional[str] = "low"
    code: CodeableConcept
    patient: str  # Patient reference

