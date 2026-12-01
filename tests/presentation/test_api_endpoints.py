"""
FastAPI Endpoints Integration Tests.
Kiểm tra các route API phục vụ Workstation và Agent System.
"""
from fastapi.testclient import TestClient

from backend.app.presentation.main import app

client = TestClient(app)

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_list_agents_api():
    response = client.get("/api/v1/agents")
    assert response.status_code == 200
    data = response.json()
    assert "agents" in data
    assert len(data["agents"]) == 8
    assert "diagnostic.ddx" in data["agents"]
    assert "therapeutic.order_builder" in data["agents"]
    assert "nurse.procedure_assistant" in data["agents"]
    assert "pharmacist.safety_consultant" in data["agents"]
    assert "nurse.care_note_drafter" in data["agents"]

def test_run_agent_api():
    context_payload = {
        "patient_id": "V2611-0042",
        "encounter_id": "enc-001",
        "age": 67,
        "symptoms": ["Sốt", "Khó thở"],
        "vitals": {"temp": 38.5, "rr": 24, "sbp": 120, "dbp": 80, "spo2": 94},
        "lab_results": {"crp": 86.0, "wbc": 14.2, "egfr": 48.0, "bun": 6.8}
    }
    response = client.post("/api/v1/agents/diagnostic.ddx/run", json=context_payload)
    assert response.status_code == 200
    res_data = response.json()
    assert res_data["agent_id"] == "diagnostic.ddx"
    assert "primary_diagnosis" in res_data["data"]

    # Test chạy Pharmacist Consultant Agent qua generic run API
    resp_pharm = client.post(
        "/api/v1/agents/pharmacist.safety_consultant/run",
        json={**context_payload, "active_medications": ["Warfarin"], "proposed_orders": [{"thuoc": "Levofloxacin"}]}
    )
    assert resp_pharm.status_code == 200
    pharm_data = resp_pharm.json()
    assert pharm_data["agent_id"] == "pharmacist.safety_consultant"
    assert pharm_data["status"] == "blocked"  # Warfarin + Levofloxacin DDI critical block


def test_workflow_step_api():
    payload = {
        "stage": "diagnosis",
        "context": {
            "patient_id": "V2611-0042",
            "age": 67,
            "vitals": {"temp": 38.5, "rr": 22, "sbp": 120, "dbp": 80, "spo2": 95},
            "lab_results": {"crp": 86.0}
        }
    }
    response = client.post("/api/v1/workflow/step", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["stage"] == "diagnosis"
    assert data["gate_id"] == "GATE_3"

def test_gate_approval_api(bearer_headers):
    payload = {"payload": {"encounter_id": "enc-001"}}
    response = client.post(
        "/api/v1/gates/GATE_3/approve",
        json=payload,
        headers=bearer_headers("attending_physician", "bs_an_01"),
    )
    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["gate"]["status"] == "APPROVED"

def test_events_query_api():
    response = client.get("/api/v1/events")
    assert response.status_code == 200
    assert "total" in response.json()
    assert "events" in response.json()

def test_care_plans_list_api():
    response = client.get("/api/v1/care-plans")
    assert response.status_code == 200
    data = response.json()
    assert "procedures" in data
    assert len(data["procedures"]) == 21

def test_care_plan_detail_api():
    response = client.get("/api/v1/care-plans/qt01")
    assert response.status_code == 200
    data = response.json()
    assert data["chan_doan_count"] == 8
    assert "quy_trinh" in data
    assert len(data["chan_doan"]) == 8

def test_care_plan_search_api():
    response = client.get("/api/v1/care-plans/search?q=phù phổi cấp&limit=3")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] > 0
    assert len(data["chunks"]) <= 3

def test_api_safety_shield_endpoints():
    # 1. Test Levofloxacin + Warfarin (Critical DDI + Renal warning)
    res1 = client.post("/api/v1/safety/check", json={
        "proposed_drug": "Levofloxacin",
        "active_meds": ["Warfarin 2mg"],
        "egfr": 48.0,
        "allergies": []
    })
    assert res1.status_code == 200
    d1 = res1.json()
    assert d1["is_safe_to_prescribe"] is False
    assert len(d1["drug_safety"]["hard_blocks"]) > 0

    # 2. Test Ceftriaxone + Warfarin (Safe drug + Cross allergy warning)
    res2 = client.post("/api/v1/safety/check", json={
        "proposed_drug": "Ceftriaxone",
        "active_meds": ["Warfarin 2mg"],
        "allergies": ["Penicillin"]
    })
    assert res2.status_code == 200
    d2 = res2.json()
    assert d2["is_safe_to_prescribe"] is True
    assert len(d2["allergy_safety"]["warnings"]) > 0

    # 3. Test Amoxicillin + Penicillin allergy (Direct Block)
    res3 = client.post("/api/v1/safety/check", json={
        "proposed_drug": "Amoxicillin",
        "active_meds": [],
        "allergies": ["Penicillin"]
    })
    assert res3.status_code == 200
    d3 = res3.json()
    assert d3["is_safe_to_prescribe"] is False
    assert len(d3["allergy_safety"]["blocks"]) > 0
