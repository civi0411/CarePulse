"""Knowledge Graph Orchestrator (Clean OOP — Knowledge Graph v3).

Điều phối tuần tự các `IKGBlockLoader` chuyên biệt để dựng đồ thị tri thức y khoa
NetworkX MultiDiGraph (0 nút mồ côi, < 250ms startup).
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Optional

import networkx as nx

from core.infrastructure.kg.loaders import (
    DiseaseCardGuidelineLoader,
    GraphIntegrityFinalizer,
    IKGBlockLoader,
    NursingKGLoader,
    OrderSetKGLoader,
    ParaclinicalTriggerLoader,
    PharmacyKGLoader,
    SymptomEvidenceLoader,
    SyndromeArchetypeKGLoader,
    TaxonomyAndSyndromeLoader,
)

logger = logging.getLogger("CarePulseKG")


class KnowledgeGraphOrchestrator:
    """Điều phối viên dựng đồ thị tri thức lâm sàng theo mô hình Block Loader OOP."""

    def __init__(self, loaders: Optional[List[IKGBlockLoader]] = None):
        self.loaders: List[IKGBlockLoader] = loaders or [
            PharmacyKGLoader(),
            NursingKGLoader(),
            SymptomEvidenceLoader(),
            TaxonomyAndSyndromeLoader(),
            SyndromeArchetypeKGLoader(),
            ParaclinicalTriggerLoader(),
            DiseaseCardGuidelineLoader(),
            OrderSetKGLoader(),
            GraphIntegrityFinalizer(),
        ]

    def build(self, knowledge_dir: str | Path = "knowledge") -> nx.MultiDiGraph:
        """Khởi tạo và nạp toàn bộ các khối tri thức vào đồ thị NetworkX."""
        base = Path(knowledge_dir)
        if not base.exists():
            base = Path(__file__).resolve().parents[3] / "knowledge"

        graph = nx.MultiDiGraph()
        for loader in self.loaders:
            loader.load(graph, base)

        validate_knowledge_graph(graph)
        logger.info(
            "Clinical Knowledge Graph v3 built cleanly: %d nodes, %d edges.",
            graph.number_of_nodes(),
            graph.number_of_edges(),
        )
        return graph


def build_knowledge_graph(knowledge_dir: str | Path = "knowledge") -> nx.MultiDiGraph:
    """Entry-point dựng Knowledge Graph (tương thích ngược với toàn bộ codebase)."""
    return KnowledgeGraphOrchestrator().build(knowledge_dir=knowledge_dir)


def validate_knowledge_graph(G: nx.MultiDiGraph) -> bool:
    """Kiểm tra tính toàn vẹn của Knowledge Graph."""
    assert G.number_of_nodes() > 100, f"Node count too low: {G.number_of_nodes()}"
    assert G.number_of_edges() > 150, f"Edge count too low: {G.number_of_edges()}"
    assert G.has_node("warfarin"), "Missing warfarin node"
    assert G.has_node("levofloxacin"), "Missing levofloxacin node"
    assert G.has_node("J18.9"), "Missing Pneumonia J18.9 node"
    assert G.has_node("1988-5"), "Missing CRP LOINC 1988-5 node"
    assert G.has_edge("warfarin", "levofloxacin"), "Missing warfarin-levofloxacin DDI edge"
    assert G.has_edge("J18.9", "symp-fever"), "Missing J18.9 -> symp-fever edge"
    assert G.has_edge("symp-fever", "1988-5"), "Missing symp-fever -> 1988-5 workup edge"

    required_relations = (
        "IV_INCOMPATIBLE_WITH",
        "MANAGED_BY_HUB",
        "PART_OF_CLUSTER",
        "CONFLICT_RESOLUTION",
        "CLS_TRIGGERS_ACTION",
        "LACTATION_RISK",
        "NOC_OUTCOME",
        "NANDA_INTERVENTION",
    )
    present_relations = {d.get("relation") for _, _, d in G.edges(data=True)}
    for rel in required_relations:
        assert rel in present_relations, f"Missing {rel} edges"

    if (Path("data") / "pharmacist" / "lookup" / "qd5948_ccd.json").resolve().exists():
        assert "BYT_5948_CONTRAINDICATED" in present_relations, "Missing BYT_5948_CONTRAINDICATED edges"

    for n, d in G.nodes(data=True):
        assert "node_type" in d, f"Node {n} missing node_type"
    return True
