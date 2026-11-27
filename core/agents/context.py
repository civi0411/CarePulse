"""
Clinical Context & Agent Result Data Contracts.
Cung cấp schema chuẩn hóa cho dữ liệu đầu vào và kết quả đầu ra của Agent System.
"""
from typing import Any, Literal

from pydantic import BaseModel, Field


class ClinicalContext(BaseModel):
    """Ngữ cảnh lâm sàng đồng nhất truyền vào các Agent."""
    patient_id: str = Field(default="", description="Mã định danh bệnh nhân")
    encounter_id: str = Field(default="", description="Mã đợt khám/điều trị")
    patient_name: str | None = None
    age: int = Field(default=0, description="Tuổi bệnh nhân")
    gender: str = "male"
    is_pregnant: bool = Field(default=False, description="Tình trạng thai kỳ (sản phụ)")
    trimester: int | None = Field(default=None, description="Tam cá nguyệt nếu đang mang thai (1, 2, 3)")
    is_lactating: bool = Field(default=False, description="Tình trạng đang cho con bú")
    comorbidities: list[str] = Field(default_factory=list, description="Tiền sử bệnh đồng mắc (mã ICD-10 hoặc chuỗi)")
    allergy_details: list[dict[str, Any]] = Field(default_factory=list, description="Chi tiết tiền sử dị ứng và mức độ phản ứng")
    genetic_traits: dict[str, Any] = Field(default_factory=dict, description="Đặc tính di truyền dược lý (G6PD, CYP2C19, HLA-B*1502)")
    chief_complaint: str = ""
    symptoms: list[str] = Field(default_factory=list)
    vitals: dict[str, Any] = Field(default_factory=dict) # {"temp": 38.8, "hr": 102, "sbp": 118, "dbp": 72, "rr": 26, "spo2": 93}
    active_medications: list[str] = Field(default_factory=list) # ["Warfarin 3mg"]
    allergies: list[str] = Field(default_factory=list) # ["Penicillin"]
    lab_results: dict[str, Any] = Field(default_factory=dict) # {"crp": 86.0, "wbc": 14.2, "egfr": 48.0, "inr": 2.45, "bun": 6.8}
    confirmed_diagnosis: str | None = None # "J18.9"
    diagnosis_title: str | None = None
    treatment_day: int = 1
    proposed_orders: list[dict[str, Any]] = Field(default_factory=list)
    previous_labs: dict[str, Any] = Field(default_factory=dict) # Cho DeltaMonitoringAgent
    ecg_findings: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)

class AgentResult(BaseModel):
    """Kết quả chuẩn hóa trả về từ mọi Clinical Agent."""
    agent_id: str
    status: Literal["ok", "warning", "blocked", "degraded", "insufficient_data", "requires_gate_3"] = "ok"
    data: dict[str, Any] = Field(default_factory=dict)
    provenance: dict[str, Any] = Field(default_factory=dict) # source_ids, model, confidence
    warnings: list[str] = Field(default_factory=list)
    hard_blocks: list[str] = Field(default_factory=list)
    human_review_required: bool = False
    execution_time_ms: float = 0.0
