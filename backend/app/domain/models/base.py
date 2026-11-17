"""
Base FHIR R4 Domain Models.
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

class Coding(BaseModel):
    system: Optional[str] = None
    code: Optional[str] = None
    display: Optional[str] = None

class CodeableConcept(BaseModel):
    coding: List[Coding] = Field(default_factory=list)
    text: Optional[str] = None

class Reference(BaseModel):
    reference: Optional[str] = None
    display: Optional[str] = None

class Quantity(BaseModel):
    value: float
    unit: Optional[str] = None
    system: Optional[str] = None
    code: Optional[str] = None

class Identifier(BaseModel):
    system: Optional[str] = None
    value: Optional[str] = None

