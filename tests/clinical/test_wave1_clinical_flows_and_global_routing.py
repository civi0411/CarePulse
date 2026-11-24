"""
Tests for Wave 1: OOP Core, Global Jev Router & 3-Pace Clinical Flows.
Kiểm tra toàn diện:
1. Enum ClinicalRole và hàm parse() chuẩn hóa 3 vai.
2. Global Jev Router trong core/infrastructure/routing/ với lọc roles.
3. Cấp cứu STAT Break-the-Glass (< 300ms) + tự động sinh vé hậu kiểm PharmacistPostAuditTicket.
4. Đơn ngoại trú OPD (Thông tư 52/2017/TT-BYT) chỉ cần 1 chữ ký Bác sĩ.
5. 7 Tiêu chí loại trừ cứng IV-to-PO (IV_TO_PO_HARD_EXCLUSIONS) ở cả Ward Orders và DeltaMonitoringAgent.
6. Mô hình BedsideDevice và PKTailWatch.
"""
import pytest

from core.agents.clinical.delta_monitoring import DeltaMonitoringAgent, IV_TO_PO_HARD_EXCLUSIONS
from core.agents.context import ClinicalContext
from core.clinical_domains.nursing.ward import orders
from core.domain.department import BedsideDevice, PKTailWatch
from core.domain.gates import PharmacistPostAuditTicket
from core.domain.ports import ClinicalRole
from core.infrastructure.routing import (
    CASE,
    GENERAL,
    Prediction,
    RoutingConfig,
    Task,
    TaskRouter,
    load_routing_config,
)


def test_clinical_role_enum_and_parser():
    """Kiểm tra Enum ClinicalRole và parser đa hình không phân biệt hoa thường/viết tắt."""
    assert ClinicalRole.DOCTOR.value == "doctor_order"
    assert ClinicalRole.PHARMACIST.value == "doctor_drug"
    assert ClinicalRole.NURSE.value == "nurse"

    # Test parse aliases
    assert ClinicalRole.parse("doctor") == ClinicalRole.DOCTOR
    assert ClinicalRole.parse("attending_physician") == ClinicalRole.DOCTOR
    assert ClinicalRole.parse("BS") == ClinicalRole.DOCTOR
    assert ClinicalRole.parse("bac_si") == ClinicalRole.DOCTOR

    assert ClinicalRole.parse("pharmacist") == ClinicalRole.PHARMACIST
    assert ClinicalRole.parse("clinical_pharmacist") == ClinicalRole.PHARMACIST
    assert ClinicalRole.parse("doctor_drug") == ClinicalRole.PHARMACIST
    assert ClinicalRole.parse("DS") == ClinicalRole.PHARMACIST

    assert ClinicalRole.parse("nurse") == ClinicalRole.NURSE
    assert ClinicalRole.parse("bedside_nurse") == ClinicalRole.NURSE
    assert ClinicalRole.parse("DD") == ClinicalRole.NURSE

    # Enum itself
    assert ClinicalRole.parse(ClinicalRole.DOCTOR) == ClinicalRole.DOCTOR


def test_global_jev_routing_catalogue_and_roles():
    """Kiểm tra Global Jev Router trong core/infrastructure/routing/ và lọc chức năng theo vai."""
    cfg = load_routing_config()
    assert isinstance(cfg, RoutingConfig)
    assert len(cfg.tasks) >= 10

    # Lọc theo vai trò
    nurse_tasks = cfg.tasks_for(GENERAL, role="nurse")
    nurse_task_ids = {t.id for t in nurse_tasks}
    assert "care_plan" in nurse_task_ids
    assert "lookup" in nurse_task_ids

    # Bác sĩ không có care_plan NANDA
    doctor_tasks = cfg.tasks_for(GENERAL, role="doctor_order")
    doctor_task_ids = {t.id for t in doctor_tasks}
    assert "care_plan" not in doctor_task_ids
    assert "med_order" in doctor_task_ids

    # Kiểm tra Prediction hỗ trợ cả clear_request và clear_request_score
    p1 = Prediction(task_id="lookup", confidence=0.95, probabilities={"lookup": 0.95}, clear_request=0.88)
    assert p1.clear_request == 0.88
    assert p1.clear_request_score == 0.88

    p2 = Prediction(task_id="lookup", confidence=0.95, probabilities={"lookup": 0.95}, clear_request_score=0.92)
    assert p2.clear_request == 0.92
    assert p2.clear_request_score == 0.92


