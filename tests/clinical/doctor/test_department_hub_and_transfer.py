"""
Unit tests for Departmental Specialty Hubs, Disease Clusters, Inter-Departmental Transfers (SBAR),
Nursing MAR Handover, and Caregiver Engagement (Chương 17).
"""

import pytest
from core.domain.department import (
    CaregiverContext,
    DepartmentalHub,
    DiseaseCluster,
    InterDepartmentalConsult,
    NursingHandoverMAR,
    SBARSummary,
    WardTransferEvent,
)
from core.domain.encounter import (
    ClinicalDiagnosis,
    ClinicalOrder,
    DiagnosticReport,
    Encounter,
    VitalSigns,
)
from core.clinical_domains.doctor.department_hub import (
    CKM_CLUSTER,
    GERIATRIC_FRAILTY_CLUSTER,
    SURGICAL_EMERGENCY_CLUSTER,
    DepartmentHubService,
)


@pytest.fixture
def hub_service():
    return DepartmentHubService()


@pytest.fixture
def multi_morbid_geriatric_encounter():
    """Bệnh nhân cụ ông 78 tuổi với 4 bệnh nền: T2DM, CKD, Suy tim, Thoái hóa khớp."""
    return Encounter(
        encounter_id="ENC-GERIATRIC-001",
        patient_id="PAT-7890",
        patient_name="Tran Van A",
        age=78,
        gender="male",
        weight_kg=60.0,
        height_cm=165.0,
        department_id="internal_medicine_general",
        treatment_day=3,
        comorbidities=["E11.9", "N18.9", "I10", "M17.9"],
        active_medications=["Dapagliflozin 10mg", "Bisoprolol 2.5mg", "Furosemide 40mg"],
        primary_diagnosis=ClinicalDiagnosis(
            icd10="I50.9",
            title="Suy tim sung huyết mất bù cấp",
            certainty="CONFIRMED"
        ),
        vitals={
            "hr": 88,
            "sbp": 135,
            "dbp": 80,
            "spo2": 95,
            "rr": 20,
            "temp": 36.8
        },
        lab_results={
            "creatinine": 180.0,
            "egfr": 32.5,
            "potassium": 4.6,
            "wbc": 7.5
        },
        orders=[
            ClinicalOrder(id="ORD-1", item_name="Furosemide 20mg IV", status="completed", dose="20mg"),
            ClinicalOrder(id="ORD-2", item_name="Dapagliflozin 10mg PO", status="draft", dose="10mg"),
        ]
    )


@pytest.fixture
def acute_perforation_encounter():
    """Bệnh nhân đau bụng đột ngột nằm khoa Nội, chụp X-quang phát hiện liềm hơi dưới hoành."""
    return Encounter(
        encounter_id="ENC-PERF-002",
        patient_id="PAT-4567",
        patient_name="Le Thi B",
        age=55,
        gender="female",
        department_id="internal_medicine",
        treatment_day=1,
        comorbidities=["K25.9"],
        primary_diagnosis=ClinicalDiagnosis(
            icd10="K26.5",
            title="Thủng ổ loét tá tràng",
            certainty="CONFIRMED"
        ),
        vitals={
            "hr": 110,
            "sbp": 95,
            "dbp": 60,
            "spo2": 97,
            "rr": 24,
            "temp": 38.2
        },
        lab_results={
            "wbc": 16.5,
            "lactate": 2.8
        },
        diagnostic_reports=[
            DiagnosticReport(
                report_id="RAD-001",
                encounter_id="ENC-PERF-002",
                modality="imaging",
                report_title="X-quang bụng đứng không chuẩn bị",
                findings="Thấy hình ảnh liềm hơi dưới hoành bên phải rõ rệt",
                impression="Liềm hơi dưới hoành phải, nghi thủng tạng rỗng",
                status="FINAL"
            )
        ]
    )


