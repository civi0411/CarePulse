"""
CarePlan & Task Domain Models (FHIR R4).
Hỗ trợ phân rã lịch trình chăm sóc theo giờ cho Điều dưỡng.
"""
from typing import Optional, List, Dict, Any, Literal
from pydantic import BaseModel, Field
from backend.app.domain.models.base import Reference, CodeableConcept

class Task(BaseModel):
    id: str
    resourceType: str = "Task"
    status: str = "requested"  # draft | requested | received | accepted | rejected | ready | in-progress | completed | cancelled
    intent: str = "order"
    code: CodeableConcept
    description: str
    for_patient: Reference
    encounter: Optional[Reference] = None
    execution_hour: Optional[int] = 8     # Ví dụ 08:00, 10:00, 14:00
    authority: Literal["autonomous", "order_required"] = "autonomous"
    completed_at: Optional[str] = None
    completed_by: Optional[str] = None

class CarePlan(BaseModel):
    id: str
    resourceType: str = "CarePlan"
    status: str = "draft"  # draft | active | on-hold | revoked | completed
    intent: str = "plan"
    title: Optional[str] = None
    subject: Reference
    encounter: Optional[Reference] = None
    period: Optional[Dict[str, Any]] = None
    activity: List[Dict[str, Any]] = Field(default_factory=list)
    approvals: Dict[str, bool] = Field(default_factory=lambda: {"doctor": False, "nurse": False})

