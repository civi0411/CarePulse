"""ClinLoop: cầu nối khối thu nhận giọng nói (VoiceForm) → lưới an toàn Làn 1 của CarePulse.

Router mỏng: chỉ validate hợp đồng ApprovedIntakeBundle v1 và gọi `core.agents.intake_review`.
Mã ca bắt buộc là mã giả `MOCK_` trong giai đoạn Sprint (dữ liệu giả lập, Zero-PHI).
"""
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from backend.app.presentation.api_v1.auth import current_principal
from core.agents.intake_review import review_intake
from core.domain.ports import Principal

router = APIRouter(prefix="/api/v1/collab", tags=["2. An toàn Thuốc & Hậu kiểm Dược"])


class Proposal(BaseModel):
    suggestion_id: str = Field(max_length=120)
    section: str = Field(default="", max_length=60)
    text: str = Field(max_length=4000)


class ApprovedIntakeBundle(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    case_ref: str = Field(pattern=r"^MOCK_[A-Za-z0-9_\-]{1,60}$")
    specialty: str = Field(default="NEURO_SPINE_OPD", max_length=40)
    egfr: float | None = Field(default=None, ge=0, le=200)
    weight_kg: float | None = Field(default=None, ge=0, le=400)
    age_years: float | None = Field(default=None, ge=0, le=130)
    allergy_status: Literal["present", "none_confirmed", "unknown"] = "unknown"
    allergies: list[str] = Field(default_factory=list, max_length=30)
    medication_status: Literal["present", "none_confirmed", "unknown"] = "unknown"
    medications: list[str] = Field(default_factory=list, max_length=50)
    proposals: list[Proposal] = Field(default_factory=list, max_length=40)


@router.post("/intake-review")
def intake_review(bundle: ApprovedIntakeBundle, who: Principal = Depends(current_principal)) -> dict:
    """Soát hồ sơ ngoại trú đã được bác sĩ duyệt (Cổng A) bằng lưới an toàn thuốc 6 lớp, trả SafetyReview v1."""
    _ = who
    return review_intake(bundle.model_dump())
