"""
Evidence and Clinical Falsification Domain Entities for CarePulse.
Cung cấp các thực thể miền lõi cho:
1. Phủ định tất định (Negative Retrieval - RejectedOption)
2. Độ phủ tri thức & An toàn cấp cứu (CoverageStatus)
3. Giả thuyết chẩn đoán phản nghiệm (HypothesisFalsification - Pro vs. Con)
4. Dữ kiện y khoa được kiểm chứng (FactItem & EvidenceBundle)
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class RejectedOption(BaseModel):
    """
    Tùy chọn lâm sàng bị hệ thống loại trừ (Negative Retrieval / Phủ định tất định).
    Ghi nhận minh bạch lý do và ngưỡng kích hoạt (e.g., QTc kéo dài, suy thận eGFR < 30, dị ứng, tương tác).
    """
    candidate_name: str = Field(description="Tên thuốc, phác đồ hoặc hướng chẩn đoán bị loại trừ")
    candidate_type: Literal["drug", "route", "dose", "regimen", "diagnostic_hypothesis"] = Field(
        default="drug", description="Loại tùy chọn bị loại trừ"
    )
    reason: str = Field(description="Lý do chuyên môn loại trừ tùy chọn này")
    contraindication_code: str = Field(
        default="CONTRAINDICATION_RULE",
        description="Mã quy tắc chống chỉ định (e.g. CI_QT_PROLONGATION, CI_EGFR_SEVERE, CI_ALLERGY, CI_INTERACTION, CI_NO_INDICATION)"
    )
    trigger_values: Dict[str, Any] = Field(
        default_factory=dict,
        description="Giá trị thực tế của bệnh nhân kích hoạt quy tắc (e.g. {'qtc_ms': 510, 'threshold': 500})"
    )
    source_id: str = Field(
        default="src-by-cap-2020",
        description="Mã tài liệu hướng dẫn chuẩn trong sources.yaml làm căn cứ loại trừ"
    )
    alternative_suggested: Optional[str] = Field(
        default=None, description="Tùy chọn an toàn hơn được hệ thống đề xuất thay thế"
    )


class CoverageStatus(BaseModel):
    """
    Trạng thái độ phủ tri thức và an toàn lâm sàng (Coverage-Aware).
    Cung cấp trạng thái cho thanh CoverageBar 3 đèn trên UI.
    """
    pharmacy_gold_covered: bool = Field(
        default=True, description="Đèn 1: Tri thức Dược viện Gold chuẩn hóa (Dược thư / TT BYT)"
    )
    paraclinical_pending: List[str] = Field(
        default_factory=list, description="Đèn 2: Danh sách cận lâm sàng then chốt đang chờ kết quả"
    )
    safety_fail_closed: bool = Field(
        default=False, description="Đèn 3: Kích hoạt chế độ phòng vệ đóng (Fail-Closed) khi thiếu dữ liệu an toàn"
    )
    fail_closed_reasons: List[str] = Field(
        default_factory=list, description="Lý do kích hoạt Fail-Closed (e.g. allergy_status_unknown, missing_weight_kg)"
    )
    stat_break_glass_available: bool = Field(
        default=True,
        description="BẤT BIẾN LÂM SÀNG: Luôn khả dụng quyền ký cấp cứu Break-The-Glass bất kể thiếu dữ liệu!"
    )


class HypothesisFalsification(BaseModel):
    """
    Kết quả đánh giá giả thuyết chẩn đoán phản nghiệm (Pro vs. Con trên Knowledge Graph).
    """
    candidate_icd: str = Field(description="Mã ICD-10 của bệnh ứng viên")
    candidate_name: str = Field(description="Tên bệnh ứng viên")
    supporting_evidence: List[str] = Field(
        default_factory=list, description="Bằng chứng ủng hộ (PRO): triệu chứng, cận lâm sàng phù hợp"
    )
    refuting_or_missing: List[str] = Field(
        default_factory=list, description="Bằng chứng phản bác hoặc thiếu (CON): triệu chứng bắt buộc bị thiếu hoặc phủ định"
    )
    unexplained_findings: List[str] = Field(
        default_factory=list, description="Bất thường lâm sàng cấp tính không giải thích được bởi bệnh này hoặc bệnh nền"
    )
    falsification_score: float = Field(
        default=0.0, description="Điểm số phản nghiệm (càng cao càng có nhiều bằng chứng mâu thuẫn)"
    )


class FactItem(BaseModel):
    """Một mẩu dữ kiện lâm sàng đã được kiểm chứng (EvidenceItem / Fact Chip)."""
    fact_id: str = Field(description="Mã định danh duy nhất của Fact, e.g. FACT-PHARM-01")
    claim: str = Field(description="Nội dung khẳng định lâm sàng rút ra từ tài liệu hoặc dữ kiện")
    channel: Literal["KG", "TEXT", "RULE"] = Field(
        default="RULE",
        description="Kênh xuất xứ dữ kiện trong EvidenceBundle: KG (Đồ thị), TEXT (RAG văn bản), RULE (Luật tất định)",
    )
    authority_tier: Literal["TIER_A", "TIER_B", "TIER_C"] = Field(
        default="TIER_A", description="Phân cấp thẩm quyền y khoa (A: Dược thư/Bộ Y tế/Gold, B: Thử nghiệm/Nghiên cứu, C: Kinh nghiệm)"
    )
    valid_time: Optional[str] = Field(default=None, description="Thời điểm dữ kiện có hiệu lực")
    status: Literal["confirmed", "provisional", "refuted", "excluded"] = Field(
        default="confirmed", description="Trạng thái xác thực hoặc loại trừ của dữ kiện"
    )
    source_id: str = Field(default="S-BYT-2147-2026", description="Mã nguồn chuẩn trong sources.yaml")
    source_ref: Optional[str] = Field(default=None, description="Trích đoạn tham chiếu hoặc điều khoản cụ thể")


EvidenceItem = FactItem


class EvidenceBundle(BaseModel):
    """
    Gói bằng chứng tổng hợp đa chiều đi kèm hồ sơ bệnh nhân và y lệnh.
    """
    coverage_status: CoverageStatus = Field(default_factory=CoverageStatus)
    rejected_options: List[RejectedOption] = Field(default_factory=list)
    excluded: List[FactItem] = Field(
        default_factory=list,
        description="Các cạnh chống chỉ định/tương kỵ/loại trừ rút từ KG hoặc SafetyGrid",
    )
    falsifications: List[HypothesisFalsification] = Field(default_factory=list)
    facts: List[FactItem] = Field(default_factory=list)
    retrieval_mode: Literal["REAL_HYBRID", "DEGRADED"] = Field(
        default="REAL_HYBRID",
        description="Trạng thái truy xuất tri thức: REAL_HYBRID (Qdrant/FastEmbed vector) hoặc DEGRADED (Lexical fallback)",
    )


class NursingMARDiffInstruction(BaseModel):
    """
    Chỉ thị điều chỉnh lịch thuốc & quy trình điều dưỡng sinh ra từ biến cố Cận lâm sàng.
    Đích 2 trong 5 Đích Phân Bổ (Deterministic 5-Way Fan-Out).
    """
    instruction_type: Literal[
        "AUTO_HOLD_DOSE",
        "SPAWN_MONITORING_TASK",
        "PRE_ANTIBIOTIC_DRAW_GATE",
        "ISOLATION_PRECAUTION",
        "URGENT_RETRACTION_CHECK"
    ] = Field(description="Loại chỉ thị tác vụ cho Điều dưỡng")
    order_id: Optional[str] = Field(default=None, description="Mã y lệnh liên quan nếu áp dụng lên cữ thuốc")
    drug_name: Optional[str] = Field(default=None, description="Tên thuốc chịu tác động")
    reason: str = Field(description="Lý do chuyên môn kích hoạt chỉ thị (ngưỡng CLS hoặc vi sinh)")
    action_required: str = Field(description="Hành động điều dưỡng bắt buộc thực hiện tại giường")
    source_id: str = Field(default="src-nurse-cp03", description="Mã nguồn quy trình chuẩn trong sources.yaml")
    priority: Literal["ROUTINE", "URGENT", "STAT"] = Field(default="URGENT", description="Mức độ khẩn cấp")


class PharmacistExceptionTicket(BaseModel):
    """
    Phiếu yêu cầu Dược lâm sàng can thiệp / hội chẩn phát sinh từ Cận lâm sàng.
    Đích 3 trong 5 Đích Phân Bổ.
    """
    ticket_type: Literal[
        "TDM_DOSING_REQUIRED",
        "AKI_POLYPHARMACY_REVIEW",
        "AMS_RESTRICTED_ANTIBIOTIC",
        "DOCTOR_HARD_STOP_OVERRIDE",
        "STAT_POST_AUDIT"
    ] = Field(description="Loại yêu cầu dược lâm sàng")
    encounter_id: str = Field(description="Mã đợt khám của bệnh nhân")
    drug_name: str = Field(description="Tên thuốc cần thẩm định hoặc hiệu chỉnh liều")
    clinical_rationale: str = Field(description="Căn cứ cận lâm sàng hoặc tương tác kích hoạt phiếu")
    urgency: Literal["ROUTINE", "PRIORITY", "EMERGENCY"] = Field(default="PRIORITY", description="Độ ưu tiên xử lý")
    suggested_action: str = Field(description="Đề xuất can thiệp cho Dược sĩ lâm sàng")
    source_id: str = Field(default="src-by-ams-2020", description="Mã hướng dẫn trong sources.yaml")


class ContinuityAndDischargeGateItem(BaseModel):
    """
    Hạng mục kiểm soát tính liên tục điều trị, bàn giao SBAR hoặc điều kiện xuất viện (GATE_5 / GATE_6).
    Đích 5 trong 5 Đích Phân Bổ.
    """
    gate_type: Literal[
        "PENDING_CRITICAL_WORKUP",
        "OUTPATIENT_FOLLOWUP_LAB",
        "PERIOPERATIVE_HANDOVER"
    ] = Field(description="Loại cổng kiểm soát chuyển khoa hoặc xuất viện")
    description: str = Field(description="Nội dung kiểm soát (vd: Chờ cấy máu, bàn giao đảo ngược kháng đông)")
    status: Literal["BLOCKED", "WARNING", "CLEARED"] = Field(default="WARNING", description="Trạng thái cổng")
    pending_workup_ids: List[str] = Field(default_factory=list, description="Danh sách CLS cần chờ")
    handover_notes: str = Field(default="", description="Ghi chú bàn giao chuyên khoa hoặc dặn dò tái khám")

