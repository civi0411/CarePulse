"""Phase 1 Verification Tests: WardCoordinator, ThinAIStore Idempotency & 7 Guardrails."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.agents.ward_coordinator import ward_coordinator
from core.clinical_domains.nursing.task_scheduler import NursingTaskScheduler
from core.clinical_domains.nursing.ward.orders import OrderError
from core.clinical_domains.nursing.ward.service import WardService
from core.domain.encounter import ClinicalDiagnosis, ClinicalOrder, Encounter
from core.domain.ports import Principal
from core.infrastructure.governance.identity import HmacTokenVerifier
from core.infrastructure.repositories.idempotency_store import IdempotencyStore
from core.infrastructure.repositories.thin_ai_store import ThinAIStore
from core.infrastructure.repositories.ward_state_store import WardStateStore
from tests.ward_fixture_cases import WARD_CASES


def _headers(role: str, uid: str) -> dict[str, str]:
    token = HmacTokenVerifier.from_env().issue(Principal(uid, role), 600)
    return {"Authorization": f"Bearer {token}"}


def test_thin_ai_store_idempotency_keys_roundtrip():
    store = ThinAIStore(":memory:")
    assert store.get_idempotency("missing-key") is None
    store.set_idempotency("req-001", {"ok": True, "version": 2}, ttl_seconds=60.0)
    assert store.get_idempotency("req-001") == {"ok": True, "version": 2}

    idem = IdempotencyStore(db_path=":memory:", ttl_seconds=60.0)
    idem.set("idem-xyz", {"status": "official"})
    assert idem.get("idem-xyz") == {"status": "official"}


def test_ward_record_enriched_dto_panels_diagnosis_and_feature_config(auth_env):
    client = TestClient(app)
    client.post("/api/v1/ward/reset", headers=_headers("doctor_order", "bs-01"))
    resp = client.get("/api/v1/ward/patients/ca-01", headers=_headers("doctor_order", "bs-01"))
    assert resp.status_code == 200
    data = resp.json()

    assert "panel_interpretations" in data and isinstance(data["panel_interpretations"], list)
    assert "clinical_radar" in data
    assert "structured_diagnosis" in data
    dx4 = data["structured_diagnosis"]
    assert dx4["primary_condition"]["status"] in ("CONFIRMED", "PROBABLE", "SUSPECTED")
    assert dx4["hide_uncalibrated_probability"] is True
    assert "must_not_miss" in dx4["differential_board"]

    cfg = data["ward_feature_config"]
    assert cfg["bedside_device_ledger_enabled"] is False
    assert cfg["high_alert_dual_sign_enforced"] is False


def test_confirm_all_safe_strict_clean_guard_and_foley_triggers_aki(tmp_path, auth_env):
    client = TestClient(app)
    doc_h = _headers("doctor_order", "bs-guard-01")
    nurse_h = _headers("nurse", "dd-guard-01")
    client.post("/api/v1/ward/reset", headers=doc_h)

    # 1. ca-01 only has warning drug lines -> confirm-all-safe MUST reject (never auto-sign warning lines)
    res_empty = client.post(
        "/api/v1/ward/patients/ca-01/orders/confirm-all-safe",
        headers=doc_h,
        json={"dwell_time_ms": 1500},
    )
    assert res_empty.status_code == 400

    # 2. On WARD_CASES['ca-01'], pathway drafts clean lab/monitor lines + warning/highAlert drugs -> only clean lines signed
    ws = WardService(cases=WARD_CASES, store=WardStateStore(db_path=tmp_path / "clean.db"))
    batch_res = ward_coordinator.confirm_all_safe(ws, "ca-01", Principal("bs-guard-01", "doctor_order"), dwell_time_ms=2400)
    assert batch_res["confirmed_count"] >= 1
    assert batch_res["skipped_count"] >= 1
    assert batch_res["dwell_time_ms"] == 2400
    for ln in batch_res["sheet"]["lines"]:
        if ln.get("highAlert") or ln.get("safety", {}).get("findings"):
            assert ln["confirm"]["doctor_order"] is None

    # 3. Nurse enters Foley urine output = 20 mL/h for 60kg (< 0.5 mL/kg/h) -> KDIGO AKI Alert flows back to Doctor
    vit_resp = client.post(
        "/api/v1/ward/patients/ca-01/vitals",
        headers=nurse_h,
        json={"spo2": 94, "urine_output_ml_hr": 20.0, "weight_kg": 60.0},
    )
    assert vit_resp.status_code == 200
    v_body = vit_resp.json()
    assert v_body["aki_alert"]["triggered"] is True
    assert v_body["aki_alert"]["stage"] == "KDIGO_AKI_OLIGURIA_ALERT"
    assert v_body["record"]["clinical_radar"]["aki_oliguria_alert"]["triggered"] is True

    # 4. Clinician feedback 👍/👎 endpoint
    fb_resp = client.post(
        "/api/v1/ward/patients/ca-01/feedback",
        headers=doc_h,
        json={"target_type": "regimen", "target_id": "OPTION_1", "rating": "up", "note": "Phù hợp"},
    )
    assert fb_resp.status_code == 200
    assert fb_resp.json()["ok"] is True


def test_age_stratified_ysite_and_soft_blood_culture_reminder():
    scheduler = NursingTaskScheduler()

    # 1. Neonate <= 28 days: Ceftriaxone + Calcium MUST hard-block
    neo = Encounter(
        encounter_id="enc-neo",
        patient_id="pt-neo",
        patient_name="Sơ sinh",
        age=0,
        metadata={"age_days": 10},
        primary_diagnosis=ClinicalDiagnosis(icd10="P36.9", title="Nhiễm khuẩn sơ sinh", is_primary=True),
        orders=[
            ClinicalOrder(id="o1", item_name="Ceftriaxone", dose="50mg/kg", route="IV", frequency="q24h"),
            ClinicalOrder(id="o2", item_name="Calcium gluconate 10%", dose="2ml", route="IV", frequency="q12h"),
        ],
    )
    neo_tasks = scheduler.schedule_tasks(neo, is_official=True)
    ceft_neo = [t for t in neo_tasks if "Ceftriaxone" in t.title]
    assert ceft_neo and ceft_neo[0].ysite_alert["severity"] == "HARD_BLOCK_NEONATE"
    assert ceft_neo[0].lock_reason is not None

    # 2. Adult: Ceftriaxone + Calcium -> FLUSH_NACL_ADULT + soft blood culture reminder (< 45 min, NOT locked)
    adult = Encounter(
        encounter_id="enc-ad",
        patient_id="pt-ad",
        patient_name="Người lớn",
        age=65,
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi", is_primary=True),
        orders=[
            ClinicalOrder(id="o1", item_name="Ceftriaxone", dose="1g", route="IV", frequency="q24h"),
            ClinicalOrder(id="o2", item_name="Ringer Lactate (Calcium)", dose="500ml", route="IV", frequency="q24h"),
            ClinicalOrder(id="o3", order_type="lab", item_name="Cấy máu 2 vị trí", status="active"),
        ],
    )
    adult_tasks = scheduler.schedule_tasks(adult, is_official=True)
    ceft_ad = [t for t in adult_tasks if "Ceftriaxone" in t.title]
    assert ceft_ad
    assert ceft_ad[0].ysite_alert["severity"] == "FLUSH_NACL_ADULT"
    assert ceft_ad[0].lock_reason is None
    assert ceft_ad[0].soft_blood_culture_reminder is not None


def test_high_alert_dual_sign_config_toggle(tmp_path):
    ws = WardService(cases=WARD_CASES, store=WardStateStore(db_path=tmp_path / "w.db"))
    doc = Principal("dr-01", "doctor_order")
    sheet = ws.sheet("ca-01")
    for ln in sheet["lines"]:
        if ln["safety"]["status"] != "blocked":
            ws.act("ca-01", "confirm", doc, ln["id"])
    tasks = ws.nursing_tasks("ca-01")
    w_task = next(t for t in tasks if "Warfarin" in t["title"])
    assert w_task["requires_double_check"] is True

    # Enforced mode = True -> requires second_nurse_id
    with pytest.raises(OrderError):
        ws.complete_nursing_task("ca-01", w_task["task_id"], who="dd-01", dual_sign_enforced=True)

    # Default hospital mode (dual_sign_enforced=False) -> completes cleanly without forcing extra PIN entry
    done = ws.complete_nursing_task("ca-01", w_task["task_id"], who="dd-01", dual_sign_enforced=False)
    assert done["status"] == "COMPLETED"
