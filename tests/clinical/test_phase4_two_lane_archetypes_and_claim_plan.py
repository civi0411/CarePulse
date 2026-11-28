"""
Test Suite Kiểm định Toàn diện Phase 4 (CarePulse Canonical Standardization Plan):
1. Two-Lane "No-Block" Order Execution & Structured Override (Task 4.1).
2. Selective 409 Conflict vs Routine Updates (Task 4.1).
3. Narrative Clinical Intake Engine (Multi-Specialty NLP in < 15ms) (Task 4.2).
4. Knowledge Archetypes Validation (30 Core Syndromes across 10 Specialties & 12 Nursing Modules) (Task 4.2).
5. ClaimPlanBuilder & Multi-Stage Post-LLM Verifier (Task 4.3).
"""
import copy
from pathlib import Path
import time
import pytest
import yaml

from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.agents.claim_plan import ClaimPlanBuilder, claim_plan_builder
from core.clinical_domains.doctor.nlp import narrative_clinical_intake_engine
from core.clinical_domains.nursing.ward import orders
from core.clinical_domains.nursing.ward.service import WardService
from core.domain.ports import Principal
from core.infrastructure.governance.identity import HmacTokenVerifier


def make_token(user_id: str, role: str) -> str:
    return HmacTokenVerifier.from_env().issue(Principal(user_id, role), ttl_seconds=600)


@pytest.fixture
def test_client():
    return TestClient(app)


@pytest.fixture
def auth_headers(auth_env):
    token = make_token("u-doctor", "doctor_order")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def sample_case():
    return {
        "id": "CASE-TEST-P4",
        "encounterId": "ENC-TEST-P4",
        "label": "Bệnh nhân Thử nghiệm Phase 4",
        "room": "Khoa Nội",
        "bed": "12",
        "sex": "nam",
        "age": 68,
        "allergies": ["Penicillin"],
        "diagnoses": [{"icd10": "J18.9", "primary": True, "dataTitle": "Viêm phổi"}],
        "vitals": {"sbp": 130, "dbp": 80, "hr": 88, "temp": 38.2, "spo2": 94, "rr": 22},
        "labs": {"33914-3": 45.0},
        "homeMeds": ["Metformin 850mg", "Amlodipine 5mg"],
        "chiefComplaint": "Khó thở, ho đờm",
        "treatmentDay": 1,
        "operating_mode": "two_lane",
    }


# =============================================================================
# 1. Two-Lane "No-Block" Order Execution & Structured Override (Task 4.1)
# =============================================================================
def test_two_lane_order_execution_physician_only(sample_case):
    """Trong chế độ two_lane, chỉ cần Bác sĩ xác nhận là y lệnh thành OFFICIAL, MAR 24h mở ngay."""
    sheet = orders.build_draft(sample_case)
    assert sheet["operating_mode"] == "two_lane"
    assert sheet["status"] == "draft"

    doc = Principal(user_id="dr-minh", role="doctor_order")
    live = orders.active(sheet)
    assert len(live) > 0

    # Bác sĩ xác nhận từng dòng
    for ln in live:
        if ln["safety"]["status"] != "blocked":
            orders.confirm(sheet, ln["id"], doc, True)

    orders.refresh(sheet)
    # Trong two_lane: Tất cả các dòng hợp lệ đã được Bác sĩ ký -> y lệnh chuyển thành official ngay
    assert sheet["status"] == "official"
    assert sheet["officialVersion"] == sheet["version"]


