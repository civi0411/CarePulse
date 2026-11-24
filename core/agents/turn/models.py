"""Domain Event Data Contracts & Execution State for ClinicalTurnEngine."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from core.domain.evidence import (
    ContinuityAndDischargeGateItem,
    NursingMARDiffInstruction,
    PharmacistExceptionTicket,
)

CLSSourceTier = Literal["TIER_A_CERTIFIED", "TIER_C_AI_MODEL"]
DiagnosisCertainty = Literal["WORKING", "CONFIRMED", "RULED_OUT", "PIVOTED"]
OrderIntent = Literal["EMPIRICAL", "TARGETED", "RESCUE", "PROPHYLAXIS"]


class CLSEvent(BaseModel):
    """Sự kiện cận lâm sàng mới trả về hệ thống."""

    event_id: str
    encounter_id: str
    tier: CLSSourceTier = "TIER_A_CERTIFIED"
    modality: Literal["blood_lab", "urine_lab", "fluid_lab", "imaging", "functional", "microbiology"]
    code: str
    name: str
    value: Optional[float] = None
    text_value: Optional[str] = None
    unit: str = ""
    status: Literal["preliminary", "final", "corrected", "retracted"] = "final"
    supersedes_fact_id: Optional[str] = None
    reported_at: Optional[str] = None
    data_payload: Dict[str, Any] = Field(default_factory=dict)


class DiagnosisDiff(BaseModel):
    """Chênh lệch chẩn đoán sau khi áp dụng sự kiện CLS."""

    action: Literal["NO_CHANGE", "CONFIRM", "PIVOT", "RULE_OUT"]
    previous_icd10: Optional[str] = None
    new_icd10: str
    new_title: str
    certainty: DiagnosisCertainty
    supporting_fact_ids: List[str] = Field(default_factory=list)
    rationale: str
    target_department: Optional[str] = None
    bayesian_posterior: Optional[float] = None
    post_test_odds: Optional[float] = None


class OrderDiffItem(BaseModel):
    """Mục thay đổi y lệnh cụ thể."""

    action: Literal["CONTINUE", "ADJUST_DOSE", "DISCONTINUE", "STEP_DOWN", "ADD_NEW"]
    drug_name: str
    atc_code: Optional[str] = None
    current_regimen: Optional[str] = None
    proposed_regimen: Optional[str] = None
    intent: OrderIntent = "TARGETED"
    reason: str
    supporting_fact_ids: List[str] = Field(default_factory=list)
    supersedes_order_id: Optional[str] = None
    requires_clinician_approval: bool = True


class CLSTriggerResult(BaseModel):
    """Kết quả tính toán toàn diện sau một nhịp CLS (Deterministic 5-Way Fan-Out)."""

    encounter_id: str
    event_id: str
    processed_at: str
    tier: CLSSourceTier
    status: Literal["SUCCESS_COMMITTED", "PENDING_CLINICIAN_CONFIRM", "RETRACTION_PROCESSED", "IGNORED_BY_KILL_SWITCH"]
    diagnosis_diff: Optional[DiagnosisDiff] = None
    order_diffs: List[OrderDiffItem] = Field(default_factory=list)
    safety_alerts: List[Dict[str, Any]] = Field(default_factory=list)
    retracted_draft_order_ids: List[str] = Field(default_factory=list)
    urgent_toast_alert: Optional[str] = None
    evidence_citations: List[Dict[str, Any]] = Field(default_factory=list)
    nursing_mar_diffs: List[NursingMARDiffInstruction] = Field(default_factory=list)
    pharmacy_tickets: List[PharmacistExceptionTicket] = Field(default_factory=list)
    continuity_gates: List[ContinuityAndDischargeGateItem] = Field(default_factory=list)
    triggers_selective_409: bool = False
    paraclinical_bundle: Optional[Dict[str, Any]] = None
    scoring_results: List[Dict[str, Any]] = Field(default_factory=list)
    bayesian_belief_state: Optional[Dict[str, Any]] = None
    alert_triaged_result: Optional[Dict[str, Any]] = None


@dataclass
class TurnExecutionState:
    """Trạng thái làm việc chia sẻ qua chuỗi xử lý ICLSHandler trong một nhịp CLS."""

    encounter: Any
    event: CLSEvent
    timeline: Any
    curr_icd10: str
    card: Optional[Dict[str, Any]]
    gates: Dict[str, Any]
    bundle: Dict[str, Any]
    thin_ai_store: Any = None
    diag_diff: Optional[DiagnosisDiff] = None
    order_diffs: List[OrderDiffItem] = field(default_factory=list)
    safety_alerts: List[Dict[str, Any]] = field(default_factory=list)
    nursing_mar_diffs: List[NursingMARDiffInstruction] = field(default_factory=list)
    pharmacy_tickets: List[PharmacistExceptionTicket] = field(default_factory=list)
    continuity_gates: List[ContinuityAndDischargeGateItem] = field(default_factory=list)
    triggers_selective_409: bool = False

