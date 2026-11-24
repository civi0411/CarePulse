"""
Tests for Clinical Knowledge Graph Service & API Endpoints.
"""
import pytest
from fastapi.testclient import TestClient

from backend.app.presentation.main import app
from core.infrastructure.kg.service import kg_service

client = TestClient(app)

def test_kg_service_stats():
    """Kiểm tra thống kê đồ thị tri thức từ kg_service."""
    stats = kg_service.get_stats()
    assert stats["total_nodes"] > 400
    assert stats["total_edges"] > 450
    assert "Condition" in stats["node_types"]
    assert "Drug" in stats["node_types"]
    assert "LabTest" in stats["node_types"]
    assert "INTERACTS_WITH" in stats["edge_relations"]
    assert "PRESENTS_SYMPTOM" in stats["edge_relations"]

def test_kg_service_search_nodes():
    """Kiểm tra tìm kiếm node theo từ khóa và phân loại."""
    # Tìm warfarin
    drugs = kg_service.search_nodes(query="warfarin", node_type="Drug")
    assert len(drugs) >= 1
    assert drugs[0]["id"] == "warfarin"

    # Tìm Viêm phổi J18.9
    conds = kg_service.search_nodes(query="viêm phổi", node_type="Condition")
    assert len(conds) >= 1
    assert any("J18.9" in c["id"] for c in conds)

def test_kg_service_node_details():
    """Kiểm tra lấy chi tiết node và các cạnh lân cận."""
    # Chi tiết warfarin -> phải có cạnh INTERACTS_WITH sang levofloxacin
    detail = kg_service.get_node_details("warfarin")
    assert detail is not None
    assert detail["node_type"] == "Drug"
    out_targets = [e["target"] for e in detail["outgoing_edges"]]
    assert "levofloxacin" in out_targets

def test_kg_service_subgraph():
    """Kiểm tra trích xuất đồ thị con."""
    subgraph = kg_service.get_subgraph(focus_node="J18.9", depth=1, max_nodes=30)
    assert subgraph["total_nodes"] > 5
    assert subgraph["total_edges"] > 5
    node_ids = [n["id"] for n in subgraph["nodes"]]
    assert "J18.9" in node_ids

def test_kg_service_patient_subgraph():
    """Kiểm tra đồ thị cá thể hóa ca bệnh Nguyễn Văn An (J18.9 + Warfarin + Levofloxacin)."""
    p_graph = kg_service.get_patient_clinical_subgraph(
        symptoms=["sốt", "ho", "khó thở"],
        condition_icd="J18.9",
        active_meds=["Warfarin"],
        proposed_drug="Levofloxacin"
    )
    assert p_graph["total_nodes"] > 0
    node_ids = [n["id"] for n in p_graph["nodes"]]
    assert "J18.9" in node_ids
    assert "warfarin" in node_ids
    assert "levofloxacin" in node_ids

def test_api_kg_stats():
    """Kiểm tra API GET /api/v1/kg/stats."""
    resp = client.get("/api/v1/kg/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_nodes"] >= 450
    assert data["total_edges"] >= 500

def test_api_kg_nodes_search():
    """Kiểm tra API GET /api/v1/kg/nodes."""
    resp = client.get("/api/v1/kg/nodes?q=crp&limit=5")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["nodes"]) >= 1

def test_api_kg_node_detail():
    """Kiểm tra API GET /api/v1/kg/nodes/{node_id}."""
    resp = client.get("/api/v1/kg/nodes/J18.9")
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == "J18.9"
    assert data["node_type"] == "Condition"

def test_api_kg_subgraph():
    """Kiểm tra API GET /api/v1/kg/subgraph."""
    resp = client.get("/api/v1/kg/subgraph?focus=J18.9&depth=1")
    assert resp.status_code == 200
    data = resp.json()
    assert "nodes" in data
    assert "edges" in data
    assert len(data["nodes"]) > 0

def test_api_kg_patient_subgraph():
    """Kiểm tra API POST /api/v1/kg/patient-subgraph."""
    payload = {
        "symptoms": ["Sốt", "Khó thở"],
        "condition_icd": "J18.9",
        "active_meds": ["Warfarin"],
        "proposed_drug": "Levofloxacin"
    }
    resp = client.post("/api/v1/kg/patient-subgraph", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["nodes"]) >= 3


def test_api_kg_iv_incompatibility():
    """Kiểm tra API GET /api/v1/kg/iv-incompatibility."""
    # Neonate
    resp = client.get("/api/v1/kg/iv-incompatibility?drug_a=ceftriaxone&drug_b=calcium&age_days=10")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["incompatibilities"]) >= 1
    assert data["incompatibilities"][0]["severity"] == "CRITICAL"
    assert data["incompatibilities"][0]["is_neonate"] is True

    # Adult
    resp = client.get("/api/v1/kg/iv-incompatibility?drug_a=ceftriaxone&drug_b=calcium&age_days=300")
    assert resp.status_code == 200
    data = resp.json()
    assert data["incompatibilities"][0]["severity"] == "WARNING"
    assert data["incompatibilities"][0]["is_neonate"] is False


def test_api_kg_lactation_risk():
    """Kiểm tra API GET /api/v1/kg/lactation-risk/{drug_name}."""
    resp = client.get("/api/v1/kg/lactation-risk/aloe")
    assert resp.status_code == 200
    data = resp.json()
    assert data["risk_level"] == "CONTRAINDICATED"

    # Non-existent drug
    resp_404 = client.get("/api/v1/kg/lactation-risk/unknown_drug_xyz")
    assert resp_404.status_code == 404


def test_api_kg_hub_cluster():
    """Kiểm tra API GET /api/v1/kg/hub-cluster/{icd_code}."""
    resp = client.get("/api/v1/kg/hub-cluster/I21.9")
    assert resp.status_code == 200
    data = resp.json()
    assert any(h["hub_id"] == "cardiology" for h in data["hubs"])


def test_api_kg_nanda_care_plan():
    """Kiểm tra API GET /api/v1/kg/nanda/{nanda_id}."""
    resp = client.get("/api/v1/kg/nanda/00031")
    assert resp.status_code == 200
    data = resp.json()
    assert data["nanda_id"] == "00031"
    assert len(data["noc_outcomes"]) >= 1
    assert len(data["nic_interventions"]) >= 1


def test_api_kg_contraindicated():
    """Kiểm tra API GET /api/v1/kg/contraindicated/{drug_name}."""
    resp = client.get("/api/v1/kg/contraindicated/ketorolac")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["contraindications"]) >= 5
    partners = [c["contraindicated_partner"] for c in data["contraindications"]]
    assert "aceclofenac" in partners


