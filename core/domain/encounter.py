"""
Core Domain Models for CarePulse Encounters and Clinical Entities.
Cung cấp các thực thể miền lõi (Domain Entities) chuẩn hóa cho Bệnh nhân, Sinh hiệu,
Xét nghiệm, Chẩn đoán và Y lệnh điều trị.
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional, Union
from pydantic import AliasChoices, BaseModel, ConfigDict, Field

# Phân cấp thẩm quyền dữ kiện lâm sàng (Clinical Authority Tier)
AuthorityTier = Literal["TIER_A", "TIER_B", "TIER_C"]


class VitalSigns(BaseModel):
    """Bộ sinh hiệu chuẩn hóa của người bệnh."""
    temp: Optional[float] = Field(default=None, description="Thân nhiệt (°C)")
    hr: Optional[int] = Field(default=None, description="Nhịp tim (lần/phút)")
    sbp: Optional[int] = Field(default=None, description="Huyết áp tâm thu (mmHg)")
    dbp: Optional[int] = Field(default=None, description="Huyết áp tâm trương (mmHg)")
    rr: Optional[int] = Field(default=None, description="Nhịp thở (lần/phút)")
    spo2: Optional[int] = Field(default=None, description="Độ bão hòa oxy máu ngoại vi (%)")
    gcs: Optional[int] = Field(default=None, description="Thang điểm hôn mê Glasgow (3-15)")
    avpu: Optional[Literal["A", "V", "P", "U"]] = Field(default=None, description="Thang điểm tri giác AVPU")
    pain_score: Optional[int] = Field(default=None, description="Thang điểm đau VAS (0-10)")
    valid_time: Optional[str] = Field(default=None, description="Thời điểm đo sinh hiệu thực tế trên lâm sàng")
    recorded_time: Optional[str] = Field(default=None, description="Thời điểm ghi nhận vào hệ thống HIS/EMR")
    recorded_at: Optional[str] = Field(default=None, description="Thời điểm ghi nhận sinh hiệu (alias tương thích)")
    recorded_by: Optional[str] = Field(default=None, description="Mã điều dưỡng/bác sĩ đo")
    status: Literal["preliminary", "final", "corrected"] = Field(default="final", description="Trạng thái xác thực bản ghi")
    source_system: Optional[str] = Field(default=None, description="Nguồn dữ liệu (HIS/Monitor/Manual)")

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


class ImagingFinding(BaseModel):
    """Tổn thương hoặc sóng điện tim đã cấu trúc hóa với mã chuẩn hóa FIND_*."""
    finding_code: str = Field(description="Mã FIND_* chuẩn hóa (vd: FIND_LUNG_CONSOLIDATION_RIGHT, FIND_ECG_PROLONGED_QT)")
    modality: Literal["XRAY", "CT", "ULTRASOUND", "MRI", "ECG", "ENDOSCOPY"] = Field(description="Phương thức CĐHA / Thăm dò")
    organ_system: str = Field(description="Hệ cơ quan: RESPIRATORY, CARDIOVASCULAR, ABDOMINAL, NEURO, MUSCULOSKELETAL")
    severity: Literal["NORMAL", "MILD", "MODERATE", "SEVERE", "CRITICAL"] = Field(default="MILD")
    surgical_urgency: bool = Field(default=False, description="Dấu hiệu cấp cứu ngoại khoa (vd: Khí tự do ổ bụng, Tràn khí MP áp lực)")
    qtc_ms: Optional[int] = Field(default=None, description="Khoảng QTc điện tim (nếu là kết quả ECG)")
    authority_tier: AuthorityTier = Field(default="TIER_A", description="Nguồn dữ kiện: TIER_A (Bác sĩ/PACS), TIER_C (AI Vision/ECG)")
    supersedes_fact_id: Optional[str] = Field(default=None, description="Mã fact TIER_C bị ghi đè bởi kết quả này")
    confidence: Optional[float] = Field(default=None, description="Độ tin cậy nếu sinh từ AI Vision (0.0 - 1.0)")
    heatmap_uri: Optional[str] = Field(default=None, description="Đường dẫn bản đồ nhiệt Grad-CAM nếu có")


class PKTailEntry(BaseModel):
    """Bản ghi đuôi dược động học nồng độ thuốc trong máu (TDM / PK Tail)."""
    atc_code: str = Field(description="Mã hoạt chất ATC chuẩn hóa")
    drug_name: str = Field(description="Tên thuốc")
    last_given_at: Optional[str] = Field(default=None, description="Thời điểm liều cuối cùng theo MAR")
    effective_until: Optional[str] = Field(default=None, description="Thời điểm hết ảnh hưởng dược động học (3-5 x t1/2)")
    bleeding_or_metabolic_risk: str = Field(default="NONE", description="Nguy cơ dược lý tồn dư: BLEEDING_HIGH, HYPOGLYCEMIA, NEPHROTOXIC")
    source_order_id: Optional[str] = Field(default=None, description="Mã y lệnh gốc")


class BedsideDevice(BaseModel):
    """Thiết bị xâm lấn hoặc đường truyền theo dõi tại giường bệnh."""
    device_id: str = Field(description="Mã định danh thiết bị tại giường")
    device_type: Literal["PERIPHERAL_IV", "CENTRAL_LINE", "FOLEY_CATHETER", "VENTILATOR", "SURGICAL_DRAIN", "CHEST_TUBE"] = Field(description="Loại thiết bị")
    site: Optional[str] = Field(default=None, description="Vị trí đặt: Cẳng tay T, Tĩnh mạch cảnh P, Niệu đạo...")
    inserted_at: Optional[str] = Field(default=None, description="Thời điểm đặt thiết bị")
    vip_phlebitis_score: Optional[int] = Field(default=None, description="Thang điểm viêm tĩnh mạch VIP (0-5) cho đường truyền ngoại vi")
    active_infusion: Optional[str] = Field(default=None, description="Dung dịch/thuốc đang truyền qua đường này")
    urine_output_ml_per_hr: Optional[float] = Field(default=None, description="Lượng nước tiểu ml/giờ nếu là Sonde Foley")


class LabValue(BaseModel):
    """Kết quả xét nghiệm cận lâm sàng có mã danh mục (Huyết học, Sinh hóa, Nước tiểu, Dịch cơ thể)."""
    code: str = Field(description="Mã LOINC hoặc mã nội bộ")
    name: str = Field(description="Tên xét nghiệm (vd: CRP, WBC, eGFR, UPCR, Ceton niệu)")
    value: Optional[float] = Field(default=None, description="Giá trị định lượng chuẩn SI (nếu có)")
    raw_value: Optional[float] = Field(default=None, description="Giá trị gốc từ máy xét nghiệm trước khi quy đổi SI")
    text_value: Optional[str] = Field(default=None, description="Kết quả định tính hoặc bán định lượng (vd: 3+, Dương tính, Song cầu Gram dương)")
    unit: str = Field(default="", description="Đơn vị đo chuẩn SI")
    raw_unit: Optional[str] = Field(default=None, description="Đơn vị gốc từ máy xét nghiệm")
    reference_range: Optional[str] = Field(default=None, description="Khoảng tham chiếu")
    flag: Optional[Literal["normal", "high", "low", "critical"]] = Field(default="normal")
    modality: Literal["blood_lab", "urine_lab", "fluid_lab", "microbiology"] = Field(default="blood_lab", description="Phân hệ cận lâm sàng")
    specimen: Optional[str] = Field(default=None, description="Loại bệnh phẩm: Máu tĩnh mạch, Nước tiểu, Đờm, Dịch màng phổi...")
    valid_time: Optional[str] = Field(default=None, description="Thời điểm lấy mẫu bệnh phẩm thực tế")
    recorded_time: Optional[str] = Field(default=None, description="Thời điểm LIS trả kết quả vào hệ thống")
    recorded_at: Optional[str] = Field(default=None, description="Thời điểm trả kết quả xét nghiệm (alias tương thích)")
    request_id: Optional[str] = Field(default=None, description="Liên kết tới mã phiếu chỉ định")
    status: Literal["preliminary", "final", "corrected"] = Field(default="final", description="Trạng thái kết quả xét nghiệm")
    source_system: Optional[str] = Field(default="LIS", description="Hệ thống nguồn trả kết quả")
    authority_tier: AuthorityTier = Field(default="TIER_A", description="Mức độ thẩm quyền dữ kiện: TIER_A, TIER_B, TIER_C")
    supersedes_fact_id: Optional[str] = Field(default=None, description="Mã fact_id bị thay thế/ghi đè bởi kết quả này")


class ServiceRequest(BaseModel):
    """Phiếu chỉ định cận lâm sàng (Physician ServiceRequest / CPOE) của bác sĩ."""
    request_id: str = Field(description="Mã phiếu chỉ định (vd: req-0042-cxr-01)")
    encounter_id: str = Field(description="Mã đợt khám")
    service_code: str = Field(description="Mã dịch vụ kỹ thuật hoặc LOINC")
    service_name: str = Field(description="Tên kỹ thuật chỉ định (vd: X-quang ngực thẳng, Cấy máu 2 vị trí)")
    modality: Literal["blood_lab", "urine_lab", "fluid_lab", "microbiology", "imaging", "functional"] = Field(default="blood_lab")
    category: Optional[str] = Field(default=None, description="Phân loại chỉ định")
    priority: Literal["STAT", "URGENT", "ROUTINE"] = Field(default="ROUTINE", description="Mức độ khẩn")
    specimen_source: Optional[str] = Field(default=None, description="Bệnh phẩm lấy mẫu")
    clinical_indication: Optional[str] = Field(default=None, description="Lý do chỉ định lâm sàng")
    ordered_by: Optional[str] = Field(default=None, description="Bác sĩ ra chỉ định")
    ordered_at: Optional[str] = Field(default=None, description="Thời gian chỉ định")
    status: Literal["ORDERED", "COLLECTED", "PROCESSING", "REPORTED", "CANCELLED"] = Field(default="ORDERED")


class DiagnosticReport(BaseModel):
    """Báo cáo kết quả chẩn đoán hình ảnh, thăm dò chức năng hoặc giải phẫu bệnh."""
    report_id: str = Field(description="Mã báo cáo kết quả (vd: rep-0042-cxr-01)")
    encounter_id: str = Field(description="Mã đợt khám")
    request_id: Optional[str] = Field(default=None, description="Liên kết tới mã chỉ định ban đầu")
    modality: Literal["imaging", "functional", "microbiology", "fluid_lab"] = Field(default="imaging")
    report_title: str = Field(description="Tiêu đề kết quả (vd: Kết quả X-quang ngực thẳng, Báo cáo ECG 12 cần)")
    technique: Optional[str] = Field(default=None, description="Kỹ thuật thực hiện")
    findings: str = Field(description="Mô tả chi tiết tổn thương hoặc sóng điện tim")
    impression: str = Field(description="Kết luận chẩn đoán hình ảnh / thăm dò")
    recommendation: Optional[str] = Field(default=None, description="Đề nghị chuyên môn kèm theo")
    performer_name: Optional[str] = Field(default=None, description="Bác sĩ chuyên khoa thực hiện và ký duyệt")
    reported_at: Optional[str] = Field(default=None, description="Thời gian trả kết quả")
    structured_findings: List[ImagingFinding] = Field(default_factory=list, description="Danh sách các tổn thương / sóng đã cấu trúc hóa FIND_*")
    authority_tier: AuthorityTier = Field(default="TIER_A", description="Mức thẩm quyền của báo cáo: TIER_A (Bác sĩ/PACS), TIER_C (AI Vision/ECG)")
    data_json: Optional[Dict[str, Any]] = Field(default=None, description="Dữ liệu cấu trúc mở rộng")

    def get_image_urls(self) -> List[str]:
        """Trích xuất danh sách link ảnh/DICOM key frames từ data_json."""
        if self.data_json and isinstance(self.data_json.get("image_urls"), list):
            return self.data_json["image_urls"]
        return []

    def get_dicom_uid(self) -> Optional[str]:
        """Lấy mã định danh DICOM Study UID từ PACS."""
        if self.data_json:
            return self.data_json.get("dicom_study_uid") or self.data_json.get("study_uid")
        return None

    def get_structured_metrics(self) -> Dict[str, Any]:
        """Trích xuất các chỉ số đo đạc cấu trúc (vd: EF tim, kích thước sỏi, BI-RADS)."""
        if self.data_json and isinstance(self.data_json.get("structured_metrics"), dict):
            return self.data_json["structured_metrics"]
        return {}


class MicrobiologyAST(BaseModel):
    """Chi tiết kết quả kháng sinh đồ vi sinh (Antimicrobial Susceptibility Testing - AST)."""
    organism_name: str = Field(description="Vi khuẩn phân lập (vd: Streptococcus pneumoniae)")
    specimen: str = Field(description="Mẫu bệnh phẩm: Đờm, Máu, Nước tiểu, Dịch màng phổi...")
    colony_count: Optional[str] = Field(default=None, description="Số lượng khuẩn lạc (vd: > 10^5 CFU/mL)")
    antibiotic_name: str = Field(description="Kháng sinh thử nghiệm (vd: Ceftriaxone, Levofloxacin)")
    mic_value: Optional[float] = Field(default=None, description="Nồng độ ức chế tối thiểu MIC (mg/L)")
    mic_unit: str = Field(default="mg/L", description="Đơn vị nồng độ MIC")
    interpretation: Literal["S", "I", "R"] = Field(default="S", description="S: Nhạy cảm, I: Trung gian, R: Đề kháng")
    guideline_standard: str = Field(default="CLSI M100", description="Chuẩn đánh giá (CLSI M100 / EUCAST)")


class ClinicalDiagnosis(BaseModel):
    """Chẩn đoán lâm sàng gắn mã ICD-10 và nguồn y văn."""
    icd10: str = Field(description="Mã ICD-10 chuẩn (vd: J18.9)")
    title: str = Field(description="Tên bệnh lý theo danh mục Bộ Y Tế")
    is_primary: bool = Field(default=False, description="Chẩn đoán chính hay phân biệt")
    certainty: Literal["WORKING", "CONFIRMED", "RULED_OUT", "PIVOTED"] = Field(
        default="WORKING", description="Trạng thái xác thực của chẩn đoán (WORKING, CONFIRMED, RULED_OUT, PIVOTED)"
    )
    probability: float = Field(default=0.0, description="Độ tin cậy gợi ý từ AI (0.0 - 1.0)")
    supporting_fact_ids: List[str] = Field(default_factory=list, description="Danh sách fact_id chứng minh cho chẩn đoán")
    source_id: Optional[str] = Field(default=None, description="Trích dẫn guideline trong knowledge/")


class StructuredDiagnosis(BaseModel):
    """Chẩn đoán 4 thành phần chuẩn lâm sàng (0% xác suất thô chưa hiệu chuẩn)."""
    primary_condition: Dict[str, Any] = Field(default_factory=dict)
    severity_and_staging: str = ""
    acute_complications: List[str] = Field(default_factory=list)
    comorbidities_and_vn_epidemiology: Dict[str, Any] = Field(default_factory=dict)
    differential_board: Dict[str, List[Dict[str, Any]]] = Field(default_factory=dict)
    hide_uncalibrated_probability: bool = True


# Type alias cho tính tương thích hợp đồng
Diagnosis = ClinicalDiagnosis
DiagnosisEntry = ClinicalDiagnosis


class ClinicalOrder(BaseModel):
    """Y lệnh điều trị được kê (MedicationOrder / ClinicalOrder)."""
    id: Optional[str] = None
    order_id: Optional[str] = None
    order_type: Literal["medication", "nursing", "diet", "lab", "imaging"] = "medication"
    item_name: str = Field(description="Tên thuốc hoặc thủ thuật")
    atc_code: Optional[str] = Field(default=None, description="Mã hoạt chất ATC chuẩn hóa")
    dose: Optional[str] = None
    route: Optional[str] = None
    frequency: Optional[str] = None
    instructions: Optional[str] = None
    prescribed_by: Optional[str] = None
    intent: Literal["EMPIRICAL", "TARGETED", "RESCUE", "PROPHYLAXIS"] = Field(
        default="EMPIRICAL", description="Ý đồ điều trị: EMPIRICAL, TARGETED, RESCUE, PROPHYLAXIS"
    )
    supporting_fact_ids: List[str] = Field(default_factory=list, description="Danh sách fact_id làm căn cứ kê y lệnh")
    supersedes_order_id: Optional[str] = Field(default=None, description="Mã y lệnh cũ bị thay thế bởi y lệnh này")
    valid_time: Optional[str] = Field(default=None, description="Thời điểm y lệnh có hiệu lực")
    recorded_time: Optional[str] = Field(default=None, description="Thời điểm bác sĩ ký y lệnh")
    status: Literal["draft", "active", "on_hold", "discontinued", "completed"] = "draft"
    is_verified: bool = False

    def model_post_init(self, __context: Any) -> None:
        if self.id and not self.order_id:
            self.order_id = self.id
        elif self.order_id and not self.id:
            self.id = self.order_id


class MedicationAdministration(BaseModel):
    """Bản ghi thực hiện thuốc thực tế tại giường của điều dưỡng (MAR - tách biệt với y lệnh kê)."""
    administration_id: str = Field(description="Mã lần thực hiện thuốc (MAR ID)")
    order_id: Optional[str] = Field(default=None, description="Liên kết tới mã y lệnh gốc")
    item_name: str = Field(description="Tên thuốc đã dùng")
    atc_code: Optional[str] = Field(default=None, description="Mã ATC hoạt chất")
    dose_given: Optional[str] = Field(default=None, description="Liều thực tế đã đưa vào cơ thể")
    route: Optional[str] = Field(default=None, description="Đường dùng thực tế (IV, PO, SC...)")
    status: Literal["completed", "held", "refused", "not_done"] = Field(default="completed")
    valid_time: Optional[str] = Field(default=None, description="Thời điểm thực tế đưa thuốc vào bệnh nhân")
    recorded_time: Optional[str] = Field(default=None, description="Thời điểm điều dưỡng ký xác nhận trên MAR")
    administered_by: Optional[str] = Field(default=None, description="Mã điều dưỡng thực hiện")
    reason_not_given: Optional[str] = Field(default=None, description="Lý do hoãn/không dùng thuốc nếu có")


class FiveRightsChecklist(BaseModel):
    """Bảng kiểm 5 Đúng trong thực hiện thuốc (JCI IPSG 1)."""
    right_patient: bool = Field(default=False, description="Đúng người bệnh (họ tên, ngày sinh, số giường)")
    right_drug: bool = Field(default=False, description="Đúng thuốc (đúng tên biệt dược/hoạt chất)")
    right_dose: bool = Field(default=False, description="Đúng liều lượng")
    right_route: bool = Field(default=False, description="Đúng đường dùng (IV, PO, SC...)")
    right_time: bool = Field(default=False, description="Đúng thời điểm dùng thuốc")
    second_nurse_id: Optional[str] = Field(default=None, description="Mã điều dưỡng thứ 2 cùng ký đối kiểm độc lập (High-Alert / JCI IPSG 3)")
    verified_at: Optional[str] = Field(default=None, description="Thời điểm hoàn tất kiểm tra 5 Đúng")


class NursingTask(BaseModel):
    """Nhiệm vụ thực hiện điều dưỡng 24 giờ (MAR / Theo dõi / Rút máu / Chăm sóc thiết bị)."""
    task_id: str = Field(description="Mã định danh nhiệm vụ (vd: task-med-0800-01)")
    encounter_id: str = Field(description="Mã đợt khám")
    order_id: Optional[str] = Field(default=None, description="Mã y lệnh gốc nếu nhiệm vụ sinh từ y lệnh thuốc")
    task_type: Literal[
        "MEDICATION_ADMINISTRATION",
        "VITAL_SIGNS_MONITORING",
        "BLOOD_DRAW_LAB",
        "BEDSIDE_DEVICE_CARE",
        "CARE_PLAN_INTERVENTION"
    ] = Field(default="MEDICATION_ADMINISTRATION", description="Phân loại nhiệm vụ điều dưỡng")
    title: str = Field(description="Tiêu đề nhiệm vụ (vd: Tiêm Ceftriaxone 1g IV, Đo SpO2 & Huyết áp)")
    description: str = Field(default="", description="Chi tiết thực hiện và lưu ý lâm sàng")
    scheduled_time: str = Field(description="Mốc giờ thực hiện trong ngày (vd: 06:00, 08:00, 12:00, 16:00, 18:00, 20:00, 00:00, STAT)")
    status: Literal["PENDING", "COMPLETED", "HELD", "CANCELLED"] = Field(default="PENDING", description="Trạng thái thực hiện")
    requires_double_check: bool = Field(default=False, description="Yêu cầu 2 điều dưỡng đối kiểm độc lập (High-Alert: Warfarin, Vancomycin, Insulin, PCA Morphine)")
    double_check_nurse_id: Optional[str] = Field(default=None, description="Điều dưỡng thứ hai ký chứng kiến")
    executed_by: Optional[str] = Field(default=None, description="Điều dưỡng trực tiếp thực hiện")
    executed_at: Optional[str] = Field(default=None, description="Thời điểm hoàn tất nhiệm vụ")
    five_rights: Optional[FiveRightsChecklist] = Field(default=None, description="Bảng kiểm 5 Đúng khi thực hiện thuốc")
    lock_reason: Optional[str] = Field(default=None, description="Lý do khóa nhiệm vụ (vd: Chờ Bác sĩ & Dược sĩ ký duyệt GATE_4)")
    diff_badge: Optional[Literal["NEW", "MODIFIED", "STOPPED"]] = Field(
        default=None, description="Huy hiệu biến thiên MAR: NEW, MODIFIED, STOPPED"
    )
    cancel_reason: Optional[str] = Field(
        default=None, description="Lý do hủy nhiệm vụ (vd: Bác sĩ ngừng y lệnh)"
    )
    held_reason: Optional[str] = Field(
        default=None, description="Lý do hoãn liều tại giường (vd: BN nôn không uống được)"
    )
    regulatory_citations: List[str] = Field(
        default_factory=list,
        description="Quy chuẩn pháp quy & an toàn người bệnh (vd: TT-31-2021-BYT, JCI-IPSG-1, JCI-IPSG-3, QD-5631-BYT)",
    )
    ysite_alert: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Cảnh báo tương kỵ Y-Site phân tầng theo tuổi (Chặn cứng sơ sinh <=28 ngày vs Nhắc xả dây NaCl 0.9% người lớn)",
    )
    soft_blood_culture_reminder: Optional[str] = Field(
        default=None,
        description="Nhắc mềm lấy mẫu cấy máu trước kháng sinh (< 45 phút, không khóa nút tiêm)",
    )


class PriorTreatmentFailure(BaseModel):
    """Biến đầu vào tại T_0: Thất bại điều trị bảo tồn tuyến trước / ngoại trú."""
    has_prior_failure: bool = Field(default=False, description="Đã điều trị tuyến trước/ngoại trú nhưng thất bại")
    outpatient_facility: Optional[str] = Field(default=None, description="Cơ sở y tế tuyến trước hoặc phòng khám")
    failed_drugs: List[str] = Field(default_factory=list, description="Danh sách thuốc đã dùng không đáp ứng")
    duration_days: Optional[int] = Field(default=None, description="Số ngày đã dùng phác đồ cũ")
    failure_manifestation: Literal["fever_persistent", "dyspnea_worsening", "adverse_reaction", "none"] = Field(
        default="none", description="Biểu hiện thất bại lâm sàng"
    )


class RegimenOption(BaseModel):
    """Phương án phác đồ đa lựa chọn (2-3 options) để Bác sĩ chủ động chọn và hiệu chỉnh."""
    option_id: str = Field(description="Mã phương án: OPTION_1, OPTION_2, OPTION_3")
    strategy_label: str = Field(description="Tên chiến lược: Đầu tay Chuẩn BYT | Bảo tồn Thận & Tiêu hóa | Đường uống Ngoại trú")
    recommended_orders: List[Dict[str, Any]] = Field(default_factory=list)
    wisca_coverage_range: Optional[List[float]] = Field(default=None)
    safety_tier: Literal["TIER_1_SAFE", "TIER_2_MONITOR", "TIER_3_RESTRICTED"] = "TIER_1_SAFE"
    clinical_rationale: str = ""
    guideline_source_id: str = "src-by-cap-2020"
    why_choose_this: List[str] = Field(default_factory=list)
    trade_offs_and_risks: List[str] = Field(default_factory=list)


class Encounter(BaseModel):
    """Hồ sơ đợt khám (Ngoại trú trong ngày hoặc Nội trú qua đêm theo dõi liên tục) của bệnh nhân."""
    encounter_id: str
    patient_id: str
    patient_name: str
    age: int
    gender: Literal["male", "female", "other"] = "male"
    encounter_type: Literal["inpatient", "outpatient", "emergency"] = Field(
        default="inpatient",
        description="Phân định ranh giới: inpatient/emergency (nằm lại qua đêm theo dõi liên tục) vs outpatient (khám trong ngày rồi về)"
    )
    weight_kg: Optional[float] = Field(default=None, description="Cân nặng người bệnh (kg)")
    height_cm: Optional[float] = Field(default=None, description="Chiều cao người bệnh (cm)")
    is_pregnant: bool = Field(default=False, description="Tình trạng mang thai của người bệnh")
    gestational_weeks: Optional[int] = Field(default=None, description="Tuổi thai theo tuần nếu đang mang thai (Sản khoa)")
    trimester: Optional[int] = Field(default=None, description="Tam cá nguyệt nếu đang mang thai (1, 2, 3)")
    is_lactating: bool = Field(default=False, description="Tình trạng đang cho con bú")
    ward_id: Optional[str] = Field(default=None, description="Mã khoa phòng điều trị")
    bed_number: Optional[str] = Field(default=None, description="Số giường bệnh")
    department_id: str = Field(default="internal_medicine_general", description="Mã chuyên khoa: internal_medicine_general, pediatrics, obgyn, icu, surgery, cardiology, emergency")
    tenant_id: str = Field(default="default_hospital", description="Mã bệnh viện / cơ sở y tế")
    allergy_status: Literal["unknown", "none_confirmed", "present"] = Field(
        default="unknown",
        description="Trạng thái khai thác dị ứng 3 trạng thái: unknown (chưa hỏi) != none_confirmed (đã xác nhận không dị ứng) != present"
    )
    medication_history_status: Literal["unknown", "none_confirmed", "present"] = Field(
        default="unknown",
        description="Trạng thái khai thác thuốc đang dùng 3 trạng thái: unknown != none_confirmed != present"
    )
    prior_treatment_failure: Optional[PriorTreatmentFailure] = Field(
        default=None,
        description="Dữ kiện thất bại điều trị bảo tồn tuyến trước/ngoại trú lúc T_0"
    )
    comorbidities: List[str] = Field(default_factory=list, description="Tiền sử bệnh đồng mắc (mã ICD-10 hoặc chuỗi)")
    allergy_details: List[Dict[str, Any]] = Field(default_factory=list, description="Chi tiết tiền sử dị ứng và mức độ phản ứng")
    genetic_traits: Dict[str, Any] = Field(default_factory=dict, description="Đặc tính di truyền dược lý (G6PD, CYP2C19, HLA-B*1502)")
    chief_complaint: str = ""
    symptoms: List[str] = Field(default_factory=list)
    vitals: Dict[str, Any] = Field(default_factory=dict)
    vitals_history: List[VitalSigns] = Field(default_factory=list, description="Chuỗi thời gian sinh hiệu nhiều thời điểm")
    active_medications: List[str] = Field(default_factory=list)
    allergies: List[str] = Field(default_factory=list)
    lab_results: Dict[str, Any] = Field(default_factory=dict, validation_alias=AliasChoices("lab_results", "labs"))
    previous_labs: Dict[str, Any] = Field(default_factory=dict, description="Kết quả xét nghiệm lần trước để theo dõi biến thiên Delta Lab")
    primary_diagnosis: Optional[ClinicalDiagnosis] = None
    differential_diagnoses: List[ClinicalDiagnosis] = Field(default_factory=list)
    orders: List[ClinicalOrder] = Field(default_factory=list)
    medication_administrations: List[MedicationAdministration] = Field(default_factory=list, description="Lịch sử thực hiện thuốc thực tế (MAR)")
    nursing_tasks: List[NursingTask] = Field(default_factory=list, description="Danh sách nhiệm vụ điều dưỡng 24 giờ")
    service_requests: List[ServiceRequest] = Field(default_factory=list, description="Danh sách phiếu chỉ định cận lâm sàng của bác sĩ")
    diagnostic_reports: List[DiagnosticReport] = Field(default_factory=list, description="Báo cáo kết quả CĐHA, thăm dò chức năng, vi sinh")
    microbiology_ast: List[MicrobiologyAST] = Field(default_factory=list, description="Chi tiết kháng sinh đồ vi sinh")
    persistent_clusters: List[str] = Field(default_factory=list, description="Cụm hội chứng kéo dài qua các đợt khám (vd: HEART_FAILURE_CKD, COPD_METABOLIC)")
    pk_tail_watch: Optional[Union[Dict[str, Any], PKTailEntry, List[Any]]] = Field(default=None, description="Giám sát dược động học nồng độ thuốc trong máu (TDM / PKTailWatch) từ nguồn LIS/HIS")
    bedside_devices: List[Union[Dict[str, Any], BedsideDevice]] = Field(default_factory=list, description="Theo dõi thiết bị xâm lấn / đường truyền tại giường từ nguồn FHIR DeviceMetric")
    stage: str = "intake"
    treatment_day: int = 1
    version: int = Field(default=1, ge=1, description="Optimistic Locking version chống xung đột 409")
    metadata: Dict[str, Any] = Field(default_factory=dict)

    @property
    def is_inpatient(self) -> bool:
        """Bệnh nhân nằm lại bệnh viện qua đêm để theo dõi liên tục (Nội trú / Cấp cứu) hay khám trong ngày về (Ngoại trú)."""
        return self.encounter_type in ("inpatient", "emergency")

    @property
    def id(self) -> str:
        """Alias cho encounter_id để tương thích các adapter và giao diện."""
        return self.encounter_id

    @property
    def bmi(self) -> Optional[float]:
        """Tính chỉ số khối cơ thể (BMI = kg / m^2)."""
        if self.weight_kg and self.height_cm and self.height_cm > 0:
            h_m = self.height_cm / 100.0
            return round(self.weight_kg / (h_m * h_m), 1)
        return None

    @property
    def bsa(self) -> Optional[float]:
        """Tính diện tích da cơ thể (BSA m^2) theo công thức Du Bois cho Nhi khoa / Dược lý."""
        if self.weight_kg and self.height_cm and self.weight_kg > 0 and self.height_cm > 0:
            return round(0.007184 * (self.height_cm ** 0.725) * (self.weight_kg ** 0.425), 2)
        return None

    def to_dict(self) -> Dict[str, Any]:
        return self.model_dump()

    def get_imaging_reports(self) -> List[DiagnosticReport]:
        """Lọc các báo cáo Chẩn đoán hình ảnh (X-quang, Siêu âm, CT, MRI)."""
        return [r for r in self.diagnostic_reports if r.modality == "imaging"]

    def get_functional_reports(self) -> List[DiagnosticReport]:
        """Lọc các báo cáo Thăm dò chức năng (Điện tim ECG, Hô hấp ký, Nội soi)."""
        return [r for r in self.diagnostic_reports if r.modality == "functional"]

    @property
    def labs(self) -> Dict[str, Any]:
        """Alias cho lab_results để tương thích ngược thuận tiện."""
        return self.lab_results

    def get_microbiology_reports(self) -> List[DiagnosticReport]:
        """Lọc các báo cáo Vi sinh (Soi nhuộm, Nuôi cấy)."""
        return [r for r in self.diagnostic_reports if r.modality == "microbiology"]

    def get_urinalysis_labs(self) -> Dict[str, Any]:
        """Trích xuất các xét nghiệm nước tiểu (tổng phân tích 10 thông số, UPCR)."""
        res = {}
        for k, v in self.lab_results.items():
            if isinstance(v, dict) and v.get("modality") == "urine_lab":
                res[k] = v
            elif k.lower() in ("upcr", "urine_protein", "urine_leukocytes", "urine_nitrite", "urine_ketones", "urine_glucose"):
                res[k] = v
        return res

    def get_blood_labs(self) -> Dict[str, Any]:
        """Trích xuất các xét nghiệm máu (Huyết học, Sinh hóa, Khí máu, Dấu ấn sinh học)."""
        res = {}
        urine_keys = {"upcr", "urine_protein", "urine_leukocytes", "urine_nitrite", "urine_ketones", "urine_glucose"}
        for k, v in self.lab_results.items():
            if isinstance(v, dict):
                if v.get("modality") in ("blood_lab", "fluid_lab") or v.get("modality") is None:
                    res[k] = v
            elif k.lower() not in urine_keys:
                res[k] = v
        return res

    def to_snapshot(self) -> ClinicalSnapshot:
        """Tạo bản chụp trạng thái lâm sàng bất biến (Frozen Read-Model)."""
        from datetime import datetime, timezone
        return ClinicalSnapshot(
            encounter_id=self.encounter_id,
            patient_id=self.patient_id,
            patient_name=self.patient_name,
            age=self.age,
            gender=self.gender,
            timestamp=datetime.now(timezone.utc).isoformat(),
            vitals=self.vitals.to_dict() if hasattr(self.vitals, "to_dict") else dict(self.vitals or {}),
            labs=dict(self.lab_results or {}),
            symptoms=list(self.symptoms or []),
            active_medications=list(self.active_medications or []),
            allergies=list(self.allergies or []),
            comorbidities=list(self.comorbidities or []),
            primary_diagnosis=self.primary_diagnosis,
            differential_diagnoses=list(self.differential_diagnoses or []),
            orders=list(self.orders or []),
            is_pregnant=self.is_pregnant,
            is_lactating=self.is_lactating,
            trimester=self.trimester,
            current_department=getattr(self, "current_department", "internal_medicine"),
            current_stage=getattr(self, "current_stage", "ADMISSION"),
        )


class ClinicalSnapshot(BaseModel):
    """
    Bản chụp trạng thái lâm sàng bất biến (Immutable Frozen Read-Model).
    Đảm bảo tính toàn vẹn ngữ cảnh khi truyền qua các Clinical Agents và Pipeline,
    ngăn ngừa race condition và side-effects không mong muốn.
    """
    model_config = ConfigDict(frozen=True)

    encounter_id: str
    patient_id: str
    patient_name: str = ""
    age: int = 0
    gender: str = "male"
    timestamp: str = ""
    vitals: Dict[str, Any] = Field(default_factory=dict)
    labs: Dict[str, Any] = Field(default_factory=dict)
    symptoms: List[str] = Field(default_factory=list)
    active_medications: List[str] = Field(default_factory=list)
    allergies: List[str] = Field(default_factory=list)
    comorbidities: List[str] = Field(default_factory=list)
    primary_diagnosis: Optional[ClinicalDiagnosis] = None
    differential_diagnoses: List[ClinicalDiagnosis] = Field(default_factory=list)
    orders: List[ClinicalOrder] = Field(default_factory=list)
    is_pregnant: bool = False
    is_lactating: bool = False
    trimester: Optional[int] = None
    current_department: str = "internal_medicine"
    current_stage: str = "ADMISSION"