# ---------------------------------------------------------------------------
# Test 1: Khởi tạo Hubs và truy vấn Hub
# ---------------------------------------------------------------------------
def test_hub_service_initialization(hub_service):
    """Kiểm tra dịch vụ Hub nạp đủ các trung tâm chuyên khoa chuẩn."""
    hubs = hub_service.list_hubs()
    assert len(hubs) >= 4

    gen_hub = hub_service.get_hub("internal_medicine_general")
    assert gen_hub is not None
    assert gen_hub.department_type == "MEDICAL_GENERAL"
    assert "E11.9" in gen_hub.priority_icd10

    surg_hub = hub_service.get_hub("surgery")
    assert surg_hub is not None
    assert surg_hub.department_type == "SURGICAL"
    assert "K26.5" in surg_hub.priority_icd10


# ---------------------------------------------------------------------------
# Test 2: Tự động ghép nối Cụm bệnh (Disease Cluster)
# ---------------------------------------------------------------------------
def test_disease_cluster_matching(hub_service, multi_morbid_geriatric_encounter):
    """Kiểm tra ca bệnh đa bệnh nền được ghép đúng vào Cụm CKM và Lão khoa."""
    matched = hub_service.find_disease_clusters_for_encounter(multi_morbid_geriatric_encounter)
    cluster_ids = [c.cluster_id for c in matched]

    assert "CLUSTER_CKM_SYNDROME" in cluster_ids
    assert "CLUSTER_GERIATRIC_POLYPHARMACY" in cluster_ids

    # Kiểm tra các liên kết đặc thù trong cụm CKM
    ckm = next(c for c in matched if c.cluster_id == "CLUSTER_CKM_SYNDROME")
    assert any(link.source_icd10 == "E11.9" and link.target_icd10 == "N18.9" for link in ckm.links)
    assert len(ckm.key_safety_traps) > 0


# ---------------------------------------------------------------------------
# Test 3: Bắt cờ đỏ khẩn cấp chuyển khoa Ngoại (STAT Emergency Transfer)
# ---------------------------------------------------------------------------
def test_detect_emergency_transfer_to_surgery(hub_service, acute_perforation_encounter):
    """Phát hiện liềm hơi dưới hoành -> Kích hoạt chuyển mổ Ngoại khẩn cấp kèm y lệnh tiền phẫu."""
    trigger = hub_service.detect_transfer_triggers(acute_perforation_encounter)

    assert trigger is not None
    assert trigger["trigger_type"] == "SURGICAL_EMERGENCY_PERFORATION"
    assert trigger["target_department"] == "surgery"
    assert trigger["urgency"] == "STAT_EMERGENCY"
    assert any("sonde dạ dày" in cmd.lower() for cmd in trigger["mandatory_orders"])
    assert any("nhịn ăn" in cmd.lower() for cmd in trigger["mandatory_orders"])


# ---------------------------------------------------------------------------
# Test 4: Sinh Tóm tắt Chuyển khoa SBAR chuẩn y tế
# ---------------------------------------------------------------------------
def test_generate_sbar_summary(hub_service, acute_perforation_encounter):
    """Sinh tóm tắt SBAR đầy đủ 4 trục: S, B, A, R."""
    sbar = hub_service.generate_sbar_summary(
        acute_perforation_encounter,
        to_department="surgery",
        reason="Thủng tạng rỗng cần mổ khẩn"
    )

    assert isinstance(sbar, SBARSummary)
    assert "surgery" in sbar.situation
    assert "55" in sbar.background
    assert "WBC" in sbar.assessment
    assert "tiếp nhận" in sbar.recommendation
    assert len(sbar.pending_tasks) > 0


