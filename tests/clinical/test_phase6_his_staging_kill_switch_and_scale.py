"""
Tests for Phase 6: Hospital Staging Integration, Feature Kill Switch & Production Scale.
Verifies:
1. HisStagingAdapter read-only invariant and 3-view schema mapping.
2. Multi-tenant mapping rules (Vinmec Central Park & Default Demo Hospital).
3. Thread-safe Dynamic Feature Kill Switches with audit trail.
4. Kill switch integration across Two-Lane Orders, TurnEngine Tier C, and ClaimPlan LLM Lane 2.
5. docker-compose.prod.yml specification and configuration integrity.
6. Benchmark load test execution on simulated hospital scale.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
import yaml

from core.agents.claim_plan import ClaimPlan, claim_plan_builder
from core.agents.turn_engine import CLSEvent, ClinicalTurnEngine
from core.clinical_domains.nursing.ward.orders import resolve_order_mode
from core.domain.encounter import Encounter
from core.infrastructure.governance.kill_switch import kill_switch
from core.infrastructure.repositories.his_staging_adapter import HisStagingAdapter
from evals.load_test_8000_patients import run_load_test


@pytest.fixture
def mock_staging_db() -> sqlite3.Connection:
    """Khởi tạo cơ sở dữ liệu SQLite in-memory chứa 3 View Staging bệnh viện chuẩn."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # 1. Bảng ngữ cảnh ca bệnh
    cur.execute("""
        CREATE TABLE v_cp_encounter_context (
            encounter_id TEXT PRIMARY KEY,
            patient_id TEXT,
            patient_name TEXT,
            age INTEGER,
            gender TEXT,
            admission_time TEXT,
            ward_id TEXT,
            room TEXT,
            bed TEXT,
            primary_diagnosis_icd TEXT,
            primary_diagnosis_name TEXT,
            secondary_diagnoses_json TEXT,
            attending_physician_name TEXT,
            treatment_day INTEGER,
            allergies_csv TEXT,
            weight_kg REAL,
            height_cm REAL,
            sbp REAL,
            dbp REAL,
            hr REAL,
            rr REAL,
            spo2 REAL,
            temp_c REAL,
            vitals_recorded_at TEXT,
            chief_complaint TEXT,
            history TEXT
        )
    """)

    # 2. Bảng kết quả xét nghiệm
    cur.execute("""
        CREATE TABLE v_cp_lab_results (
            result_id TEXT PRIMARY KEY,
            encounter_id TEXT,
            patient_id TEXT,
            local_test_code TEXT,
            local_test_name TEXT,
            loinc_code TEXT,
            numeric_value REAL,
            text_value TEXT,
            unit TEXT,
            ref_min REAL,
            ref_max REAL,
            abnormal_flag TEXT,
            certified_at TEXT,
            laboratory_status TEXT
        )
    """)

    # 3. Bảng chỉ định và kết quả chẩn đoán hình ảnh
    cur.execute("""
        CREATE TABLE v_cp_imaging_orders (
            order_id TEXT PRIMARY KEY,
            encounter_id TEXT,
            modality TEXT,
            study_code TEXT,
            study_name TEXT,
            finding_text TEXT,
            impression_text TEXT,
            radiologist_id TEXT,
            certified_at TEXT,
            status TEXT
        )
    """)

    # Nạp dữ liệu ca bệnh mẫu
    cur.execute("""
        INSERT INTO v_cp_encounter_context VALUES (
            'enc-vm-001', 'PID-9901', 'Nguyễn Văn An', 68, 'nam', '2026-11-23T06:00:00Z',
            'KHOA_HOI_SUC', 'P.402', 'G.05', 'J18.9', 'Viêm phổi mắc phải cộng đồng',
            '[{"icd10": "I10", "title": "Tăng huyết áp vô căn"}, {"icd10": "E11", "title": "Đái tháo đường típ 2"}]',
            'BS. Trần Minh Anh', 2, 'penicillin, aspirin', 62.5, 168.0,
            135.0, 85.0, 88.0, 20.0, 95.0, 37.8, '2026-11-23T07:00:00Z',
            'Sốt cao, ho có đờm đục, khó thở nhẹ', 'Tăng huyết áp 5 năm, ĐTĐ 3 năm'
        )
    """)

    cur.execute("""
        INSERT INTO v_cp_lab_results VALUES 
        ('lab-001', 'enc-vm-001', 'PID-9901', 'VM_LAB_POTASSIUM', 'Kali máu toàn phần', NULL, 6.2, NULL, 'mmol/L', 3.5, 5.0, 'high', '2026-11-23T07:15:00Z', 'FINAL'),
        ('lab-002', 'enc-vm-001', 'PID-9901', 'VM_LAB_CREATININE', 'Creatinine huyết thanh', NULL, 115.0, NULL, 'umol/L', 62.0, 106.0, 'high', '2026-11-23T07:15:00Z', 'FINAL')
    """)

    cur.execute("""
        INSERT INTO v_cp_imaging_orders VALUES (
            'rad-001', 'enc-vm-001', 'imaging', 'VM_RAD_CXR_DIGITAL', 'X-quang ngực kỹ thuật số',
            'Thâm nhiễm đông đặc thùy dưới phổi phải', 'Theo dõi Viêm phổi thùy',
            'BS. Chẩn đoán hình ảnh', '2026-11-23T07:20:00Z', 'FINAL'
        )
    """)

    conn.commit()
    return conn