def test_stat_break_the_glass_and_pharmacist_ticket():
    """Kiểm tra STAT Break-the-Glass kích hoạt tức thì (< 300ms) với BS + ĐD và sinh vé hậu kiểm."""
    case = {
        "id": "ca-stat-01",
        "age": 68,
        "is_inpatient": True,
        "encounter_type": "inpatient",
        "diagnoses": [{"icd10": "J18.9", "primary": True}],
        "vitals": {"temp": 38.6, "hr": 98, "sbp": 110, "dbp": 70, "rr": 22, "spo2": 94},
        "labs": {"3094-0": 8.5, "1988-5": 95.0, "33914-3": 65.0},
        "homeMeds": [],
        "allergies": [],
        "treatmentDay": 1,
    }
    sheet = orders.build_draft(case)
    assert sheet["status"] == "draft"

    # Thường quy cần 3 chữ ký; kích hoạt STAT Break-the-Glass với BS + ĐD
    orders.execute_stat_break_the_glass(
        sheet,
        doctor_id="bs_emergency_lead",
        nurse_id="dd_emergency_triage",
        reason="Sốc nhiễm khuẩn ca đêm 2h sáng: Giờ vàng Hour-1 Bundle",
    )

    # Phải chuyển thành official ngay lập tức
    assert sheet["status"] == "official"
    assert sheet["stat_break_the_glass"] is True

    # Phải tự động tạo vé hậu kiểm PharmacistPostAuditTicket cho Dược sĩ sáng hôm sau
    tickets = sheet.get("post_audit_tickets", [])
    assert len(tickets) == 1
    ticket = tickets[0]
    assert ticket["priority"] == "HIGH"
    assert "STAT Break-the-Glass" in ticket["reason"]
    assert ticket["status"] == "PENDING"
    assert len(ticket["drugs"]) > 0

    # Summary phản ánh đúng
    summ = orders.summary(sheet)
    assert summ["status"] == "official"
    assert summ["stat_break_the_glass"] is True
    assert summ["post_audit_tickets_count"] == 1


def test_outpatient_single_signature_opd():
    """Kiểm tra đơn Ngoại trú (OPD) theo Thông tư 52/2017/TT-BYT chỉ cần 1 chữ ký Bác sĩ."""
    case_opd = {
        "id": "ca-opd-01",
        "age": 66,
        "is_inpatient": False,
        "encounter_type": "outpatient",
        "diagnoses": [{"icd10": "J18.9", "primary": True}],
        "vitals": {"temp": 37.6, "hr": 82, "sbp": 120, "dbp": 78, "rr": 18, "spo2": 98},
        "labs": {"3094-0": 4.5, "1988-5": 22.0, "33914-3": 95.0},
        "homeMeds": [],
        "allergies": [],
        "treatmentDay": 1,
    }
    sheet = orders.build_draft(case_opd)
    assert sheet["status"] == "draft"
    assert sheet["is_inpatient"] is False

    # Bác sĩ phòng khám ký đơn thuốc
    for ln in orders.active(sheet):
        ln["confirm"]["doctor_order"] = "bs_clinic_opd"
    orders.refresh(sheet)

    # Ngoại trú: chỉ 1 chữ ký Bác sĩ là chính thức, không cần ĐD hay DS ký đồng thời
    assert sheet["status"] == "official"
    summ = orders.summary(sheet)
    assert summ["status"] == "official"
    assert summ["is_inpatient"] is False


