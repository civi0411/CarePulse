"""
Composition Domain Model (FHIR R4 - Discharge Summary).
Hồ sơ bệnh án tổng kết xuất viện chuẩn Bộ Y tế.
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from backend.app.domain.models.base import Reference, CodeableConcept

class Section(BaseModel):
    title: str
    code: Optional[CodeableConcept] = None
    text: Dict[str, Any]  # status, div (HTML/Markdown content)

class Composition(BaseModel):
    id: str
    resourceType: str = "Composition"
    status: str = "final"  # preliminary | final | amended | entered-in-error
    type: CodeableConcept
    subject: Reference
    encounter: Reference
    date: str
    author: List[Reference] = Field(default_factory=list)
    title: str = "BẢN TÓM TẮT HỒ SƠ BỆNH ÁN XUẤT VIỆN"
    section: List[Section] = Field(default_factory=list)

