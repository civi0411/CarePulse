"""
Core Domain Layer — Departmental Specialty Hubs, Disease Clusters, Inter-Departmental Consults,
Ward Transfers (SBAR), Nursing Handover (MAR), and Caregiver/Family Context.
Framework-agnostic Pydantic models.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class SBARSummary(BaseModel):
    """
    Tóm tắt chuyển khoa / bàn giao lâm sàng chuẩn SBAR
    (Situation, Background, Assessment, Recommendation).
    """
    situation: str = Field(description="S — Tình huống hiện tại: Lý do chuyển khoa, chẩn đoán chính hiện tại")
    background: str = Field(description="B — Tiền sử & Diễn biến: Bệnh nền, dị ứng, phác đồ điều trị các ngày qua")
    assessment: str = Field(description="A — Đánh giá hiện trạng: Sinh hiệu, xét nghiệm/CĐHA bất thường then chốt, dịch truyền đang chạy")
    recommendation: str = Field(description="R — Khuyến nghị & Kế hoạch tiếp theo: Y lệnh cần duy trì, thuốc cần chỉnh, lưu ý đặc biệt")
    pending_tasks: List[str] = Field(default_factory=list, description="Các xét nghiệm/thủ thuật đang chờ kết quả")


class NursingHandoverMAR(BaseModel):
    """
    Bàn giao Điều dưỡng khi chuyển khoa — Tập trung vào MAR 24h, đường truyền và rủi ro.
    """
    care_level: Literal["LEVEL_1", "LEVEL_2", "LEVEL_3"] = Field(
        default="LEVEL_2",
        description="Phân cấp chăm sóc: Cấp 1 (toàn diện), Cấp 2, Cấp 3 (TT 31/2021/TT-BYT)"
    )
    vital_signs_summary: str = Field(default="", description="Sinh hiệu gần nhất bàn giao")
    active_infusions: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Các dịch truyền/kháng sinh đang truyền dở (tên, tốc độ ml/h, thể tích còn lại)"
    )
    administered_medications_today: List[str] = Field(
        default_factory=list,
        description="Các cử thuốc đã dùng trong ngày (MAR đã tích)"
    )
    pending_medications_today: List[str] = Field(
        default_factory=list,
        description="Các cử thuốc còn lại trong ngày khoa nhận cần tiếp tục thực hiện"
    )
    invasive_lines: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Đường truyền xâm lấn: Kim luồn tĩnh mạch ngoại vi (vị trí, ngày đặt), CVC, Sonde dạ dày, Sonde Foley"
    )
    drainage_tubes: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Ống dẫn lưu phẫu thuật: Vị trí, số lượng và tính chất dịch dẫn lưu"
    )
    fall_risk_score: Optional[int] = Field(default=None, description="Điểm nguy cơ ngã Morse (>45: nguy cơ cao)")
    pressure_ulcer_risk_score: Optional[int] = Field(default=None, description="Điểm nguy cơ loét tì đè Braden (<=14: nguy cơ cao)")
    special_care_alerts: List[str] = Field(default_factory=list, description="Lưu ý chăm sóc đặc biệt (nhịn ăn, đệm hơi, trở mình 2h/lần)")


class CaregiverContext(BaseModel):
    """
    Ngữ cảnh Người nhà / Người chăm sóc tham gia vào quá trình điều trị người già, bệnh mạn tính.
    """
    primary_contact_name: str = Field(default="", description="Tên người nhà / người bảo trợ chính")
    relationship: str = Field(default="", description="Mối quan hệ với người bệnh (con, vợ, chồng, cháu, người chăm sóc thuê)")
    phone_number: str = Field(default="", description="Số điện thoại liên hệ khẩn cấp")
    is_legal_healthcare_proxy: bool = Field(default=True, description="Được ủy quyền ký cam kết thủ thuật/phẫu thuật")
    baseline_adl_status: str = Field(
        default="independent",
        description="Mức độ tự chủ sinh hoạt ở nhà (Katz ADL): independent (tự chủ), partially_dependent, bedridden (nằm tại giường)"
    )
    cognitive_baseline: str = Field(
        default="intact",
        description="Tình trạng nhận thức nền: intact (bình thường), mild_cognitive_impairment, dementia (sa sút trí tuệ), prone_to_delirium (dễ mê sảng)"
    )
    home_medications_bag: List[str] = Field(
        default_factory=list,
        description="Túi thuốc mang từ nhà (thuốc đông y, thực phẩm chức năng, thuốc huyết áp/tiểu đường đang dùng dở)"
    )
    goals_of_care_wishes: str = Field(
        default="full_code",
        description="Nguyện vọng điều trị của gia đình: full_code (hồi sức tích cực tối đa), dnr (không ép tim), palliative_comfort (chăm sóc giảm nhẹ)"
    )


class WardTransferEvent(BaseModel):
    """
    Sự kiện Chuyển khoa lâm sàng (Ward Transfer Event).
    """
    transfer_id: str
    encounter_id: str
    from_department: str = Field(description="Khoa chuyển đi (ví dụ: emergency, internal_medicine)")
    to_department: str = Field(description="Khoa tiếp nhận (ví dụ: surgery, internal_medicine_general, icu)")
    reason: str = Field(description="Lý do chuyển khoa (ví dụ: Thủng tạng rỗng cần mổ cấp cứu; Chăm sóc đa bệnh nền lão khoa)")
    urgency: Literal["STAT_EMERGENCY", "URGENT", "ROUTINE"] = "ROUTINE"
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    sbar: SBARSummary
    nursing_handover: NursingHandoverMAR
    caregiver: Optional[CaregiverContext] = None
    transferring_doctor_id: str = Field(default="bs_transfer")
    receiving_doctor_id: Optional[str] = None
    transferring_nurse_id: str = Field(default="dd_transfer")
    receiving_nurse_id: Optional[str] = None
    status: Literal["PROPOSED", "ACCEPTED", "COMPLETED", "REJECTED"] = "PROPOSED"


class InterDepartmentalConsult(BaseModel):
    """
    Phiếu Hội chẩn Liên khoa (Inter-Departmental Clinical Consultation).
    """
    consult_id: str
    encounter_id: str
    requesting_department: str = Field(description="Khoa yêu cầu hội chẩn")
    consulted_department: str = Field(description="Khoa được mời hội chẩn (tim mạch, ngoại, thận, dược lâm sàng...)")
    urgency: Literal["EMERGENCY_15MIN", "URGENT_2H", "ROUTINE_24H"] = "ROUTINE_24H"
    clinical_question: str = Field(description="Câu hỏi chuyên khoa cụ thể cần giải đáp")
    relevant_findings: Dict[str, Any] = Field(default_factory=dict, description="Các chỉ số sinh hiệu, CLS bất thường tóm lược")
    requesting_doctor_id: str
    requested_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    opinion_narrative: Optional[str] = Field(default=None, description="Ý kiến chuyên môn của bác sĩ hội chẩn")
    recommended_orders: List[Dict[str, Any]] = Field(default_factory=list, description="Các đề xuất y lệnh bổ sung hoặc điều chỉnh")
    consulting_doctor_id: Optional[str] = None
    answered_at: Optional[str] = None
    status: Literal["REQUESTED", "ANSWERED", "INCORPORATED"] = "REQUESTED"


class DiseaseClusterLink(BaseModel):
    """
    Mối liên kết đặc thù giữa 2 bệnh trong cụm bệnh.
    """
    source_icd10: str
    target_icd10: str
    link_type: Literal[
        "CAUSAL_PROGRESSION",     # Tiến triển bệnh căn nguyên (Đái tháo đường -> Suy thận mạn)
        "SYNERGISTIC_RISK",      # Tương tác cộng gộp nguy cơ (Tăng HA + Hút thuốc -> Bệnh mạch vành)
        "TREATMENT_CONFLICT",    # Xung đột phác đồ (COPD cấm Beta-blocker tim mạch)
        "ACUTE_EMERGENCY_PIVOT", # Bật cờ lật cấp cứu (Loét dạ dày -> Thủng tạng rỗng mổ cấp cứu)
        "GERIATRIC_TRAP"         # Bẫy lão khoa (Đau khớp + CKD + Kháng đông -> Xuất huyết + Suy thận cấp)
    ]
    clinical_rationale: str
    action_implication: str


class DiseaseCluster(BaseModel):
    """
    Cụm bệnh đặc thù liên khoa (Clinical Disease Cluster).
    """
    cluster_id: str
    display_name_vi: str
    primary_icd10_codes: List[str]
    co_morbid_icd10_codes: List[str]
    links: List[DiseaseClusterLink] = Field(default_factory=list)
    lead_department: str = Field(description="Khoa đầu mối chủ trì cụm bệnh (ví dụ: internal_medicine_general cho đa bệnh nền)")
    collaborating_departments: List[str] = Field(default_factory=list)
    key_safety_traps: List[str] = Field(default_factory=list)
    family_education_focus: List[str] = Field(default_factory=list)


class DepartmentalHub(BaseModel):
    """
    Trung tâm Chuyên khoa (Departmental Specialty Hub) trong Knowledge Graph.
    """
    department_id: str
    display_name_vi: str
    department_type: Literal["EMERGENCY", "SURGICAL", "MEDICAL_SPECIALTY", "MEDICAL_GENERAL", "ICU"]
    lead_focus: str
    priority_icd10: List[str]
    disease_clusters: List[DiseaseCluster] = Field(default_factory=list)
    common_consult_partners: List[str] = Field(default_factory=list)
    transfer_out_triggers: List[Dict[str, Any]] = Field(default_factory=list)
    nursing_core_protocols: List[str] = Field(default_factory=list)
    caregiver_guidance_templates: List[str] = Field(default_factory=list)


class DepartmentBedsideDevice(BaseModel):
    """
    Theo dõi thiết bị xâm lấn / đường truyền tại giường (Bedside Device / Invasive Line Monitoring).
    Quản lý thời gian lưu kim, nguy cơ nhiễm trùng bệnh viện (CLABSI, CAUTI) và cảnh báo rút/thay.
    """
    device_id: str
    device_type: Literal["IV_PERIPHERAL", "CVC", "FOLEY_CATHETER", "NGT", "SURGICAL_DRAIN", "ENDOTRACHEAL_TUBE"]
    site: str = Field(description="Vị trí đặt (vd: Cẳng tay trái, TM cảnh trong phải, Bàng quang)")
    gauge_or_french: Optional[str] = Field(default=None, description="Cỡ kim / Sonde (vd: 20G, 16Fr)")
    inserted_at: str = Field(description="Thời điểm đặt thiết bị (ISO format)")
    days_in_situ: int = Field(default=0, ge=0, description="Số ngày đã lưu thiết bị trên người bệnh")
    max_recommended_days: int = Field(default=3, description="Số ngày tối đa khuyến nghị lưu (vd: 3-4 ngày cho kim luồn ngoại vi 72-96h)")
    dressing_condition: Literal["CLEAN_INTACT", "SOILED", "LOOSE", "ERYTHEMA_AT_SITE"] = Field(
        default="CLEAN_INTACT", description="Tình trạng băng gạc chân kim / vị trí đặt"
    )
    patency_check: bool = Field(default=True, description="Kiểm tra thông thoáng / lưu thông tốt")
    needs_replacement_alert: bool = Field(default=False, description="Cảnh báo cần rút hoặc thay vị trí mới")
    alert_reason: Optional[str] = Field(default=None, description="Lý do cảnh báo (vd: Quá hạn 96h, đỏ đau chân kim)")


BedsideDevice = DepartmentBedsideDevice  # backward-compatible alias


class PKTailWatch(BaseModel):
    """
    Theo dõi đuôi dược động học (Pharmacokinetic Tail Watch).
    Tính toán cửa sổ đào thải (washout window) từ liều MAR cuối cùng trước khi phẫu thuật / thủ thuật xâm lấn / chụp CT cản quang.
    """
    drug_name: str
    atc_code: Optional[str] = None
    last_dose_administered_at: str = Field(description="Thời điểm dùng liều cuối cùng (ISO format)")
    half_life_hours: float = Field(description="Thời gian bán thải t1/2 (giờ)")
    washout_window_hours: float = Field(
        description="Cửa sổ đào thải an toàn cần chờ (giờ, vd: Enoxaparin 12-24h, Warfarin 120h/5 ngày, DOAC 24-48h, Metformin 48h)"
    )
    safe_procedure_time: str = Field(description="Thời điểm ước tính bắt đầu an toàn để thực hiện thủ thuật (ISO format)")
    hours_since_last_dose: float = Field(default=0.0, description="Số giờ đã trôi qua kể từ liều cuối")
    is_safe_for_procedure: bool = Field(default=False, description="Đã hết thời gian chờ an toàn chưa")
    clearance_progress_percent: float = Field(default=0.0, ge=0.0, le=100.0, description="Tiến độ đào thải thuốc (%)")
    clinical_warning: str = Field(default="", description="Cảnh báo nguy cơ xuất huyết / biến cố nếu can thiệp sớm")

