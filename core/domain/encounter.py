"""
Core Domain Models for CarePulse Encounters and Clinical Entities.
Cung cấp các thực thể miền lõi (Domain Entities) chuẩn hóa cho Bệnh nhân, Sinh hiệu,
Xét nghiệm, Chẩn đoán và Y lệnh điều trị.
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class VitalSigns(BaseModel):
    """Bộ sinh hiệu chuẩn hóa của người bệnh."""
    temp: Optional[float] = Field(default=None, description="Thân nhiệt (°C)")
    hr: Optional[int] = Field(default=None, description="Nhịp tim (lần/phút)")
    sbp: Optional[int] = Field(default=None, description="Huyết áp tâm thu (mmHg)")
    dbp: Optional[int] = Field(default=None, description="Huyết áp tâm trương (mmHg)")
    rr: Optional[int] = Field(default=None, description="Nhịp thở (lần/phút)")
    spo2: Optional[int] = Field(default=None, description="Độ bão hòa oxy máu ngoại vi (%)")

    def to_dict(self) -> Dict[str, Any]:
        return {k: v for k, v in self.model_dump().items() if v is not None}


class DeidentifiedClinicalContext(BaseModel):
    """Ngữ cảnh lâm sàng được phép đưa vào prompt LLM (Bất biến 4).

    Schema là danh sách cho phép: chỉ các trường khai báo dưới đây được giữ lại, mọi khóa khác
    (họ tên, số điện thoại, địa chỉ, mã hồ sơ...) bị loại bỏ trước khi dựng prompt.
    """
    model_config = ConfigDict(extra="ignore")

    age: Optional[int] = Field(default=None, ge=0, le=150)
    gender: Optional[Literal["male", "female", "other"]] = None
    icd10: str = ""
    diagnosis_title: str = ""
    treatment_day: Optional[int] = Field(default=None, ge=0)
    vitals: VitalSigns = Field(default_factory=VitalSigns)
    active_medications: List[str] = Field(default_factory=list)
    allergies: List[str] = Field(default_factory=list)
    symptoms: List[str] = Field(default_factory=list)

    def to_prompt_dict(self) -> Dict[str, Any]:
        return self.model_dump(exclude_none=True)


class LabValue(BaseModel):
    """Kết quả xét nghiệm cận lâm sàng có mã danh mục."""
    code: str = Field(description="Mã LOINC hoặc mã nội bộ")
    name: str = Field(description="Tên xét nghiệm (vd: CRP, WBC, eGFR)")
    value: float = Field(description="Giá trị định lượng")
    unit: str = Field(default="", description="Đơn vị đo")
    reference_range: Optional[str] = Field(default=None, description="Khoảng tham chiếu")
    flag: Optional[Literal["normal", "high", "low", "critical"]] = Field(default="normal")


class ClinicalDiagnosis(BaseModel):
    """Chẩn đoán lâm sàng gắn mã ICD-10 và nguồn y văn."""
    icd10: str = Field(description="Mã ICD-10 chuẩn (vd: J18.9)")
    title: str = Field(description="Tên bệnh lý theo danh mục Bộ Y Tế")
    is_primary: bool = Field(default=False, description="Chẩn đoán chính hay phân biệt")
    probability: float = Field(default=0.0, description="Độ tin cậy gợi ý từ AI (0.0 - 1.0)")
    source_id: Optional[str] = Field(default=None, description="Trích dẫn guideline trong knowledge/")


class ClinicalOrder(BaseModel):
    """Y lệnh điều trị (thuốc hoặc chăm sóc điều dưỡng)."""
    id: Optional[str] = None
    order_type: Literal["medication", "nursing", "diet", "lab", "imaging"] = "medication"
    item_name: str = Field(description="Tên thuốc hoặc thủ thuật")
    dose: Optional[str] = None
    route: Optional[str] = None
    frequency: Optional[str] = None
    instructions: Optional[str] = None
    prescribed_by: Optional[str] = None
    is_verified: bool = False


class Encounter(BaseModel):
    """Hồ sơ đợt khám / điều trị nội trú đầy đủ của bệnh nhân."""
    encounter_id: str
    patient_id: str
    patient_name: str
    age: int
    gender: Literal["male", "female", "other"] = "male"
    chief_complaint: str = ""
    symptoms: List[str] = Field(default_factory=list)
    vitals: Dict[str, Any] = Field(default_factory=dict)
    active_medications: List[str] = Field(default_factory=list)
    allergies: List[str] = Field(default_factory=list)
    lab_results: Dict[str, Any] = Field(default_factory=dict)
    primary_diagnosis: Optional[ClinicalDiagnosis] = None
    differential_diagnoses: List[ClinicalDiagnosis] = Field(default_factory=list)
    orders: List[ClinicalOrder] = Field(default_factory=list)
    stage: str = "intake"
    treatment_day: int = 1
    metadata: Dict[str, Any] = Field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump()