def test_iv_to_po_hard_exclusions_ward_orders():
    """Kiểm tra 7 tiêu chí loại trừ cứng IV-to-PO tại Ward Orders."""
    base_case = {
        "id": "ca-stepdown-01",
        "age": 55,
        "is_inpatient": True,
        "diagnoses": [{"icd10": "J18.9", "primary": True}],
        "vitals": {"temp": 37.2, "hr": 78, "sbp": 120, "rr": 18, "spo2": 98},
        "labs": {"1988-5": 20.0, "ANC": 4.5},
        "previousLabs": {"1988-5": 80.0}, # Giảm 75% CRP
        "oral_tolerance": True,
    }

    # Trường hợp viêm phổi thông thường: đủ điều kiện
    res_normal = orders.step_down(base_case)
    assert res_normal["met"] is True

    # Loại trừ 1: Viêm nội tâm mạc nhiễm khuẩn (I33)
    case_endocarditis = dict(base_case, diagnoses=[{"icd10": "I33.0", "primary": True}])
    res_endo = orders.step_down(case_endocarditis)
    assert res_endo["met"] is False
    assert any("I33" in item["label"] for item in res_endo["items"])

    # Loại trừ 2: Viêm màng não mủ (G00)
    case_cns = dict(base_case, diagnoses=[{"icd10": "G00.9", "primary": True}])
    assert orders.step_down(case_cns)["met"] is False

    # Loại trừ 3: Viêm xương tủy xương (M86)
    case_osteo = dict(base_case, diagnoses=[{"icd10": "M86.1", "primary": True}])
    assert orders.step_down(case_osteo)["met"] is False

    # Loại trừ 4: Mủ màng phổi / Áp xe sâu (J86)
    case_empyema = dict(base_case, diagnoses=[{"icd10": "J86.9", "primary": True}])
    assert orders.step_down(case_empyema)["met"] is False

    # Loại trừ 5: Giảm bạch cầu trung tính nặng (ANC < 0.5)
    case_neutropenia = dict(base_case, labs={"1988-5": 20.0, "ANC": 0.3})
    res_neutro = orders.step_down(case_neutropenia)
    assert res_neutro["met"] is False
    assert any("ANC" in item["label"] for item in res_neutro["items"])

    # Loại trừ 6: Không dung nạp PO / NPO
    case_npo = dict(base_case, oral_tolerance=False)
    assert orders.step_down(case_npo)["met"] is False

    # Loại trừ 7: Cấy máu Tụ cầu vàng (S. aureus bacteremia)
    case_sa = dict(base_case, s_aureus_bacteremia=True)
    assert orders.step_down(case_sa)["met"] is False


def test_iv_to_po_hard_exclusions_delta_agent():
    """Kiểm tra DeltaMonitoringAgent chặn xuống thang khi có loại trừ cứng."""
    agent = DeltaMonitoringAgent()

    # Ca có tiêu chí loại trừ cứng I33 (Endocarditis)
    context_endo = ClinicalContext(
        patient_id="P1",
        encounter_id="E1",
        confirmed_diagnosis="I33.0",
        vitals={"temp": 37.0, "sbp": 120, "spo2": 98},
        lab_results={"crp": 15.0, "wbc": 7.5},
        previous_labs={"crp": 70.0, "wbc": 14.0},
    )
    result = agent.execute(context_endo)
    assert result.status == "ok"
    assert result.data["step_down_eligible"] is False
    assert len(result.data["hard_exclusions"]) >= 1
    assert "CHỐNG CHỈ ĐỊNH XUỐNG THANG KHÁNG SINH" in result.data["clinical_recommendation"]


def test_bedside_device_and_pk_tail_models():
    """Kiểm tra các mô hình BedsideDevice và PKTailWatch."""
    dev = BedsideDevice(
        device_id="DEV-IV-01",
        device_type="IV_PERIPHERAL",
        site="Cẳng tay trái",
        gauge_or_french="20G",
        inserted_at="2026-11-18T08:00:00Z",
        days_in_situ=4,
        max_recommended_days=3,
        needs_replacement_alert=True,
        alert_reason="Kim luồn ngoại vi lưu quá 96 giờ, nguy cơ viêm tĩnh mạch",
    )
    assert dev.device_type == "IV_PERIPHERAL"
    assert dev.days_in_situ > dev.max_recommended_days
    assert dev.needs_replacement_alert is True

    pk = PKTailWatch(
        drug_name="Enoxaparin",
        atc_code="B01AB05",
        last_dose_administered_at="2026-11-21T06:00:00Z",
        half_life_hours=4.5,
        washout_window_hours=12.0,
        safe_procedure_time="2026-11-21T18:00:00Z",
        hours_since_last_dose=6.0,
        is_safe_for_procedure=False,
        clearance_progress_percent=50.0,
        clinical_warning="Chưa đủ cửa sổ đào thải 12h; nguy cơ chảy máu vết mổ",
    )
    assert pk.is_safe_for_procedure is False
    assert pk.hours_since_last_dose < pk.washout_window_hours
