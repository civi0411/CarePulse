"""Pydantic Request Schemas cho Ward Router (/api/v1/ward)."""
from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


class LineFields(BaseModel):
    kind: Literal["drug", "lab", "monitor", "other"] = "drug"
    drug: str = Field("", max_length=200)
    dose: str = Field("", max_length=80)
    route: str = Field("", max_length=40)
    frequency: str = Field("", max_length=200)
    duration: str = Field("", max_length=80)
    text: str = Field("", max_length=300)
    reason: str = Field("", max_length=300)


class EditBody(BaseModel):
    changes: dict[str, str]
    reason: str = Field(max_length=500)
    expected_version: Optional[int] = None
    expected_safety_version: Optional[int] = None


class AddBody(BaseModel):
    line: LineFields
    expected_version: Optional[int] = None
    expected_safety_version: Optional[int] = None


class ReasonBody(BaseModel):
    reason: str = Field(max_length=500)
    expected_version: Optional[int] = None
    expected_safety_version: Optional[int] = None


class ConfirmBody(BaseModel):
    value: bool = True
    expected_version: Optional[int] = None
    expected_safety_version: Optional[int] = None


class OverrideBody(BaseModel):
    reason_code: str = Field(
        description="Mã lý do ghi đè (BENEFIT_OUTWEIGHS_RISK, NO_ALTERNATIVE_AVAILABLE, PATIENT_TOLERATED_PREVIOUSLY, SPECIALIST_CONSENSUS)"
    )
    note: Optional[str] = Field(default="", max_length=500, description="Ghi chú lâm sàng bổ sung")
    expected_version: Optional[int] = None
    expected_safety_version: Optional[int] = None


class TextBody(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class StatBreakBody(BaseModel):
    reason: str = Field(default="", max_length=500, description="Lý do cấp cứu kích hoạt STAT Break-the-Glass")
    expected_version: Optional[int] = None
    expected_safety_version: Optional[int] = None


class CLSEventBody(BaseModel):
    tier: Literal["TIER_A_CERTIFIED", "TIER_B_PRELIMINARY", "TIER_C_AI_MODEL"] = "TIER_A_CERTIFIED"
    modality: Literal["blood_lab", "microbiology_ast", "imaging", "ecg", "pathology", "bedside"] = "blood_lab"
    code: str = Field(description="Mã chỉ số cận lâm sàng (ví dụ: K, QTC, RAD-CXR, FIND_LUNG_CONSOLIDATION)")
    name: str = Field(description="Tên xét nghiệm / chẩn đoán hình ảnh")
    value: Optional[float] = None
    unit: str = ""
    text_value: Optional[str] = None
    data_payload: dict = Field(default_factory=dict)
    status: Literal["final", "preliminary", "corrected", "retracted"] = "final"
    supersedes_fact_id: Optional[str] = None


class PlanBody(BaseModel):
    plan: dict


class ResolveBody(BaseModel):
    accept: bool


class FiveRightsBody(BaseModel):
    right_patient: bool = True
    right_drug: bool = True
    right_dose: bool = True
    right_route: bool = True
    right_time: bool = True


class CompleteTaskBody(BaseModel):
    five_rights: Optional[FiveRightsBody] = None
    second_nurse_id: Optional[str] = Field(default=None, description="Mã điều dưỡng thứ 2 đối kiểm độc lập (High-Alert / JCI IPSG 3)")
    expected_version: Optional[int] = None
    expected_safety_version: Optional[int] = None


class UpdateDiagnosisBody(BaseModel):
    icd10: str = Field(min_length=2, max_length=20, description="Mã ICD-10 của chẩn đoán chính mới (vd: I50.9, J18.9)")
    title: str = Field(min_length=1, max_length=200, description="Tên chẩn đoán lâm sàng")
    reason: str = Field(default="", max_length=500, description="Lý do chuyên môn điều chỉnh chẩn đoán")
    comorbidities: Optional[list[str]] = Field(default=None, description="Danh sách bệnh kèm theo nếu có")
    expected_version: Optional[int] = None
    expected_safety_version: Optional[int] = None


class HoldTaskBody(BaseModel):
    reason: str = Field(min_length=1, max_length=500, description="Lý do hoãn cữ thuốc tại giường (vd: BN nôn không uống được)")
    expected_version: Optional[int] = None
    expected_safety_version: Optional[int] = None


class ClassifyBody(BaseModel):
    text: str = Field(min_length=1, max_length=300)


class KillSwitchUpdateBody(BaseModel):
    enabled: bool
    reason: str = Field(default="", max_length=500)


class ApplyRegimenBody(BaseModel):
    option_id: str = Field(min_length=1, max_length=64)


class ConfirmAllSafeBody(BaseModel):
    dwell_time_ms: int = Field(default=0, ge=0, le=3_600_000, description="Thời gian bác sĩ/dược sĩ đã xem trước khi bấm ký nhanh (ms)")
    expected_version: Optional[int] = None
    expected_safety_version: Optional[int] = None


class BedsideVitalsBody(BaseModel):
    temp: Optional[float] = Field(default=None, ge=30.0, le=45.0)
    hr: Optional[int] = Field(default=None, ge=20, le=260)
    sbp: Optional[int] = Field(default=None, ge=40, le=300)
    dbp: Optional[int] = Field(default=None, ge=20, le=200)
    rr: Optional[int] = Field(default=None, ge=4, le=80)
    spo2: Optional[int] = Field(default=None, ge=40, le=100)
    urine_output_ml_hr: Optional[float] = Field(default=None, ge=0.0, le=5000.0)
    weight_kg: Optional[float] = Field(default=None, ge=0.5, le=300.0)


class ClinicianFeedbackBody(BaseModel):
    target_type: Literal["regimen", "diagnosis", "step_down", "care_note", "panel"] = "regimen"
    target_id: str = Field(min_length=1, max_length=80)
    rating: Literal["up", "down"]
    note: str = Field(default="", max_length=300)


class TransferDepartmentBody(BaseModel):
    to_department: str = Field(min_length=1, max_length=120, description="Khoa tiếp nhận trong cùng bệnh viện")
    reason: str = Field(min_length=2, max_length=400, description="Lý do chuyển khoa nội bộ")


