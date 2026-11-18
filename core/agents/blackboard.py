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
from core.contracts import GATE_MAPPING, GATE_ORDER, GateStatus


class EncounterBlackboard(BaseModel):
    """Bảng đen trạng thái đợt khám lâm sàng."""
    encounter_id: str = "enc-V2611-0042-01"
    patient_id: str = "V2611-0042"
    patient_name: Optional[str] = "Nguyễn Văn An"
    age: int = 67
    gender: str = "male"
    chief_complaint: str = ""
    symptoms: List[str] = Field(default_factory=list)
    vitals: Dict[str, Any] = Field(default_factory=dict)
    active_medications: List[str] = Field(default_factory=list)
    allergies: List[str] = Field(default_factory=list)
    lab_results: Dict[str, Any] = Field(default_factory=dict)
    previous_labs: Dict[str, Any] = Field(default_factory=dict)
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

    def to_context(self) -> ClinicalContext:
        """Chuyển đổi ngược về ClinicalContext tương thích các hàm cũ."""
        return ClinicalContext(
            patient_id=self.patient_id,
            encounter_id=self.encounter_id,
            patient_name=self.patient_name,
            age=self.age,
            gender=self.gender,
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
            metadata=copy.deepcopy(self.metadata)
        )

    def set_result(self, agent_id: str, result: AgentResult) -> None:
        """Ghi nhận kết quả của Agent lên bảng đen."""
        self.agent_results[agent_id] = result

    def get_result(self, agent_id: str) -> Optional[AgentResult]:
        """Đọc kết quả của Agent đã chạy trước đó."""
        return self.agent_results.get(agent_id)

