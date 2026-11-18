"""
Tests for Phase 7: EMR Sandbox Adapter & Encounters API.
"""
from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.infrastructure.repositories.in_memory_encounter_repo import encounter_repository

client = TestClient(app)


def test_encounter_repository_seeding():
    """Kiểm tra kho lưu trữ đã nạp đủ 5 ca bệnh điển hình phục vụ pitching."""
    encounters = encounter_repository.list_encounters()
    assert len(encounters) == 5

    # Kiểm tra ca bệnh Viêm phổi V2611-0042
    cap_enc = encounter_repository.get_by_id("enc-V2611-0042-01")
    assert cap_enc is not None
    assert cap_enc.patient_name == "Nguyễn Văn An"
    assert cap_enc.primary_diagnosis.icd10 == "J18.9"
    assert "Warfarin 3mg" in cap_enc.active_medications


def test_api_list_encounters():
    """Kiểm tra API liệt kê hồ sơ bệnh án /api/v1/encounters."""
    response = client.get("/api/v1/encounters")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 5
    assert len(data["encounters"]) == 5
    ids = [e["encounter_id"] for e in data["encounters"]]
    assert "enc-V2611-0042-01" in ids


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