# ---------------------------------------------------------------------------
# Test 5: Sinh Phiếu bàn giao Điều dưỡng (MAR Handover & Phân cấp chăm sóc)
# ---------------------------------------------------------------------------
def test_generate_nursing_handover(hub_service, multi_morbid_geriatric_encounter):
    """Sinh phiếu bàn giao điều dưỡng với MAR 24h, nguy cơ ngã và cấp chăm sóc 1 cho người già."""
    handover = hub_service.generate_nursing_handover(multi_morbid_geriatric_encounter)

    assert isinstance(handover, NursingHandoverMAR)
    assert handover.care_level == "LEVEL_1"  # Người già 78 tuổi 4 bệnh nền -> Cấp 1 toàn diện
    assert handover.fall_risk_score >= 45   # Nguy cơ ngã cao
    assert any("Furosemide" in med for med in handover.administered_medications_today)
    assert any("Dapagliflozin" in med for med in handover.pending_medications_today)
    assert len(handover.invasive_lines) > 0
    assert any("thanh chắn giường" in alert for alert in handover.special_care_alerts)


# ---------------------------------------------------------------------------
# Test 6: Sinh Bảng dặn dò Người nhà (Caregiver Plain Language Leaflet)
# ---------------------------------------------------------------------------
def test_generate_caregiver_plain_language_instructions(hub_service, multi_morbid_geriatric_encounter):
    """Sinh bảng dặn dò người nhà bằng tiếng Việt thuần túy, 4 thời điểm uống thuốc và 5 cờ đỏ."""
    leaflet = hub_service.generate_caregiver_plain_language_instructions(multi_morbid_geriatric_encounter)

    assert "TRAN VAN A" in leaflet["title"]
    assert len(leaflet["daily_medication_schedule"]) == 4  # Sáng, trưa, chiều, tối
    assert any("Buổi Sáng" in item["time_of_day"] for item in leaflet["daily_medication_schedule"])
    assert any("Nấu nhạt" in rule for rule in leaflet["dietary_rules"])
    assert len(leaflet["five_red_flags_go_to_hospital_immediately"]) == 5


# ---------------------------------------------------------------------------
# Test 7: Tạo sự kiện chuyển khoa chính thức (WardTransferEvent)
# ---------------------------------------------------------------------------
def test_create_ward_transfer_event(hub_service, multi_morbid_geriatric_encounter):
    """Tạo đối tượng WardTransferEvent hợp lệ với caregiver context."""
    caregiver = CaregiverContext(
        primary_contact_name="Tran Van Con",
        relationship="Con trai",
        phone_number="0912345678",
        baseline_adl_status="partially_dependent",
        home_medications_bag=["Ginkgo Biloba", "Thuốc nam đau khớp"]
    )

    event = hub_service.create_ward_transfer_event(
        encounter=multi_morbid_geriatric_encounter,
        to_department="surgery",
        reason="Hội chẩn mổ thay khớp gối chương trình",
        urgency="ROUTINE",
        caregiver=caregiver,
        doctor_id="bs_nguyen",
        nurse_id="dd_hoa"
    )

    assert isinstance(event, WardTransferEvent)
    assert event.from_department == "internal_medicine_general"
    assert event.to_department == "surgery"
    assert event.caregiver.primary_contact_name == "Tran Van Con"
    assert event.status == "PROPOSED"
    assert event.sbar is not None
    assert event.nursing_handover is not None


# ---------------------------------------------------------------------------
# Test 8: Tạo phiếu mời hội chẩn liên khoa (InterDepartmentalConsult)
# ---------------------------------------------------------------------------
def test_create_inter_dept_consult(hub_service, multi_morbid_geriatric_encounter):
    """Tạo phiếu mời hội chẩn liên khoa kèm câu hỏi lâm sàng cô đọng."""
    consult = hub_service.create_inter_dept_consult(
        encounter=multi_morbid_geriatric_encounter,
        consulted_department="nephrology",
        clinical_question="eGFR giảm xuống 32.5 mL/phút kèm Kali 4.6 mmol/L. Xin ý kiến chuyên khoa Thận về liều duy trì RAASi và SGLT2i.",
        urgency="URGENT_2H",
        requesting_doctor_id="bs_internal"
    )

    assert isinstance(consult, InterDepartmentalConsult)
    assert consult.requesting_department == "internal_medicine_general"
    assert consult.consulted_department == "nephrology"
    assert consult.urgency == "URGENT_2H"
    assert "eGFR" in consult.clinical_question
    assert consult.status == "REQUESTED"
    assert consult.relevant_findings["primary_diagnosis"] == "Suy tim sung huyết mất bù cấp"


