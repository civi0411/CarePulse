"""
Tests for Phase 7: EMR Sandbox Adapter & Encounters API.
"""
from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.infrastructure.repositories.in_memory_encounter_repo import encounter_repository

client = TestClient(app)


def test_encounter_repository_seeding():
    """Kiểm tra kho lưu trữ đã nạp các ca bệnh điển hình phục vụ pitching."""
    encounters = encounter_repository.list_encounters()
    assert len(encounters) >= 5

    # Kiểm tra ca bệnh Viêm phổi V2611-0042
    cap_enc = encounter_repository.get_by_id("enc-V2611-0042-01")
    assert cap_enc is not None
    assert cap_enc.patient_name == "Nguyễn Văn An"
    assert cap_enc.primary_diagnosis.icd10 == "J18.9"
    assert "Warfarin 3mg" in cap_enc.active_medications

    # Kiểm tra theo dõi dọc (Longitudinal Tracking): bệnh nhân Nguyễn Văn An có 2 đợt khám (nội trú + tái khám ngoại trú)
    patient_encs = encounter_repository.get_by_patient_id("V2611-0042")
    assert len(patient_encs) == 2
    enc_ids = [e.encounter_id for e in patient_encs]
    assert "enc-V2611-0042-01" in enc_ids
    assert "enc-V2611-0042-02" in enc_ids


def test_api_list_encounters():
    """Kiểm tra API liệt kê hồ sơ bệnh án /api/v1/encounters."""
    response = client.get("/api/v1/encounters")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 5
    assert len(data["encounters"]) >= 5
    ids = [e["encounter_id"] for e in data["encounters"]]
    assert "enc-V2611-0042-01" in ids


def test_api_patient_longitudinal_encounters():
    """Kiểm tra API truy xuất lịch sử đợt khám của bệnh nhân /api/v1/encounters/patient/{patient_id}."""
    response = client.get("/api/v1/encounters/patient/V2611-0042")
    assert response.status_code == 200
    data = response.json()
    assert data["patient_id"] == "V2611-0042"
    assert data["total"] == 2
    ids = [e["encounter_id"] for e in data["encounters"]]
    assert "enc-V2611-0042-01" in ids
    assert "enc-V2611-0042-02" in ids


def test_api_get_encounter_detail():
    """Kiểm tra API lấy chi tiết một ca bệnh theo ID."""
    response = client.get("/api/v1/encounters/enc-V2611-0042-01")
    assert response.status_code == 200
    data = response.json()
    assert data["patient_name"] == "Nguyễn Văn An"
    assert data["vitals"]["temp"] == 38.8

    # Trường hợp không tìm thấy
    res_404 = client.get("/api/v1/encounters/enc-non-existent")
    assert res_404.status_code == 404


def test_sqlite_encounter_repository_persistence(tmp_path):
    """Kiểm tra SQLite Encounter Repository lưu và đọc dữ liệu, bao gồm get_by_patient_id."""
    import json
    from pathlib import Path
    from core.domain.encounter import Encounter, ClinicalDiagnosis, ClinicalOrder
    from core.infrastructure.repositories.sqlite_encounter_repo import SqliteEncounterRepository

    db_file = tmp_path / "test_encounters.db"
    repo = SqliteEncounterRepository(str(db_file))

    enc1 = Encounter(
        encounter_id="enc-test-01",
        patient_id="P-TEST-01",
        patient_name="Test Patient",
        age=50,
        gender="male",
        chief_complaint="Ho sốt",
        symptoms=["Sốt"],
        vitals={"temp": 38.0, "hr": 90},
        primary_diagnosis=ClinicalDiagnosis(
            icd10="J18.9",
            title="Viêm phổi",
            is_primary=True,
            probability=0.9
        ),
        orders=[
            ClinicalOrder(
                id="ord-01",
                item_name="Ceftriaxone",
                dose="2g",
                route="IV",
                frequency="24h"
            )
        ],
        stage="intake",
        treatment_day=1
    )

    enc2 = Encounter(
        encounter_id="enc-test-02",
        patient_id="P-TEST-01",
        patient_name="Test Patient",
        age=50,
        gender="male",
        chief_complaint="Tái khám",
        stage="discharge",
        treatment_day=7
    )

    repo.save(enc1)
    repo.save(enc2)

    # 1. Truy xuất theo encounter_id
    retrieved = repo.get_by_id("enc-test-01")
    assert retrieved is not None
    assert retrieved.patient_name == "Test Patient"
    assert retrieved.primary_diagnosis.icd10 == "J18.9"
    assert len(retrieved.orders) == 1
    assert retrieved.orders[0].item_name == "Ceftriaxone"
    assert retrieved.orders[0].dose == "2g"

    # 2. Truy xuất theo patient_id (Longitudinal)
    patient_encs = repo.get_by_patient_id("P-TEST-01")
    assert len(patient_encs) == 2
    assert patient_encs[0].encounter_id == "enc-test-01"
    assert patient_encs[1].encounter_id == "enc-test-02"

    # 3. List encounters
    all_encs = repo.list_encounters(limit=10)
    assert len(all_encs) == 2

