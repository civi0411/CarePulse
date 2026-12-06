"""
Encounter Blackboard (Shared Working Memory Pattern).
Cung cấp bảng đen (Blackboard) lưu trữ trạng thái lâm sàng dùng chung cho các Agent trong một đợt khám/điều trị.
Thay thế việc các Agent chạy độc lập và không thấy kết quả của nhau.
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from core.agents.context import AgentResult, ClinicalContext
from core.domain.gates import GATE_MAPPING, GATE_ORDER, GateStatus


class EncounterBlackboard(BaseModel):
    """Bảng đen trạng thái đợt khám lâm sàng."""
    encounter_id: str = "enc-V2611-0042-01"
    patient_id: str = "V2611-0042"
    patient_name: Optional[str] = None
    age: int = 50
    gender: str = "male"
    is_pregnant: bool = False
    trimester: Optional[int] = None
    is_lactating: bool = False
    comorbidities: List[str] = Field(default_factory=list)
    allergy_details: List[Dict[str, Any]] = Field(default_factory=list)
    genetic_traits: Dict[str, Any] = Field(default_factory=dict)
    chief_complaint: str = ""
    symptoms: List[str] = Field(default_factory=list)
    vitals: Dict[str, Any] = Field(default_factory=dict)
    active_medications: List[str] = Field(default_factory=list)
    allergies: List[str] = Field(default_factory=list)
    lab_results: Dict[str, Any] = Field(default_factory=dict)
    previous_labs: Dict[str, Any] = Field(default_factory=dict)
    service_requests: List[Dict[str, Any]] = Field(default_factory=list)
    diagnostic_reports: List[Dict[str, Any]] = Field(default_factory=list)
    microbiology_ast: List[Dict[str, Any]] = Field(default_factory=list)
    confirmed_diagnosis: Optional[str] = None
    diagnosis_title: Optional[str] = None
    treatment_day: int = 1
    proposed_orders: List[Dict[str, Any]] = Field(default_factory=list)
    agent_results: Dict[str, AgentResult] = Field(default_factory=dict)
    gate_states: Dict[str, GateStatus] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    def __init__(self, **data: Any):
        super().__init__(**data)
        if not self.gate_states:
            self.gate_states = {
                gid: GateStatus(gate_id=gid, status="PENDING")
                for gid in GATE_ORDER
            }

    @classmethod
    def from_context(cls, ctx: ClinicalContext) -> EncounterBlackboard:
        """Khởi tạo Blackboard từ một ClinicalContext."""
        return cls(
            encounter_id=ctx.encounter_id,
            patient_id=ctx.patient_id,
            patient_name=ctx.patient_name,
            age=ctx.age,
            gender=ctx.gender,
            is_pregnant=ctx.is_pregnant,
            trimester=ctx.trimester,
            is_lactating=ctx.is_lactating,
            comorbidities=copy.deepcopy(ctx.comorbidities),
            allergy_details=copy.deepcopy(ctx.allergy_details),
            genetic_traits=copy.deepcopy(ctx.genetic_traits),
            chief_complaint=ctx.chief_complaint,
            symptoms=copy.deepcopy(ctx.symptoms),
            vitals=copy.deepcopy(ctx.vitals),
            active_medications=copy.deepcopy(ctx.active_medications),
            allergies=copy.deepcopy(ctx.allergies),
            lab_results=copy.deepcopy(ctx.lab_results),
            previous_labs=copy.deepcopy(ctx.previous_labs),
            confirmed_diagnosis=ctx.confirmed_diagnosis,
            diagnosis_title=ctx.diagnosis_title,
            treatment_day=ctx.treatment_day,
            proposed_orders=copy.deepcopy(ctx.proposed_orders),
            metadata=copy.deepcopy(ctx.metadata)
        )

    @classmethod
    def from_encounter(cls, enc: Any, chief_complaint_override: Optional[str] = None) -> EncounterBlackboard:
        """Khởi tạo Blackboard trực tiếp từ một đối tượng Encounter miền lõi."""
        cc = chief_complaint_override if chief_complaint_override else getattr(enc, "chief_complaint", "")
        vitals = enc.vitals.to_dict() if hasattr(enc.vitals, "to_dict") else dict(enc.vitals or {})
        return cls(
            encounter_id=enc.encounter_id,
            patient_id=enc.patient_id,
            patient_name=getattr(enc, "patient_name", None),
            age=getattr(enc, "age", 65),
            gender=getattr(enc, "gender", "male"),
            is_pregnant=getattr(enc, "is_pregnant", False),
            trimester=getattr(enc, "trimester", None),
            is_lactating=getattr(enc, "is_lactating", False),
            comorbidities=list(getattr(enc, "comorbidities", [])),
            allergy_details=list(getattr(enc, "allergy_details", [])),
            genetic_traits=dict(getattr(enc, "genetic_traits", {})),
            chief_complaint=cc,
            symptoms=list(getattr(enc, "symptoms", [])),
            vitals=vitals,
            active_medications=list(getattr(enc, "active_medications", [])),
            allergies=list(getattr(enc, "allergies", [])),
            lab_results=dict(getattr(enc, "lab_results", {})),
            service_requests=[sr.model_dump() if hasattr(sr, "model_dump") else sr for sr in getattr(enc, "service_requests", [])],
            diagnostic_reports=[dr.model_dump() if hasattr(dr, "model_dump") else dr for dr in getattr(enc, "diagnostic_reports", [])],
            microbiology_ast=[ast.model_dump() if hasattr(ast, "model_dump") else ast for ast in getattr(enc, "microbiology_ast", [])],
            confirmed_diagnosis=enc.primary_diagnosis.icd10 if getattr(enc, "primary_diagnosis", None) else None,
            diagnosis_title=enc.primary_diagnosis.title if getattr(enc, "primary_diagnosis", None) else None,
            treatment_day=getattr(enc, "treatment_day", 1),
            metadata=dict(getattr(enc, "metadata", {}) or {})
        )

    def to_context(self) -> ClinicalContext:
        """Chuyển đổi ngược về ClinicalContext, bảo toàn các báo cáo CLS đa phương thức."""
        merged_meta = copy.deepcopy(self.metadata)
        if self.diagnostic_reports and "diagnostic_reports" not in merged_meta:
            merged_meta["diagnostic_reports"] = copy.deepcopy(self.diagnostic_reports)
        if self.service_requests and "service_requests" not in merged_meta:
            merged_meta["service_requests"] = copy.deepcopy(self.service_requests)
        if self.microbiology_ast and "microbiology_ast" not in merged_meta:
            merged_meta["microbiology_ast"] = copy.deepcopy(self.microbiology_ast)
        return ClinicalContext(
            patient_id=self.patient_id,
            encounter_id=self.encounter_id,
            patient_name=self.patient_name,
            age=self.age,
            gender=self.gender,
            is_pregnant=self.is_pregnant,
            trimester=self.trimester,
            is_lactating=self.is_lactating,
            comorbidities=copy.deepcopy(self.comorbidities),
            allergy_details=copy.deepcopy(self.allergy_details),
            genetic_traits=copy.deepcopy(self.genetic_traits),
            chief_complaint=self.chief_complaint,
            symptoms=copy.deepcopy(self.symptoms),
            vitals=copy.deepcopy(self.vitals),
            active_medications=copy.deepcopy(self.active_medications),
            allergies=copy.deepcopy(self.allergies),
            lab_results=copy.deepcopy(self.lab_results),
            confirmed_diagnosis=self.confirmed_diagnosis,
            diagnosis_title=self.diagnosis_title,
            treatment_day=self.treatment_day,
            proposed_orders=copy.deepcopy(self.proposed_orders),
            previous_labs=copy.deepcopy(self.previous_labs),
            metadata=merged_meta,
        )

    def set_result(self, agent_id: str, result: AgentResult) -> None:
        """Ghi nhận kết quả của Agent lên bảng đen."""
        self.agent_results[agent_id] = result

    def get_result(self, agent_id: str) -> Optional[AgentResult]:
        """Đọc kết quả của Agent đã chạy trước đó."""
        return self.agent_results.get(agent_id)

