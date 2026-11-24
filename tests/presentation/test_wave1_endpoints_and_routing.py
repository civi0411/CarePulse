"""
Đợt 1 Verification: Test Suite for Wave 1 REST Endpoints, Jev Router and 3 Hospital Paces.
"""
import os
import time
from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.clinical_domains.nursing.ward.service import ward
from core.domain.ports import Principal
from core.infrastructure.governance.identity import SECRET_ENV, HmacTokenVerifier

TEST_SECRET = "test-secret-" + "x" * 32
os.environ[SECRET_ENV] = TEST_SECRET

client = TestClient(app)


def bearer(role="doctor_order", user_id=None):
    who = Principal(user_id=user_id or f"u-{role}", role=role)
    return {"Authorization": f"Bearer {HmacTokenVerifier(TEST_SECRET.encode()).issue(who, 600)}"}


def test_stat_break_the_glass_endpoint():
    """Kiểm tra endpoint REST POST /api/v1/ward/patients/{cid}/orders/stat-break-the-glass."""
    client.get("/health")
    cid = "ca-01"
    # Warmup ward router & auth
    client.get(f"/api/v1/ward/patients/{cid}/orders", headers=bearer("doctor_order"))
    # Reset state to draft
    sheet = ward.sheet(cid)
    sheet["status"] = "draft"
    sheet["stat_break_the_glass"] = False
    sheet["post_audit_tickets"] = []

    t0 = time.perf_counter()
    resp = client.post(
        f"/api/v1/ward/patients/{cid}/orders/stat-break-the-glass",
        json={"reason": "Cấp cứu sốc nhiễm khuẩn ca đêm / Hour-1 Bundle"},
        headers=bearer("doctor_order", "dr-emergency-lead")
    )
    latency_ms = (time.perf_counter() - t0) * 1000

    assert resp.status_code == 200
    data = resp.json()
    assert latency_ms < 800, f"Độ trễ {latency_ms:.1f}ms vượt quá ngân sách 800ms"
    assert data["status"] == "official"
    assert data["stat_break_the_glass"] is True
    assert len(data.get("post_audit_tickets", [])) >= 1
    ticket = data["post_audit_tickets"][0]
    assert ticket["status"] == "PENDING"
    assert "Ceftriaxone" in ticket["drugs"]


def test_unified_chat_jev_routing_case_tools():
    """Kiểm tra Chat API định tuyến chuẩn xác tới CaseTools thông qua Global Jev Router."""
    # 1. Tra cứu tóm tắt ca
    resp_sum = client.post(
        "/api/v1/chat",
        json={
            "message": "Cho tôi xem tóm tắt ca bệnh này",
            "role": "doctor",
            "case_id": "ca-01"
        }
    )
    assert resp_sum.status_code == 200
    data_sum = resp_sum.json()
    assert data_sum["task"] == "case_summary"
    assert data_sum["view"] == "summary"
    assert "headline" in data_sum["data"]

    # 2. Soát an toàn thuốc ca bệnh
    resp_safe = client.post(
        "/api/v1/chat",
        json={
            "message": "Soát an toàn thuốc và tương tác cho ca này",
            "role": "pharmacist",
            "case_id": "ca-01"
        }
    )
    assert resp_safe.status_code == 200
    data_safe = resp_safe.json()
    assert data_safe["task"] == "case_safety"
    assert data_safe["view"] == "safety"
    assert "findings" in data_safe["data"]


def test_unified_chat_greeting_and_clarify():
    """Kiểm tra lời chào và cơ chế hỏi lại (clarify) khi yêu cầu chưa rõ ràng."""
    # 1. Greeting
    resp_greet = client.post(
        "/api/v1/chat",
        json={
            "message": "Xin chào bạn là ai",
            "role": "doctor"
        }
    )
    assert resp_greet.status_code == 200
    greet_data = resp_greet.json()
    assert greet_data["task"] == "greeting"
    assert "CarePulse" in greet_data["data"]["message"]

    # 2. Explicit clarify trigger via invalid/ambiguous prompt when task="clarify"
    resp_clarify = client.post(
        "/api/v1/chat",
        json={
            "message": "hôm nay có gì mới không nhỉ",
            "role": "doctor",
            "case_id": "ca-01",
            "task": "invalid_task_triggers_clarify"
        }
    )
    assert resp_clarify.status_code == 200
    clarify_data = resp_clarify.json()
    assert clarify_data["status"] == "clarify"
    assert "options" in clarify_data
    assert len(clarify_data["options"]) <= 3
