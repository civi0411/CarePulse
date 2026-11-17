"""
Encounter Domain Model (FHIR R4).
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from backend.app.domain.models.base import Reference, CodeableConcept

class Period(BaseModel):
    start: Optional[str] = None
    end: Optional[str] = None

class Encounter(BaseModel):
    id: str
    resourceType: str = "Encounter"
    status: str = "in-progress"  # planned | arrived | triaged | in-progress | onleave | finished | cancelled
    class_code: Optional[CodeableConcept] = None
    subject: Reference
    period: Optional[Period] = None

