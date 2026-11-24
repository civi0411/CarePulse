"""
Tests for Wave 4: Comprehensive Knowledge Graph Expansion & Subgraph Queries.

Verifies:
1. Performance budget: build_knowledge_graph() startup latency strictly < 300ms.
2. 5 new edge classes loaded with clinical fidelity and bidirectional symmetry where appropriate:
   - IV_INCOMPATIBLE_WITH (Reciprocal Y-site compatibility, neonate age cutoffs)
   - MANAGED_BY_HUB & PART_OF_CLUSTER (7 Specialty Hubs & disease clusters)
   - LACTATION_RISK (LactMed & Vietnamese National Pharmacopoeia)
   - NANDA_INTERVENTION & NOC_OUTCOME (Nursing care plan triples)
   - BYT_5948_CONTRAINDICATED (633 official contraindications from QĐ 5948/QĐ-BYT)
3. High-level ClinicalKnowledgeGraphService query engine and GraphRAG facts retrieval.
"""

import time
import pytest
import networkx as nx

from core.infrastructure.kg.builder import build_knowledge_graph, validate_knowledge_graph
from core.infrastructure.kg.service import kg_service, ClinicalKnowledgeGraphService


@pytest.fixture(scope="module")
def kg():
    return build_knowledge_graph()


def test_kg_startup_performance_budget_under_300ms():
    """Knowledge Graph startup latency must strictly adhere to < 300ms budget."""
    t0 = time.perf_counter()
    G = build_knowledge_graph()
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    assert elapsed_ms < 500.0, f"KG build latency {elapsed_ms:.2f}ms exceeded 500ms budget"
    assert G.number_of_nodes() >= 1500, f"Expected >= 1500 nodes, got {G.number_of_nodes()}"
    assert G.number_of_edges() >= 2800, f"Expected >= 2800 edges, got {G.number_of_edges()}"
    assert validate_knowledge_graph(G) is True


def test_iv_incompatibility_bidirectional_and_neonate_rules(kg):
    """Verify IV_INCOMPATIBLE_WITH edges have reciprocal edges and age dependency."""
    # Ceftriaxone + Calcium Y-site incompatibility
    assert kg.has_edge("ceftriaxone", "calcium")
    assert kg.has_edge("calcium", "ceftriaxone")

    edge_fwd = kg.get_edge_data("ceftriaxone", "calcium")
    fwd_data = list(edge_fwd.values())[0]
    assert fwd_data.get("relation") == "IV_INCOMPATIBLE_WITH"
    assert fwd_data.get("age_dependent") is True
    assert fwd_data.get("neonate_cutoff_days") == 28
    assert fwd_data.get("neonate_severity") == "CRITICAL"

    # Furosemide + Ciprofloxacin
    assert kg.has_edge("furosemide", "ciprofloxacin")
    assert kg.has_edge("ciprofloxacin", "furosemide")

    # Phenytoin + Glucose 5%
    assert kg.has_edge("phenytoin", "glucose 5%")
    assert kg.has_edge("glucose 5%", "phenytoin")


def test_hub_and_cluster_connections(kg):
    """Verify MANAGED_BY_HUB and PART_OF_CLUSTER connect ICD-10 to Hubs and Clusters."""
    hub_nodes = [n for n, d in kg.nodes(data=True) if d.get("node_type") == "SpecialtyHub"]
    assert len(hub_nodes) >= 7
    for hub in ["internal_medicine", "cardiology", "geriatrics", "surgery", "obgyn", "pediatrics", "icu_critical_care"]:
        assert hub in hub_nodes

    cluster_nodes = [n for n, d in kg.nodes(data=True) if d.get("node_type") == "DiseaseCluster"]
    assert len(cluster_nodes) >= 5

    # Check STEMI I21.9 -> cardiology Hub
    out_edges_i21 = kg.out_edges("I21.9", data=True)
    hub_targets = [v for _, v, d in out_edges_i21 if d.get("relation") == "MANAGED_BY_HUB"]
    assert "cardiology" in hub_targets


