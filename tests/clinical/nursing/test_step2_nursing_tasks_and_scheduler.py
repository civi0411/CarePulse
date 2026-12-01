"""
Tests for Step 2: NursingTask Domain Entity, 24h Scheduler & Ward State Persistence.
"""
import pytest
from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.domain.encounter import Encounter, ClinicalOrder, NursingTask, FiveRightsChecklist
from core.clinical_domains.nursing.task_scheduler import NursingTaskScheduler
from core.infrastructure.repositories.ward_state_store import WardStateStore
from core.clinical_domains.nursing.ward.service import WardService
from core.clinical_domains.nursing.ward.orders import OrderError
from core.infrastructure.governance.identity import HmacTokenVerifier
from core.domain.ports import Principal


@pytest.fixture
def auth_headers(auth_env):
    token = HmacTokenVerifier.from_env().issue(Principal("nurse-test-01", "nurse"), 600)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def doc_headers(auth_env):
    token = HmacTokenVerifier.from_env().issue(Principal("dr-test-01", "doctor_order"), 600)
    return {"Authorization": f"Bearer {token}"}


def test_nursing_task_scheduler_with_draft_and_official_sheet():
    """Verify NursingTaskScheduler locks medication tasks on draft and unlocks on official."""
    enc = Encounter(
        encounter_id="enc-sched-01",
        patient_id="pat-sched-01",
        patient_name="Người bệnh Test",
        age=70,
        gender="male",
        orders=[
            ClinicalOrder(order_id="ord-01", item_name="Ceftriaxone", dose="1g", route="IV", frequency="q12h"),
            ClinicalOrder(order_id="ord-02", item_name="Warfarin", dose="2.5mg", route="PO", frequency="q24h"),
        ],
        pk_tail_watch={"drug_name": "Warfarin", "target_inr": [2.0, 3.0]},
        bedside_devices=[
            {"device_type": "cvc", "device_name": "Catheter tĩnh mạch trung tâm cảnh trong phải"},
            {"device_type": "foley", "device_name": "Ống thông tiểu Foley 16Fr"},
        ],
    )

    scheduler = NursingTaskScheduler()
    # 1. Draft sheet: medication tasks must be locked
    draft_tasks = scheduler.schedule_tasks(enc, is_official=False)
    med_tasks = [t for t in draft_tasks if t.task_type == "MEDICATION_ADMINISTRATION"]
    assert len(med_tasks) > 0
    for mt in med_tasks:
        assert mt.lock_reason == "Chờ Bác sĩ & Dược sĩ ký duyệt GATE_4"

    # Warfarin must be flagged as high-alert requiring double check
    warfarin_tasks = [t for t in med_tasks if "Warfarin" in t.title]
    assert len(warfarin_tasks) >= 1
    assert warfarin_tasks[0].requires_double_check is True
    assert warfarin_tasks[0].scheduled_time == "18:00"

    # Ceftriaxone q12h IV must generate 08:00 and 20:00
    ceft_tasks = [t for t in med_tasks if "Ceftriaxone" in t.title]
    assert len(ceft_tasks) == 2
    times = {ct.scheduled_time for ct in ceft_tasks}
    assert times == {"08:00", "20:00"}

    # Autonomous tasks: Vitals, PKTailWatch, Bedside devices must not be locked
    vitals_tasks = [t for t in draft_tasks if t.task_type == "VITAL_SIGNS_MONITORING"]
    assert len(vitals_tasks) >= 3
    for vt in vitals_tasks:
        assert vt.lock_reason is None

    lab_tasks = [t for t in draft_tasks if t.task_type == "BLOOD_DRAW_LAB"]
    assert len(lab_tasks) == 1
    assert lab_tasks[0].scheduled_time == "06:00"
    assert lab_tasks[0].lock_reason is None

    dev_tasks = [t for t in draft_tasks if t.task_type == "BEDSIDE_DEVICE_CARE"]
    assert len(dev_tasks) >= 5  # CVC 3 times (08:00, 16:00, 00:00) + Foley 2 times (08:00, 20:00)

    # 2. Official sheet: medication tasks are unlocked
    official_tasks = scheduler.schedule_tasks(enc, is_official=True)
    for mt in [t for t in official_tasks if t.task_type == "MEDICATION_ADMINISTRATION"]:
        assert mt.lock_reason is None