# ---------------------------------------------------------------------------
# Test 9: Kiểm định API Clinical Brief phân định Nội trú (Qua đêm) vs Ngoại trú (Trong ngày) & 2-3 Phương án thuốc
# ---------------------------------------------------------------------------
def test_clinical_brief_inpatient_vs_outpatient_and_multi_options():
    """Kiểm tra hồ sơ trí tuệ lâm sàng hợp nhất trên cả ca Nội trú (enc-V2611-0042-01) và Ngoại trú (enc-V2611-0042-02)."""
    from fastapi.testclient import TestClient
    from backend.app.presentation.main import app

    client = TestClient(app)

    # 1. Ca Nội trú (Nằm lại qua đêm theo dõi liên tục)
    res_in = client.get("/api/v1/encounters/enc-V2611-0042-01/clinical-brief")
    assert res_in.status_code == 200
    data_in = res_in.json()
    assert data_in["is_inpatient"] is True
    assert data_in["encounter_type"] == "inpatient"
    assert "Nội trú" in data_in["care_mode_label"]
    assert data_in["nursing_handover_mar"] is not None
    assert len(data_in["regimen_options"]) == 3
    assert data_in["regimen_options"][0]["option_id"] == "OPTION_1"
    assert len(data_in["caregiver_instructions"]["five_red_flags_go_to_hospital_immediately"]) == 5

    # 2. Ca Ngoại trú (Khám và điều trị trong ngày rồi về nhà — không bật MAR nội trú qua đêm)
    res_out = client.get("/api/v1/encounters/enc-V2611-0042-02/clinical-brief")
    assert res_out.status_code == 200
    data_out = res_out.json()
    assert data_out["is_inpatient"] is False
    assert data_out["encounter_type"] == "outpatient"
    assert "Ngoại trú" in data_out["care_mode_label"]
    assert data_out["nursing_handover_mar"] is None


# ---------------------------------------------------------------------------
# Test 10: Kiểm định API CLS Trigger (ClinicalTurnEngine T_0 -> T_1 -> T_k qua Orchestrator)
# ---------------------------------------------------------------------------
def test_cls_trigger_endpoint_tier_a_vs_tier_c():
    """Kiểm tra endpoint /cls-trigger phân biệt rõ Tier A (Certified Fact) và Tier C (AI Advisory PENDING_CLINICIAN_CONFIRM)."""
    from fastapi.testclient import TestClient
    from backend.app.presentation.main import app

    client = TestClient(app)

    # Tier C AI Model -> PENDING_CLINICIAN_CONFIRM (không tự động áp đặt y lệnh)
    res_tier_c = client.post(
        "/api/v1/encounters/enc-V2611-0042-01/cls-trigger",
        json={
            "event_id": "evt-cxr-ai-01",
            "encounter_id": "enc-V2611-0042-01",
            "tier": "TIER_C_AI_MODEL",
            "modality": "imaging",
            "code": "36554-4",
            "name": "VinDr-CXR Vision AI",
            "text_value": "Đông đặc thùy dưới phổi phải",
            "data_payload": {"probability": 0.91, "predicted_finding": "Đông đặc thùy dưới phổi phải"},
        },
    )
    assert res_tier_c.status_code == 200
    body_c = res_tier_c.json()
    assert body_c["status"] == "PENDING_CLINICIAN_CONFIRM"
    assert body_c["order_diffs"] == []

    # Tier A Certified Fact (X-quang bác sĩ CĐHA ký có liềm hơi dưới hoành) -> PIVOT sang Ngoại khoa
    res_tier_a = client.post(
        "/api/v1/encounters/enc-V2611-0042-01/cls-trigger",
        json={
            "event_id": "evt-abd-xray-01",
            "encounter_id": "enc-V2611-0042-01",
            "tier": "TIER_A_CERTIFIED",
            "modality": "imaging",
            "code": "ABD-XRAY",
            "name": "X-quang bụng đứng không chuẩn bị",
            "text_value": "Hình ảnh liềm hơi dưới hoành hai bên rõ",
        },
    )
    assert res_tier_a.status_code == 200
    body_a = res_tier_a.json()
    assert body_a["status"] == "SUCCESS_COMMITTED"
    assert body_a["diagnosis_diff"]["action"] == "PIVOT"
    assert body_a["diagnosis_diff"]["target_department"] == "surgery"