def test_his_staging_adapter_reads_3_views_and_maps(mock_staging_db: sqlite3.Connection):
    """Xác thực HisStagingAdapter đọc đúng 3 View Staging và chuẩn hóa sang domain model."""
    adapter = HisStagingAdapter(mock_staging_db, tenant_id="vinmec_central_park")

    # 1. Đọc context
    ctx = adapter.fetch_encounter_context("enc-vm-001")
    assert ctx is not None
    assert ctx["patient_name"] == "Nguyễn Văn An"
    assert ctx["primary_diagnosis_icd"] == "J18.9"

    # 2. Đọc labs kèm ánh xạ danh mục Vinmec -> LOINC chuẩn
    labs = adapter.fetch_lab_results("enc-vm-001")
    assert len(labs) == 2
    k_lab = next(l for l in labs if l["local_test_code"] == "VM_LAB_POTASSIUM")
    assert k_lab["standard_loinc"] == "2823-3"
    assert k_lab["standard_name"] == "Kali máu"
    assert k_lab["numeric_value"] == 6.2

    # 3. Đọc imaging
    imaging = adapter.fetch_imaging_orders("enc-vm-001")
    assert len(imaging) == 1
    cxr = imaging[0]
    assert cxr["standard_code"] == "RAD-CXR-01"
    assert "đông đặc" in cxr["finding_text"]

    # 4. Chuyển đổi thành Aggregate Root Encounter
    enc = adapter.fetch_encounter_aggregate("enc-vm-001")
    assert enc is not None
    assert enc.id == "enc-vm-001"
    assert enc.patient_name == "Nguyễn Văn An"
    assert enc.primary_diagnosis is not None
    assert enc.primary_diagnosis.icd10 == "J18.9"
    assert len(enc.differential_diagnoses) == 2
    assert "2823-3" in enc.lab_results
    assert enc.lab_results["2823-3"] == 6.2

    # 5. Chuyển đổi thành CaseRecord cho UI
    record = adapter.fetch_case_record("enc-vm-001")
    assert record is not None
    assert record["label"] == "Nguyễn Văn An"
    assert len(record["allergies"]) == 2
    assert record["allergies"] == ["penicillin", "aspirin"]


def test_his_staging_adapter_enforces_read_only_invariant(mock_staging_db: sqlite3.Connection):
    """Xác thực nghiêm cấm mọi câu lệnh DML / DDL tác động vào cơ sở dữ liệu bệnh viện."""
    adapter = HisStagingAdapter(mock_staging_db)

    with pytest.raises(PermissionError, match="STRICT READ-ONLY mode"):
        adapter.query_staging_view("v_cp_encounter_context; DELETE FROM v_cp_encounter_context")

    with pytest.raises(PermissionError, match="STRICT READ-ONLY mode"):
        adapter.query_staging_view("v_cp_encounter_context; UPDATE v_cp_encounter_context SET age = 99")

    with pytest.raises(PermissionError, match="STRICT READ-ONLY mode"):
        adapter.query_staging_view("v_cp_encounter_context; DROP TABLE v_cp_encounter_context")