def test_structured_override_on_blocked_line(sample_case):
    """Bác sĩ ghi đè 1 chạm (Structured Override) trên dòng bị khóa an toàn (blocked) -> official & đẩy vé Dược sĩ."""
    sheet = orders.build_draft(sample_case)
    doc = Principal(user_id="dr-nam", role="doctor_order")

    # Thêm một dòng thuốc bị khóa an toàn (vd: Metformin khi eGFR = 25 hoặc dị ứng Penicillin)
    case_with_allergy = copy.deepcopy(sample_case)
    case_with_allergy["allergies"] = ["Amoxicillin"]
    blocked_ln = orders.add_line(
        sheet,
        case_with_allergy,
        doc,
        {"kind": "drug", "drug": "Amoxicillin 500mg", "dose": "500mg", "route": "PO", "frequency": "tid", "reason": "Nhiễm khuẩn"},
    )
    assert blocked_ln["safety"]["status"] == "blocked"
    assert not blocked_ln["overridden"]

    # Xác nhận thông thường bị từ chối
    with pytest.raises(orders.OrderError, match="Dòng bị chặn bởi luật an toàn"):
        orders.confirm(sheet, blocked_ln["id"], doc, True)

    # Bác sĩ thực hiện Structured Override
    initial_safety_ver = sheet.get("safety_version", 1)
    overridden_ln = orders.override_hard_stop(
        sheet,
        blocked_ln["id"],
        doc,
        reason_code="BENEFIT_OUTWEIGHS_RISK",
        note="Đã giải mẫn cảm trước đó, bệnh nhân dung nạp tốt",
    )

    assert overridden_ln["overridden"] is True
    assert overridden_ln["override_reason"] == "BENEFIT_OUTWEIGHS_RISK"
    assert overridden_ln["overridden_by"] == "dr-nam"
    assert sheet["safety_version"] == initial_safety_ver + 1

    # Vé hậu kiểm Dược sĩ lâm sàng được phát sinh
    tickets = sheet.get("post_audit_tickets", [])
    assert any(t["ticket_type"] == "DOCTOR_HARD_STOP_OVERRIDE" and t["reason_code"] == "BENEFIT_OUTWEIGHS_RISK" for t in tickets)

    # Tóm tắt hiển thị dòng overridden
    summ = orders.summary(sheet)
    assert summ["overridden"] == 1
    assert summ["blocked"] == 0


# =============================================================================
# 2. Selective 409 Conflict vs Routine Updates (Task 4.1)
# =============================================================================
def test_selective_409_mechanics(test_client, auth_headers):
    """
    Selective 409:
    - Cập nhật thông thường (xác nhận, bình luận) tăng sheet.version nhưng KHÔNG tăng safety_version.
    - expected_safety_version giữ nguyên -> KHÔNG bị 409.
    - Khi có can thiệp y lệnh (sửa/bỏ/thêm thuốc hoặc override) -> safety_version tăng -> trả 409 nếu client cầm safety_version cũ.
    """
    # Khởi tạo ca
    r_orders = test_client.get("/api/v1/ward/patients/ca-01/orders", headers=auth_headers)
    assert r_orders.status_code == 200
    sheet = r_orders.json()
    init_safety_ver = sheet.get("safety_version", 1)
    init_ver = sheet.get("version", 1)

    # 1. Thao tác bình luận -> tăng version, không tăng safety_version
    r_comment = test_client.post(
        "/api/v1/ward/patients/ca-01/orders/lines/L1/comment",
        headers=create_headers_for_role("nurse"),
        json={"text": "Đã theo dõi SpO2 lúc 08:00."},
    )
    assert r_comment.status_code == 200
    sheet_after_comment = test_client.get("/api/v1/ward/patients/ca-01/orders", headers=auth_headers).json()
    assert sheet_after_comment["version"] > init_ver
    assert sheet_after_comment["safety_version"] == init_safety_ver

    # 2. Client gửi yêu cầu với expected_safety_version = init_safety_ver -> THÀNH CÔNG (Không bị 409 dù version tăng)
    r_confirm = test_client.post(
        "/api/v1/ward/patients/ca-01/orders/lines/L1/confirm",
        headers=auth_headers,
        json={"value": True, "expected_safety_version": init_safety_ver},
    )
    assert r_confirm.status_code == 200

    # 3. Thao tác thay đổi an toàn (Thêm thuốc mới) -> safety_version tăng
    r_add = test_client.post(
        "/api/v1/ward/patients/ca-01/orders/lines",
        headers=auth_headers,
        json={
            "line": {"kind": "drug", "drug": "Paracetamol 500mg", "dose": "500mg", "route": "PO", "frequency": "prn", "reason": "Hạ sốt"},
            "expected_safety_version": init_safety_ver,
        },
    )
    assert r_add.status_code == 200
    new_safety_ver = r_add.json()["safety_version"]
    assert new_safety_ver > init_safety_ver

    # 4. Client khác cầm expected_safety_version cũ (init_safety_ver) -> BỊ 409 CONFLICT!
    r_conflict = test_client.post(
        "/api/v1/ward/patients/ca-01/orders/lines/L1/confirm",
        headers=auth_headers,
        json={"value": True, "expected_safety_version": init_safety_ver},
    )
    assert r_conflict.status_code == 409
    assert "Xung đột an toàn lâm sàng" in r_conflict.json()["detail"]