# ---------------------------------------------------------------------------
# Test 11: Kiểm định Xương sống OOP ClinicalProductSession & Đa hình ClinicianRoleStrategy (Doctor / Pharmacist / Nurse)
# ---------------------------------------------------------------------------
def test_oop_clinical_product_session_and_role_strategies(multi_morbid_geriatric_encounter):
    """Kiểm tra cùng 1 Encounter đi qua ClinicalProductSession sinh đúng Chu trình 4 bước và 3 góc nhìn OOP Strategy."""
    from core.agents.orchestrator import orchestrator
    from core.agents.session import (
        AttendingDoctorStrategy,
        BedsideNurseStrategy,
        ClinicalPharmacistStrategy,
        ClinicalProductSession,
        ClinicianRoleStrategy,
        get_role_strategy,
    )

    # 1. Kiểm chứng tính kế thừa đa hình OOP (Polymorphism)
    for role_alias, expected_cls in [
        ("doctor", AttendingDoctorStrategy),
        ("pharmacist", ClinicalPharmacistStrategy),
        ("nurse", BedsideNurseStrategy),
    ]:
        strat = get_role_strategy(role_alias)
        assert isinstance(strat, ClinicianRoleStrategy)
        assert isinstance(strat, expected_cls)

    # 2. Kiểm chứng ClinicalProductSession hợp nhất 4 bước sản phẩm và Zero-PHI initials
    session = orchestrator.create_product_session(multi_morbid_geriatric_encounter)
    assert isinstance(session, ClinicalProductSession)
    brief = session.build_unified_brief(order_agent_runner=orchestrator.run_agent)

    assert len(brief["product_flow_steps"]) == 4
    assert brief["product_flow_steps"][0]["step_code"] == "STEP_1_INTAKE_MODE"
    assert brief["product_flow_steps"][1]["step_code"] == "STEP_2_ORDERS_GATE4"
    assert brief["product_flow_steps"][2]["step_code"] == "STEP_3_CLS_EVOLUTION"
    assert brief["product_flow_steps"][3]["step_code"] == "STEP_4_EXECUTION_HANDOVER"

    # Đảm bảo cả 3 vai đều có directive tập trung gắn với đúng cổng kiểm soát
    directives = brief["role_directives"]
    assert set(directives.keys()) == {"doctor_order", "doctor_drug", "nurse"}
    assert "GATE_3" in directives["doctor_order"]["primary_gate"]
    assert "GATE_4" in directives["doctor_drug"]["primary_gate"]
    assert "MAR 24h" in directives["nurse"]["primary_gate"]
    # Zero-PHI: Họ tên đầy đủ "Tran Van A" đã được chuyển thành viết tắt "T.V.A"
    assert "T.V.A" in brief["caregiver_instructions"]["title"]
    assert "TRAN VAN A" not in brief["caregiver_instructions"]["title"]
