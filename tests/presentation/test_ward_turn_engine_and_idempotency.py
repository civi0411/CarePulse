"""
Integration Tests for Ward API with TurnEngine CLS Events, Idempotency-Key, Optimistic Version Locking, and Discharge TTL.
"""
import os
from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.clinical_domains.nursing.ward.service import ward
from core.domain.encounter import ClinicalDiagnosis, ClinicalOrder, Encounter
from core.domain.ports import Principal
from core.domain.timeline import DerivedTimeline
from core.clinical_domains.doctor.order_diff import IV_TO_PO_HARD_EXCLUSIONS, DailyOrderDiffEngine
from core.infrastructure.governance.identity import SECRET_ENV, HmacTokenVerifier

TEST_SECRET = "test-secret-" + "x" * 32
os.environ[SECRET_ENV] = TEST_SECRET

client = TestClient(app)


def bearer(role="doctor_order", user_id=None):
    who = Principal(user_id=user_id or f"u-{role}", role=role)
    return {"Authorization": f"Bearer {HmacTokenVerifier(TEST_SECRET.encode()).issue(who, 600)}"}


def test_ward_idempotency_key_prevents_duplicate_mutations():
    """Kiểm tra header Idempotency-Key ngăn chặn ghi trùng y lệnh khi bấm đúp."""
    cid = "ca-01"
    headers = {**bearer("doctor_order"), "Idempotency-Key": "IDEMP-TEST-ADD-001"}
    body = {
        "line": {
            "kind": "drug",
            "drug": "Paracetamol 500mg",
            "dose": "500mg",
            "route": "PO",
            "frequency": "2 lần/ngày",
            "text": "",
            "reason": "Hạ sốt",
        }
    }

    # Lần 1: Gọi bình thường
    resp1 = client.post(f"/api/v1/ward/patients/{cid}/orders/lines", json=body, headers=headers)
    assert resp1.status_code == 200
    sheet1 = resp1.json()
    lines_count_1 = len(sheet1["lines"])

    # Lần 2: Gọi lại cùng Idempotency-Key -> trả kết quả đã cache, không thêm dòng mới
    resp2 = client.post(f"/api/v1/ward/patients/{cid}/orders/lines", json=body, headers=headers)
    assert resp2.status_code == 200
    sheet2 = resp2.json()
    lines_count_2 = len(sheet2["lines"])

    assert lines_count_1 == lines_count_2


def test_ward_optimistic_locking_returns_409_on_version_conflict():
    """Kiểm tra expected_version ngăn chặn ghi đè (Optimistic Lock) trả về HTTP 409 Conflict."""
    cid = "ca-01"
    sheet = ward.sheet(cid)
    current_ver = sheet.get("version", 1)

    headers = bearer("doctor_order")
    conflicting_body = {
        "line": {
            "kind": "drug",
            "drug": "Amoxicillin 500mg",
            "dose": "500mg",
            "route": "PO",
            "frequency": "3 lần/ngày",
            "text": "",
            "reason": "Nhiễm khuẩn",
        },
        "expected_version": current_ver + 99,  # Cố tình truyền lệch phiên bản
    }

    resp = client.post(f"/api/v1/ward/patients/{cid}/orders/lines", json=conflicting_body, headers=headers)
    assert resp.status_code == 409
    assert "Xung đột phiên bản" in resp.json()["detail"]


def test_ward_cls_event_endpoint_tier_a_pivot():
    """Kiểm tra POST /patients/{cid}/cls-event kích hoạt TurnEngine Tier A lật sang Ngoại khoa."""
    cid = "ca-01"
    headers = bearer("doctor_order")
    cls_payload = {
        "tier": "TIER_A_CERTIFIED",
        "modality": "imaging",
        "code": "RAD-CXR-01",
        "name": "X-quang ngực thẳng",
        "text_value": "Hình ảnh liềm hơi dưới hoành 2 bên, nghi thủng tạng rỗng",
    }

    resp = client.post(f"/api/v1/ward/patients/{cid}/cls-event", json=cls_payload, headers=headers)
    assert resp.status_code == 200
    data = resp.json()

    assert data["status"] in ("SUCCESS_COMMITTED", "PENDING_CLINICIAN_CONFIRM")
    assert data["diagnosis_diff"] is not None
    assert data["diagnosis_diff"]["action"] == "PIVOT"
    assert data["diagnosis_diff"]["target_department"] == "surgery"


def test_ward_cls_event_endpoint_tier_c_pending_confirm():
    """Kiểm tra POST /patients/{cid}/cls-event với Tier C AI Model trả về PENDING_CLINICIAN_CONFIRM."""
    cid = "ca-01"
    headers = bearer("doctor_order")
    cls_payload = {
        "tier": "TIER_C_AI_MODEL",
        "modality": "imaging",
        "code": "FIND_LUNG_CONSOLIDATION_RIGHT",
        "name": "AI Vision X-quang",
        "data_payload": {"probability": 0.89, "predicted_finding": "Đông đặc phổi phải"},
    }

    resp = client.post(f"/api/v1/ward/patients/{cid}/cls-event", json=cls_payload, headers=headers)
    assert resp.status_code == 200
    data = resp.json()

    assert data["status"] == "PENDING_CLINICIAN_CONFIRM"