def create_headers_for_role(role: str) -> dict:
    t = make_token(f"u-{role}", role)
    return {"Authorization": f"Bearer {t}"}


# =============================================================================
# 3. Multi-Specialty Narrative Clinical Intake Engine (Task 4.2)
# =============================================================================
def test_narrative_clinical_intake_multi_specialty():
    """Bóc tách 5 bệnh án đa chuyên khoa phức tạp trong < 15ms."""
    cases = [
        # Case 1: Hô hấp & Thận
        """
        Bệnh nhân nam 71 tuổi, tiền sử COPD và Bệnh thận mạn (CKD). Vào viện vì khó thở cấp, ho khạc đờm mủ, không đau ngực.
        HA: 140/90 mmHg, Mạch 95 l/p, Nhiệt độ 38.6°C, SpO2 91%, Nhịp thở 26 l/p.
        Creatinine: 165 umol/L, eGFR: 38 ml/min, K+: 4.8 mmol/L. Dị ứng Penicillin.
        Đang dùng: Salbutamol, Tiotropium, Amlodipine.
        """,
        # Case 2: Tiêu hóa & Gan mật
        """
        Bệnh nhân nữ 56 tuổi, tiền sử Xơ gan và Tăng huyết áp. Nhập viện do nôn ra máu, đi ngoài phân đen, chóng mặt.
        HA 90/60 mmHg, Mạch 115 l/p, Nhiệt độ 37.0°C, SpO2 96%, RR 20 l/p.
        Hb 6.8 g/dL, Tiểu cầu 65 G/L, INR 1.8, Lactate 2.4 mmol/L. Phủ nhận sốt, không ho.
        Thuốc ở nhà: Spironolactone, Propranolol.
        """,
        # Case 3: Thần kinh & Đột quỵ
        """
        Bệnh nhân nam 62 tuổi, tiền sử Rung nhĩ và Đái tháo đường. Đột ngột yếu nửa người phải, méo miệng, thất ngôn giờ thứ 2.
        HA 175/100 mmHg, Mạch 102 l/p, T: 36.8°C, SpO2 97%. Glucose: 11.2 mmol/L.
        Dị ứng Aspirin. Đang dùng: Metformin, Dabigatran 150mg.
        """,
        # Case 4: Cơ xương khớp & Thận
        """
        Bệnh nhân nam 54 tuổi, sưng đau dữ dội khớp ngón chân cái bên phải, khớp nóng đỏ.
        Tiền sử Gút mạn và Tăng huyết áp. Phủ nhận sốt.
        HA: 130/80 mmHg, Mạch 80 l/p, Temp 37.2°C. Creatinine 125 umol/L, eGFR 55 ml/min, Acid uric 520 umol/L.
        Thuốc đang dùng: Allopurinol, Losartan.
        """,
        # Case 5: Tim mạch & Suy tim mất bù
        """
        Bệnh nhân nữ 80 tuổi, tiền sử Suy tim và Tai biến mạch máu não cũ. Khó thở khi nằm, phù 2 chi dưới.
        HA 110/70 mmHg, Mạch 92 l/p, SpO2 92%, Nhịp thở 24 l/p.
        K+ 5.2 mmol/L, eGFR 42 ml/min. Không sốt.
        Đang dùng: Furosemide 40mg, Enalapril 5mg, Atorvastatin.
        """,
    ]

    for i, note in enumerate(cases, 1):
        t0 = time.time()
        res = narrative_clinical_intake_engine.parse_note(note)
        duration_ms = (time.time() - t0) * 1000

        # Kiểm định ngân sách thời gian < 15ms
        assert duration_ms < 15.0, f"Ca {i} vượt quá ngân sách 15ms: {duration_ms:.2f}ms"

        # Kiểm định chất lượng bóc tách
        assert "inline_vitals" in res and res["inline_vitals"]
        assert "inline_labs" in res and res["inline_labs"]
        assert "comorbidities" in res and res["comorbidities"]
        assert isinstance(res["positive_symptoms"], list)
        assert isinstance(res["negated_symptoms"], list)

    # Kiểm tra chi tiết ca 1
    c1 = narrative_clinical_intake_engine.parse_note(cases[0])
    assert c1["inline_vitals"]["sbp"] == 140
    assert c1["inline_vitals"]["dbp"] == 90
    assert c1["inline_vitals"]["spo2"] == 91
    assert c1["inline_labs"]["creatinine"] == 165.0
    assert c1["inline_labs"]["egfr"] == 38.0
    assert "COPD" in c1["comorbidities"]
    assert "Bệnh thận mạn" in c1["comorbidities"]
    assert "Penicillin" in c1["allergies"]
    assert "Amlodipine" in c1["home_medications_atc"]
    assert "Salbutamol" in c1["home_medications_atc"]
    assert "E_53" in c1["negated_symptoms"]  # Không đau ngực


