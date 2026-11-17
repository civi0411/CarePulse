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
    assert "diagnostic.ddx" in data["agents"]
    assert "therapeutic.order_builder" in data["agents"]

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

def test_gate_approval_api():
    payload = {
        "actor_role": "attending_physician",
        "actor_id": "bs_an_01",
        "payload": {"encounter_id": "enc-001"}
    }
    response = client.post("/api/v1/gates/GATE_3/approve", json=payload)
    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert response.json()["gate"]["status"] == "APPROVED"

def test_events_query_api():
    response = client.get("/api/v1/events")
    assert response.status_code == 200
    assert "total" in response.json()
    assert "events" in response.json()
