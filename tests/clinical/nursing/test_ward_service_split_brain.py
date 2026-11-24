"""
Unit tests verifying elimination of Split-Brain between WardService, SqliteEncounterRepository, and ThinAIStore.
"""
import pytest
from core.clinical_domains.nursing.ward.service import WardService
from core.domain.encounter import (
    ClinicalDiagnosis,
    ClinicalOrder,
    Encounter,
)
from core.domain.ports import Principal
from core.infrastructure.repositories.in_memory_encounter_repo import InMemoryEncounterRepository
from core.infrastructure.repositories.thin_ai_store import ThinAIStore


def test_ward_service_syncs_with_encounter_repo():
    """Kiểm tra WardService đọc và đồng bộ hai chiều với EncounterRepository."""
    repo = InMemoryEncounterRepository()
    thin_ai = ThinAIStore(":memory:")

    # 1. Tạo ca bệnh trong EncounterRepository
    enc = Encounter(
        encounter_id="enc-repo-01",
        patient_id="pat-repo-01",
        patient_name="Bệnh nhân Chống Split-Brain",
        age=68,
        gender="male",
        vitals={"sbp": 128, "dbp": 78, "hr": 76, "temp": 37.0},
        lab_results={"33914-3": 65.0, "3094-0": 5.2},
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi cộng đồng"),
    )
    repo.save(enc)

    # 2. Khởi tạo WardService nối với repo và ThinAIStore
    ward = WardService(cases=[], encounter_repo=repo, thin_ai_store=thin_ai)

    # 3. Đọc ca bệnh từ WardService -> Phải tự động load từ repo
    c = ward.case("enc-repo-01")
    assert c["label"] == "Bệnh nhân Chống Split-Brain"
    assert c["vitals"]["sbp"] == 128
    assert c["labs"]["33914-3"] == 65.0

    # 4. Thao tác y lệnh trong WardService -> Phải tự động đồng bộ sang repo
    who_doc = Principal(user_id="dr-minh", role="doctor_order")
    ward.act(
        "enc-repo-01",
        action="add",
        who=who_doc,
        fields={"kind": "drug", "drug": "Levofloxacin 750mg", "route": "IV", "dose": "750mg IV", "frequency": "1 lần/ngày"},
    )

    enc_after = repo.get_by_id("enc-repo-01")
    assert enc_after is not None
    order_names = [o.item_name for o in enc_after.orders]
    assert any("Levofloxacin" in name for name in order_names)


def test_ward_service_syncs_mar_on_task_completion():
    """Kiểm tra khi hoàn tất nhiệm vụ 5 Đúng trong WardService, MAR được đồng bộ sang EncounterRepository."""
    repo = InMemoryEncounterRepository()
    enc = Encounter(
        encounter_id="enc-mar-sync",
        patient_id="pat-mar",
        patient_name="Bệnh nhân MAR Sync",
        age=55,
        primary_diagnosis=ClinicalDiagnosis(icd10="J18.9", title="Viêm phổi"),
    )
    repo.save(enc)

    ward = WardService(cases=[], encounter_repo=repo)
    c = ward.case("enc-mar-sync")

    # Tạo một nhiệm vụ y tá
    task = {
        "task_id": "task-med-01",
        "case_id": "enc-mar-sync",
        "task_type": "MEDICATION_ADMINISTRATION",
        "medication_name": "Paracetamol 500mg",
        "dose": "500mg",
        "route": "oral",
        "status": "PENDING",
        "lock_reason": None,
        "requires_double_check": False,
    }
    ward.tasks["enc-mar-sync"] = [task]

    who_nurse = Principal(user_id="nurse-lan", role="nurse")
    five_rights = {
        "right_patient": True,
        "right_drug": True,
        "right_dose": True,
        "right_route": True,
        "right_time": True,
    }

    ward.complete_nursing_task(
        cid="enc-mar-sync",
        task_id="task-med-01",
        who=who_nurse,
        five_rights=five_rights,
    )

    # Kiểm tra EncounterRepository đã có MAR entry
    enc_saved = repo.get_by_id("enc-mar-sync")
    assert enc_saved is not None
    assert len(enc_saved.medication_administrations) == 1
    mar = enc_saved.medication_administrations[0]
    assert mar.item_name == "Paracetamol 500mg"
    assert mar.status == "completed"
    assert mar.dose_given == "500mg"
    assert mar.administered_by == "nurse-lan"