# =============================================================================
# 4. Knowledge Archetypes Integrity (Task 4.2)
# =============================================================================
def test_syndrome_archetypes_yaml_schema():
    """Kiểm tra tính toàn vẹn của 30 hội chứng lâm sàng qua 10 chuyên khoa trong knowledge/doctor/syndrome_archetypes.yaml."""
    yaml_path = Path(__file__).resolve().parents[2] / "knowledge" / "doctor" / "syndrome_archetypes.yaml"
    assert yaml_path.exists(), f"Không tìm thấy {yaml_path}"

    with open(yaml_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    syndromes = data.get("syndromes", [])
    assert len(syndromes) == 30, f"Phải có đúng 30 hội chứng lâm sàng (hiện có: {len(syndromes)})"

    specialties = {s["specialty"] for s in syndromes}
    assert len(specialties) == 10, f"Phải đủ 10 chuyên khoa nội (hiện có: {len(specialties)})"

    for syn in syndromes:
        assert syn["syndrome_id"].startswith("syn-")
        assert syn["name_vi"]
        assert syn["trigger_keywords"] and len(syn["trigger_keywords"]) >= 2
        assert syn["required_labs"] and len(syn["required_labs"]) >= 1
        assert syn["workup_package"] and len(syn["workup_package"]) >= 2
        # Mỗi gói xét nghiệm đều có lý do lâm sàng
        for w in syn["workup_package"]:
            assert w["name"]
            assert len(w["reason"]) >= 10
            assert w["priority"] in ("STAT", "URGENT", "ROUTINE")
        assert isinstance(syn["home_meds_to_hold"], list)
        assert syn["nursing_module_ids"] and len(syn["nursing_module_ids"]) >= 1


def test_nursing_functional_modules_yaml_schema():
    """Kiểm tra tính toàn vẹn của 12 phân hệ chăm sóc điều dưỡng trong knowledge/nurse/protocols/nursing_functional_modules.yaml."""
    yaml_path = Path(__file__).resolve().parents[2] / "knowledge" / "nurse" / "protocols" / "nursing_functional_modules.yaml"
    assert yaml_path.exists(), f"Không tìm thấy {yaml_path}"

    with open(yaml_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    modules = data.get("modules", [])
    assert len(modules) == 12, f"Phải có đúng 12 phân hệ điều dưỡng (hiện có: {len(modules)})"

    module_ids = [m["module_id"] for m in modules]
    expected_ids = [f"M{i}" for i in range(1, 13)]
    assert module_ids == expected_ids

    for m in modules:
        assert m["title_vi"]
        assert m["trigger_criteria"]
        assert m["nanda_diagnoses"] and len(m["nanda_diagnoses"]) >= 1
        for n in m["nanda_diagnoses"]:
            assert n["code"] and n["label"]
        assert m["nic_interventions"] and len(m["nic_interventions"]) >= 2
        for nic in m["nic_interventions"]:
            assert nic["code"] and nic["title"] and nic["frequency"]
        assert m["noc_outcomes"] and len(m["noc_outcomes"]) >= 1
        assert m["red_flags"] and len(m["red_flags"]) >= 2


# =============================================================================
# 5. ClaimPlanBuilder & Multi-Stage Post-LLM Verifier (Task 4.3)
# =============================================================================
def test_claim_plan_assembly_and_verification():
    """Kiểm định ClaimPlanBuilder: thay thế placeholder, phát hiện con số bịa đặt và fallback tiền định."""
    bundle = {
        "encounterId": "ENC-CP-01",
        "vitals": {"sbp": 135, "spo2": 93, "hr": 98},
        "labs": {"egfr": 42.0, "k": 4.6, "creatinine": 140.0},
        "factCatalog": {
            "FACT-ALLERGY": "Tiền sử dị ứng rõ ràng với Penicillin.",
            "FACT-CURB65": "Điểm CURB-65 = 2 điểm (Nguy cơ trung bình, chỉ định nội trú).",
        },
        "falsification": {
            "items": [
                {
                    "kind": "DDI_CRITICAL",
                    "status": "blocked",
                    "label": "Tương tác Quinolone và Kháng đông gây nguy cơ xuất huyết tiêu hóa nặng.",
                }
            ]
        },
    }

    plan = claim_plan_builder.build_from_evidence_bundle(bundle, encounter_id="ENC-CP-01", patient_name="Nguyễn Văn A")
    assert "FACT-ALLERGY" in plan.fact_catalog
    assert "FACT-VITAL-SPO2" in plan.fact_catalog
    assert "FACT-LAB-EGFR" in plan.fact_catalog
    assert "Nguyễn Văn A" in plan.disallowed_phi_names

    # 1. Văn bản hợp lệ có placeholder
    draft_template = """
    Bệnh nhân có chức năng thận {{FACT-LAB-EGFR}} và {{FACT-ALLERGY}}.
    Tình trạng oxy máu ghi nhận {{FACT-VITAL-SPO2}}.
    """
    assembled = claim_plan_builder.assemble(draft_template, plan)
    assert "[FACT-LAB-EGFR] Cận lâm sàng egfr: 42.0" in assembled
    assert "[FACT-ALLERGY] Tiền sử dị ứng rõ ràng với Penicillin." in assembled

    # 2. LLM bịa đặt số liệu không có trong FactCatalog (V2 Violated) -> Fallback
    hallucinated_text = """
    Chức năng thận của bệnh nhân là 99 ml/phút và kali máu 9.5 mmol/L.
    [FACT-ALLERGY] Dị ứng Penicillin.
    """
    report = claim_plan_builder.assemble_and_verify(hallucinated_text, plan)
    assert report.passed is False
    assert len(report.v2_ungrounded_numbers) > 0
    assert report.used_fallback is True
    assert "[FALLBACK TIỀN ĐỊNH" in report.final_text

    # 3. LLM làm rò rỉ tên bệnh nhân (V0 PHI Violated) -> Fallback
    phi_leaked_text = """
    Bệnh nhân Nguyễn Văn A có tiền sử dị ứng Penicillin [FACT-ALLERGY].
    """
    report_phi = claim_plan_builder.assemble_and_verify(phi_leaked_text, plan)
    assert report_phi.passed is False
    assert any("Patient name leak" in v for v in report_phi.v0_phi_violations)
    assert report_phi.used_fallback is True
