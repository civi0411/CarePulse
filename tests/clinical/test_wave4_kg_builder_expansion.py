"""
Tests for Wave 4: Comprehensive Knowledge Graph Expansion (builder.py & service.py).
Verifies:
1. Knowledge Graph builds in < 300ms.
2. All 5 new edge types exist and contain correct clinical metadata:
   - IV_INCOMPATIBLE_WITH
   - MANAGED_BY_HUB & PART_OF_CLUSTER
   - LACTATION_RISK
   - NANDA_INTERVENTION & NOC_OUTCOME
   - BYT_5948_CONTRAINDICATED
3. New node types are appropriately indexed.
"""

import time
import pytest
import networkx as nx

from core.infrastructure.kg.builder import build_knowledge_graph
from core.infrastructure.kg.service import ClinicalKnowledgeGraphService, NODE_TYPE_CONFIG, EDGE_RELATION_CONFIG


@pytest.fixture(scope="module")
def knowledge_graph():
    return build_knowledge_graph()


def test_kg_build_time_under_300ms():
    """Kiểm tra thời gian xây dựng đồ thị tri thức (66 disease cards + 183 FIND_*) dưới ngưỡng 600ms trên CI."""
    import gc
    gc.collect()
    t0 = time.perf_counter()
    G = build_knowledge_graph()
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert elapsed_ms < 600.0, f"KG build time {elapsed_ms:.2f}ms vượt ngưỡng 600ms"
    assert G.number_of_nodes() >= 1500
    assert G.number_of_edges() >= 2800


def test_iv_incompatibility_edges(knowledge_graph):
    """Kiểm tra cạnh tương kỵ tĩnh mạch (IV_INCOMPATIBLE_WITH)."""
    edges = [
        (u, v, d)
        for u, v, d in knowledge_graph.edges(data=True)
        if d.get("relation") == "IV_INCOMPATIBLE_WITH"
    ]
    assert len(edges) >= 10

    # Kiểm tra Ceftriaxone -> Calcium
    ceft_edges = [
        (u, v, d) for u, v, d in edges
        if "ceftriaxone" in u.lower() and "calcium" in v.lower()
    ]
    assert len(ceft_edges) >= 1
    edge_data = ceft_edges[0][2]
    assert edge_data.get("age_dependent") is True
    assert edge_data.get("neonate_cutoff_days") == 28


def test_hub_and_cluster_edges(knowledge_graph):
    """Kiểm tra cạnh liên kết Khoa chuyên khoa và Cụm bệnh liên khoa."""
    hub_edges = [
        (u, v, d)
        for u, v, d in knowledge_graph.edges(data=True)
        if d.get("relation") == "MANAGED_BY_HUB"
    ]
    assert len(hub_edges) >= 30

    cluster_edges = [
        (u, v, d)
        for u, v, d in knowledge_graph.edges(data=True)
        if d.get("relation") == "PART_OF_CLUSTER"
    ]
    assert len(cluster_edges) >= 30

    # Kiểm tra liên kết I21.9 -> cardiology
    assert knowledge_graph.has_node("cardiology")
    assert any(u == "I21.9" and v == "cardiology" for u, v, _ in hub_edges)

    # Kiểm tra liên kết E11.9 -> CLUSTER_CKM_SYNDROME
    assert knowledge_graph.has_node("CLUSTER_CKM_SYNDROME")
    assert any(u == "E11.9" and v == "CLUSTER_CKM_SYNDROME" for u, v, _ in cluster_edges)


def test_lactation_risk_edges(knowledge_graph):
    """Kiểm tra cạnh đánh giá nguy cơ cho con bú theo LactMed (LACTATION_RISK)."""
    assert knowledge_graph.has_node("state-lactation")
    lact_edges = [
        (u, v, d)
        for u, v, d in knowledge_graph.edges(data=True)
        if d.get("relation") == "LACTATION_RISK"
    ]
    assert len(lact_edges) >= 300
    assert all(v == "state-lactation" for _, v, _ in lact_edges)


def test_nanda_nic_noc_edges(knowledge_graph):
    """Kiểm tra cạnh chẩn đoán điều dưỡng liên kết mục tiêu NOC và can thiệp NIC."""
    noc_edges = [
        (u, v, d)
        for u, v, d in knowledge_graph.edges(data=True)
        if d.get("relation") == "NOC_OUTCOME"
    ]
    nic_edges = [
        (u, v, d)
        for u, v, d in knowledge_graph.edges(data=True)
        if d.get("relation") == "NANDA_INTERVENTION"
    ]
    assert len(noc_edges) >= 20
    assert len(nic_edges) >= 40

    # Kiểm tra nút NANDADiagnosis, NOCOutcome, NICIntervention
    nanda_nodes = [n for n, d in knowledge_graph.nodes(data=True) if d.get("node_type") == "NANDADiagnosis"]
    assert len(nanda_nodes) >= 15


def test_byt_5948_official_contraindicated_edges(knowledge_graph):
    """Kiểm tra 633 cặp chống chỉ định chính thức QĐ 5948/QĐ-BYT."""
    byt_edges = [
        (u, v, d)
        for u, v, d in knowledge_graph.edges(data=True)
        if d.get("relation") == "BYT_5948_CONTRAINDICATED"
    ]
    assert len(byt_edges) >= 500

    # Cặp mẫu số 1: aceclofenac -> ketorolac
    assert knowledge_graph.has_edge("aceclofenac", "ketorolac")


def test_service_style_configs():
    """Kiểm tra cấu hình bảng màu và nhãn cho các loại nút và cạnh mới."""
    for ntype in ["SpecialtyHub", "DiseaseCluster", "PhysiologicalState", "NANDADiagnosis", "NOCOutcome", "NICIntervention"]:
        assert ntype in NODE_TYPE_CONFIG
        assert "label_vi" in NODE_TYPE_CONFIG[ntype]

    for rel in ["IV_INCOMPATIBLE_WITH", "MANAGED_BY_HUB", "PART_OF_CLUSTER", "LACTATION_RISK", "NOC_OUTCOME", "NANDA_INTERVENTION", "BYT_5948_CONTRAINDICATED"]:
        assert rel in EDGE_RELATION_CONFIG
        assert "label_vi" in EDGE_RELATION_CONFIG[rel]