def test_tenant_mapping_rules_vinmec_and_fallback(mock_staging_db: sqlite3.Connection):
    """Kiểm tra đọc mapping_rules.yaml của từng bệnh viện đối tác và cơ chế fallback."""
    # Tenant hợp lệ: Vinmec Central Park
    vm_adapter = HisStagingAdapter(mock_staging_db, tenant_id="vinmec_central_park")
    assert vm_adapter._mapping_rules.get("tenant_id") == "vinmec_central_park"
    assert "VM_LAB_POTASSIUM" in vm_adapter._mapping_rules.get("lab_code_mappings", {})

    # Tenant không tồn tại -> fallback sang default_demo_hospital
    unknown_adapter = HisStagingAdapter(mock_staging_db, tenant_id="unknown_tenant_xyz")
    assert unknown_adapter._mapping_rules.get("tenant_id") == "default_demo_hospital"


def test_dynamic_kill_switch_mechanics_without_restart():
    """Kiểm tra hoạt động của KillSwitchManager: hot reload không cần restart server."""
    # 1. Trạng thái mặc định
    kill_switch.reset_defaults()
    assert kill_switch.is_enabled("enable_llm_lane2") is True
    assert kill_switch.is_enabled("enable_two_lane_orders") is True
    assert kill_switch.is_enabled("enable_mar_soft_hold") is True
    assert kill_switch.is_enabled("enable_tier_c_vision") is True
    assert kill_switch.is_enabled("global_maintenance_bypass") is False

    # 2. Tắt enable_llm_lane2
    changed = kill_switch.set_switch(
        "enable_llm_lane2",
        False,
        updated_by="doctor:dr-01",
        reason="Đứt cáp quang quốc tế, chuyển sang Làn 1 Tiền định",
    )
    assert changed is True
    assert kill_switch.is_enabled("enable_llm_lane2") is False

    # 3. Kiểm tra nhật ký kiểm toán (Audit Trail)
    trail = kill_switch.get_audit_trail()
    assert len(trail) > 0
    latest = trail[-1]
    assert latest["feature_name"] == "enable_llm_lane2"
    assert latest["old_value"] is True
    assert latest["new_value"] is False
    assert "dr-01" in latest["updated_by"]
    assert "Đứt cáp" in latest["reason"]

    # 4. Kiểm tra Global Maintenance Bypass
    kill_switch.set_switch("global_maintenance_bypass", True, updated_by="admin:sysadmin")
    # Khi bypass kích hoạt, mọi tính năng đều trả về False
    assert kill_switch.is_enabled("enable_two_lane_orders") is False
    assert kill_switch.is_enabled("enable_mar_soft_hold") is False
    assert kill_switch.is_enabled("global_maintenance_bypass") is True

    # 5. Khôi phục mặc định
    kill_switch.reset_defaults()
    assert kill_switch.is_enabled("enable_llm_lane2") is True
    assert kill_switch.is_enabled("global_maintenance_bypass") is False


def test_kill_switch_integration_with_order_mode():
    """Kiểm tra cờ enable_two_lane_orders tác động trực tiếp lên logic chốt y lệnh."""
    kill_switch.reset_defaults()
    sheet = {"caseId": "ca-01", "operating_mode": "two_lane"}

    # Mặc định: two_lane được kích hoạt
    assert resolve_order_mode(sheet) == "two_lane"

    # Tắt cờ qua Kill Switch
    kill_switch.set_switch("enable_two_lane_orders", False, reason="Yêu cầu hội chẩn 3 bên bắt buộc")
    assert resolve_order_mode(sheet) == "three_sign_legacy"

    # Bật lại cờ
    kill_switch.set_switch("enable_two_lane_orders", True)
    assert resolve_order_mode(sheet) == "two_lane"