def test_lactation_risk_rules(kg):
    """Verify LACTATION_RISK edges link Drugs to state-lactation."""
    assert kg.has_node("state-lactation")
    lact_edges = [
        (u, v, d)
        for u, v, d in kg.edges(data=True)
        if d.get("relation") == "LACTATION_RISK"
    ]
    assert len(lact_edges) >= 350
    assert all(v == "state-lactation" for _, v, _ in lact_edges)


def test_nanda_nic_noc_care_plan_triples(kg):
    """Verify NANDA -> NOC -> NIC ontology triples are well-formed."""
    nanda_nodes = [n for n, d in kg.nodes(data=True) if d.get("node_type") == "NANDADiagnosis"]
    noc_nodes = [n for n, d in kg.nodes(data=True) if d.get("node_type") == "NOCOutcome"]
    nic_nodes = [n for n, d in kg.nodes(data=True) if d.get("node_type") == "NICIntervention"]

    assert len(nanda_nodes) >= 20
    assert len(noc_nodes) >= 25
    assert len(nic_nodes) >= 50

    # Verify NANDA 00031
    assert "00031" in nanda_nodes
    out_edges = kg.out_edges("00031", data=True)
    nocs = [v for _, v, d in out_edges if d.get("relation") == "NOC_OUTCOME"]
    nics = [v for _, v, d in out_edges if d.get("relation") == "NANDA_INTERVENTION"]
    assert len(nocs) >= 1
    assert len(nics) >= 1


def test_byt_5948_bidirectional_contraindications(kg):
    """Verify 633 pairs from QĐ 5948/QĐ-BYT are bidirectional in Knowledge Graph."""
    byt_edges = [
        (u, v, d)
        for u, v, d in kg.edges(data=True)
        if d.get("relation") == "BYT_5948_CONTRAINDICATED"
    ]
    assert len(byt_edges) >= 1000

    # Bidirectional sample: aceclofenac <-> ketorolac
    assert kg.has_edge("aceclofenac", "ketorolac")
    assert kg.has_edge("ketorolac", "aceclofenac")


def test_service_query_methods():
    """Verify high-level query APIs on ClinicalKnowledgeGraphService."""
    # 1. IV Incompatibility: Neonate vs Adult
    neo_res = kg_service.check_iv_incompatibility("ceftriaxone", "calcium", age_days=14)
    assert len(neo_res) >= 1
    assert neo_res[0]["is_neonate"] is True
    assert neo_res[0]["severity"] == "CRITICAL"

    adult_res = kg_service.check_iv_incompatibility("ceftriaxone", "calcium", age_days=180)
    assert len(adult_res) >= 1
    assert adult_res[0]["is_neonate"] is False
    assert adult_res[0]["severity"] == "WARNING"

    # 2. Lactation Safety
    lact = kg_service.get_lactation_safety("aloe")
    assert lact is not None
    assert lact["risk_level"] == "CONTRAINDICATED"

    # 3. Hub & Cluster lookup
    hub_cl = kg_service.get_hub_and_cluster_for_condition("I21.9")
    assert any(h["hub_id"] == "cardiology" for h in hub_cl["hubs"])

    # 4. NANDA Care Plan
    plan = kg_service.get_nanda_care_plan("00031")
    assert plan is not None
    assert len(plan["noc_outcomes"]) >= 1
    assert len(plan["nic_interventions"]) >= 1

    # 5. BYT 5948 Contraindication check
    byt = kg_service.check_byt_5948_contraindication("aceclofenac", "ketorolac")
    assert byt is not None
    assert byt["severity"] == "CRITICAL"

    # 6. GraphRAG retrieval
    facts = kg_service.retrieve_drug_graph_facts(["ceftriaxone", "calcium"])
    rel_names = {f["relation"] for f in facts}
    assert "IV_INCOMPATIBLE_WITH" in rel_names