def test_ward_discharge_endpoint_activates_thin_ai_store_ttl():
    """Kiểm tra POST /patients/{cid}/discharge kích hoạt thời hạn lưu trữ TTL 48h."""
    cid = "ca-01"
    headers = bearer("doctor_order")

    resp = client.post(f"/api/v1/ward/patients/{cid}/discharge", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert data["ttl_hours"] == 48
    assert "discharged_at" in data


def test_timeline_pass_2_filters_superseded_facts():
    """Kiểm tra vòng lọc Pass 2 trong timeline.py loại bỏ hoàn toàn các fact bị superseded."""
    ec = Encounter(
        encounter_id="enc-superseded-test",
        patient_id="pat-01",
        patient_name="Bệnh nhân Đính chính XN",
        age=50,
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi"),
        lab_results={
            "kali": {"value": 7.5, "status": "superseded"},
            "kali_corrected": {"value": 4.5, "status": "final"},
        },
    )

    tl = DerivedTimeline.build(ec)
    # Các fact trong active_fact_catalog không được chứa fact có status == superseded
    for fid, f in tl.active_fact_catalog.items():
        assert getattr(f, "status", "") != "superseded"

    # fact_catalog gốc vẫn lưu vết đầy đủ
    superseded_facts = [f for f in tl.fact_catalog.values() if f.status == "superseded"]
    assert len(superseded_facts) == 1
    assert superseded_facts[0].fact_id not in tl.active_fact_catalog

    # lab_trends không được chứa kali đã bị superseded
    assert "kali" not in tl.lab_trends
    assert "kali_corrected" in tl.lab_trends


def test_order_diff_blocks_step_down_on_crp_increasing_and_expanded_exclusions():
    """Kiểm tra order_diff.py mở rộng danh sách loại trừ cứng và chặn step-down khi CRP tăng."""
    # 1. Kiểm tra các mã mới trong IV_TO_PO_HARD_EXCLUSIONS
    assert "A41.0" in IV_TO_PO_HARD_EXCLUSIONS
    assert "G01" in IV_TO_PO_HARD_EXCLUSIONS
    assert "G02" in IV_TO_PO_HARD_EXCLUSIONS
    assert "G03" in IV_TO_PO_HARD_EXCLUSIONS
    assert "G04" in IV_TO_PO_HARD_EXCLUSIONS
    assert "D70" in IV_TO_PO_HARD_EXCLUSIONS

    # 2. Bệnh nhân có CRP tăng (delta_pct > 0) -> Chặn STEP_DOWN dù đã điều trị ngày 4
    ec = Encounter(
        encounter_id="enc-crp-test",
        patient_id="pat-crp",
        patient_name="Bệnh nhân CRP tăng",
        age=60,
        treatment_day=4,
        vitals={"temp": 37.0, "sbp": 120, "dbp": 80, "spo2": 96, "hr": 75, "rr": 18},
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi"),
        orders=[
            ClinicalOrder(id="ord-01", item_name="Ceftriaxone 1g", route="IV", status="active", order_type="medication"),
        ],
        lab_results={"crp": {"value": 120.0, "status": "final"}},
        metadata={"oral_tolerance": True, "gi_tract_intact": True},
    )

    # Nền trước đó CRP là 80 (delta tăng +50%)
    tl = DerivedTimeline.build(ec, previous_labs={"crp": 80.0})
    engine = DailyOrderDiffEngine()
    diffs = engine.propose_order_diffs(ec, tl)

    # Vì CRP tăng nên không được có hành động STEP_DOWN
    step_down_actions = [d for d in diffs if d.action == "STEP_DOWN"]
    assert len(step_down_actions) == 0


def test_ward_api_update_diagnosis_and_hold_task_endpoints():
    """Kiểm tra 2 endpoint REST API mới: POST /diagnosis và POST /tasks/{tid}/hold."""
    cid = "ca-01"
    doc_headers = bearer("doctor_order")
    nurse_headers = bearer("nurse")

    # 1. Bác sĩ gọi POST /diagnosis
    diag_body = {
        "icd10": "I50.9",
        "title": "Suy tim cấp",
        "reason": "Khó thở kịch phát về đêm, phù ngoại biên",
        "comorbidities": ["I10"],
    }
    resp_diag = client.post(f"/api/v1/ward/patients/{cid}/diagnosis", json=diag_body, headers=doc_headers)
    assert resp_diag.status_code == 200
    data_diag = resp_diag.json()
    assert data_diag["case"]["diagnoses"][0]["icd10"] == "I50.9"

    # 2. Lấy danh sách tasks
    resp_tasks = client.get(f"/api/v1/ward/patients/{cid}/tasks", headers=nurse_headers)
    assert resp_tasks.status_code == 200
    tasks = resp_tasks.json()
    assert len(tasks) > 0
    tid = tasks[0]["task_id"]

    # 3. Điều dưỡng gọi POST /tasks/{tid}/hold
    hold_body = {
        "reason": "BN nôn ói nhiều, không thể nuốt thuốc",
    }
    resp_hold = client.post(f"/api/v1/ward/patients/{cid}/tasks/{tid}/hold", json=hold_body, headers=nurse_headers)
    assert resp_hold.status_code == 200
    held_task = resp_hold.json()
    assert held_task["status"] == "HELD"
    assert "nôn" in held_task["held_reason"].lower()

    # Phục hồi lại chẩn đoán J18.9 ban đầu để không ảnh hưởng các bài test sau
    client.post(
        f"/api/v1/ward/patients/{cid}/diagnosis",
        json={"icd10": "J18.9", "title": "Viêm phổi", "reason": "Phục hồi seed ban đầu"},
        headers=doc_headers,
    )

