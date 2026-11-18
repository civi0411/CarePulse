"""
Tests for Phase 6: Unified Chat API Router and Backward Compatibility Aliases.
"""
from fastapi.testclient import TestClient

from backend.app.presentation.main import app

client = TestClient(app)


def test_unified_chat_nurse_role():
    """Kiểm tra role='nurse' phân luồng thành công sang trợ lý điều dưỡng."""
    payload = {
        "message": "Năm thời điểm vệ sinh tay là gì?",
        "role": "nurse"
    }
    response = client.post("/api/v1/chat", json=payload)
    assert response.status_code == 200
    assert "text/event-stream" in response.headers.get("content-type", "")


def test_unified_chat_pharmacist_role():
    """Kiểm tra role='pharmacist' phân luồng sang chuyên gia dược lâm sàng."""
    payload = {
        "message": "Kiểm tra tương tác thuốc",
        "order": "Levofloxacin 500mg IV",
        "role": "pharmacist"
    }
    response = client.post("/api/v1/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["role"] == "pharmacist"
    assert data["agent_id"] == "pharmacist.safety_consultant"
    assert "data" in data


def test_unified_chat_doctor_role():
    """Kiểm tra role='doctor' phân luồng sang trợ lý chẩn đoán lâm sàng."""
    payload = {
        "message": "Bệnh nhân sốt cao, ho khạc đờm mủ, khó thở",
        "role": "doctor"
    }
    response = client.post("/api/v1/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["role"] == "doctor"
    assert data["agent_id"] == "diagnostic.ddx"
    assert "curb65" in data["data"]


def test_backward_compatibility_nurse_endpoint():
    """Đảm bảo route cũ /api/v1/nurse/chat vẫn hoạt động 100% không gãy UI."""
    response = client.post("/api/v1/nurse/chat", json={"message": "Quy trình vệ sinh tay"})
    assert response.status_code == 200
    assert "text/event-stream" in response.headers.get("content-type", "")