def test_ward_state_store_persistence(tmp_path):
    """Verify SQLite persistence store for ward sheets, tasks and plans."""
    db_file = tmp_path / "ward_test.db"
    store = WardStateStore(db_path=db_file)

    # Test sheet persistence
    sheet = {"id": "ca-01", "status": "draft", "version": 1, "lines": []}
    store.save_sheet("ca-01", sheet)
    loaded_sheet = store.load_sheet("ca-01")
    assert loaded_sheet is not None
    assert loaded_sheet["id"] == "ca-01"
    assert loaded_sheet["status"] == "draft"

    # Test tasks persistence
    tasks = [
        {"task_id": "t-01", "task_type": "VITAL_SIGNS_MONITORING", "scheduled_time": "08:00", "status": "PENDING"},
        {"task_id": "t-02", "task_type": "BLOOD_DRAW_LAB", "scheduled_time": "06:00", "status": "PENDING"},
    ]
    store.save_tasks("ca-01", tasks)
    loaded_tasks = store.load_tasks("ca-01")
    assert len(loaded_tasks) == 2
    assert loaded_tasks[0]["task_id"] == "t-02"  # 06:00 before 08:00

    # Update task
    tasks[0]["status"] = "COMPLETED"
    store.save_tasks("ca-01", tasks)
    reloaded = store.load_tasks("ca-01")
    assert any(t["task_id"] == "t-01" and t["status"] == "COMPLETED" for t in reloaded)


def test_ward_service_task_lifecycle_and_safety_checks(tmp_path, monkeypatch):
    """Verify WardService complete_nursing_task enforces lock state and 5 rights."""
    monkeypatch.setenv("CAREPULSE_ORDER_MODE", "dual_sign")
    db_file = tmp_path / "ward_test.db"
    store = WardStateStore(db_path=db_file)
    ws = WardService(store=store)

    tasks = ws.nursing_tasks("ca-01")
    assert len(tasks) > 0

    # Find a vitals task (not locked)
    vit_task = next(t for t in tasks if t["task_type"] == "VITAL_SIGNS_MONITORING")
    res = ws.complete_nursing_task("ca-01", vit_task["task_id"], who="nurse-01")
    assert res["status"] == "COMPLETED"
    assert res["executed_by"] in ("nurse-01", "u-nurse-01")

    # Find a medication task while sheet is draft -> should raise OrderError
    med_task = next(t for t in tasks if t["task_type"] == "MEDICATION_ADMINISTRATION")
    with pytest.raises(OrderError) as exc_info:
        ws.complete_nursing_task("ca-01", med_task["task_id"], who="nurse-01")
    assert "đang bị khóa an toàn" in str(exc_info.value)


def test_ward_router_nursing_task_api(auth_headers, doc_headers):
    """Verify GET /tasks and POST /tasks/{tid}/complete through FastAPI router."""
    client = TestClient(app)
    client.post("/api/v1/ward/reset", headers=doc_headers)

    # 1. GET tasks for ca-01
    resp = client.get("/api/v1/ward/patients/ca-01/tasks", headers=auth_headers)
    assert resp.status_code == 200
    tasks = resp.json()
    assert isinstance(tasks, list)
    assert len(tasks) > 0

    # 2. Complete an autonomous task (vitals)
    vit_task = next(t for t in tasks if t["task_type"] == "VITAL_SIGNS_MONITORING" and t["status"] == "PENDING")
    tid = vit_task["task_id"]

    post_resp = client.post(
        f"/api/v1/ward/patients/ca-01/tasks/{tid}/complete",
        headers=auth_headers,
        json={
            "five_rights": {
                "right_patient": True,
                "right_drug": True,
                "right_dose": True,
                "right_route": True,
                "right_time": True,
            }
        },
    )
    assert post_resp.status_code == 200
    updated = post_resp.json()
    assert updated["status"] == "COMPLETED"
    assert updated["five_rights"]["right_patient"] is True