def test_kill_switch_integration_with_turn_engine():
    """Kiểm tra cờ enable_tier_c_vision bỏ qua sự kiện AI Vision khi bị tắt."""
    kill_switch.reset_defaults()
    engine = ClinicalTurnEngine()
    enc = Encounter(
        encounter_id="enc-tst-01",
        patient_id="PID-01",
        patient_name="Test Patient",
        age=60,
    )
    tier_c_event = CLSEvent(
        event_id="evt-vision-01",
        encounter_id=enc.id,
        tier="TIER_C_AI_MODEL",
        modality="imaging",
        code="AI_LUNG_CONSOLIDATION",
        name="AI Vision X-quang",
        data_payload={"probability": 0.88, "predicted_finding": "Đông đặc phổi"},
    )

    # 1. Khi bật: TurnEngine chuyển sang chờ Bác sĩ duyệt
    res_enabled = engine.process_cls_event(enc, tier_c_event)
    assert res_enabled.status == "PENDING_CLINICIAN_CONFIRM"

    # 2. Khi tắt Kill Switch: Bỏ qua hoàn toàn sự kiện
    kill_switch.set_switch("enable_tier_c_vision", False, reason="Model vision đang bảo trì")
    res_disabled = engine.process_cls_event(enc, tier_c_event)
    assert res_disabled.status == "IGNORED_BY_KILL_SWITCH"
    assert "bỏ qua" in res_disabled.safety_alerts[0]["message"]

    kill_switch.reset_defaults()


def test_kill_switch_integration_with_claim_plan():
    """Kiểm tra cờ enable_llm_lane2 ngắt sinh LLM và sử dụng kết quả tiền định Làn 1."""
    kill_switch.reset_defaults()
    plan = ClaimPlan(encounter_id="enc-01", fact_catalog={"FACT-01": "Giá trị xác thực"})

    # 1. Khi bật
    report_on = claim_plan_builder.assemble_and_verify("{{FACT-01}}", plan)
    assert report_on.passed is True

    # 2. Khi tắt Kill Switch Làn 2
    kill_switch.set_switch("enable_llm_lane2", False, reason="Chuyển sang 100% Làn 1")
    report_off = claim_plan_builder.assemble_and_verify(
        "{{FACT-01}}",
        plan,
        fallback_fn=lambda: "Fallback Tiền Định 100%",
    )
    assert report_off.passed is True
    assert report_off.used_fallback is True
    assert "LANE1_KILL_SWITCH_BYPASS" in report_off.thinking_trace
    assert "Fallback Tiền Định" in report_off.final_text

    kill_switch.reset_defaults()


def test_docker_compose_prod_specification():
    """Kiểm tra cấu hình docker-compose.prod.yml và nginx.prod.conf hợp lệ cú pháp và đầy đủ 5 dịch vụ."""
    prod_compose_file = Path("docker-compose.prod.yml")
    assert prod_compose_file.exists(), "Thiếu tệp docker-compose.prod.yml!"

    data = yaml.safe_load(prod_compose_file.read_text(encoding="utf-8"))
    assert "services" in data
    services = data["services"]

    # Đảm bảo đủ 5 dịch vụ hạ tầng bệnh viện
    for s in ("web", "api", "pgbouncer", "postgres", "qdrant"):
        assert s in services, f"Thiếu dịch vụ bắt buộc '{s}' trong docker-compose.prod.yml!"

    # Kiểm tra PgBouncer có pool_mode=transaction
    pgb_env = services["pgbouncer"]["environment"]
    assert any("POOL_MODE=transaction" in str(e) for e in pgb_env)

    # Kiểm tra Nginx config
    nginx_conf = Path("docker/nginx.prod.conf")
    assert nginx_conf.exists()
    content = nginx_conf.read_text(encoding="utf-8")
    assert "proxy_pass http://api:8000/api/;" in content
    assert "gzip on;" in content


def test_scale_benchmark_metrics():
    """Chạy nhanh một phiên benchmark tải và kiểm tra chỉ số thống kê."""
    report = run_load_test(num_patients=30, concurrency=5)
    assert report["num_patients"] == 30
    assert report["success_rate"] == 1.0
    assert report["benchmarks_passed"]["zero_failures"] is True
    assert report["latencies_ms"]["p50"] >= 0.0
    assert report["throughput_req_per_sec"] > 0.0
