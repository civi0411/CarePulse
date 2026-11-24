"""Graph Integrity Finalizer & Canonical Drug Normalizer (IKGBlockLoader)."""
from __future__ import annotations

import logging
from pathlib import Path
import networkx as nx

from core.infrastructure.kg.loaders.base import IKGBlockLoader

logger = logging.getLogger("CarePulseKG.IntegrityFinalizer")


class GraphIntegrityFinalizer(IKGBlockLoader):
    """Chuẩn hóa ATC/SADMANS/High-Alert cho nút Drug và bảo đảm 0 nút mồ côi (orphan_nodes == 0)."""

    @property
    def block_name(self) -> str:
        return "graph_integrity_finalizer"

    def load(self, graph: nx.MultiDiGraph, base_path: Path) -> None:
        self._normalize_drugs(graph)
        self._connect_orphans(graph)

    def _normalize_drugs(self, G: nx.MultiDiGraph) -> None:
        try:
            from core.infrastructure.kg.drug_normalizer import DrugNormalizer
            for n, nd in list(G.nodes(data=True)):
                if nd.get("node_type") == "Drug":
                    norm = DrugNormalizer.normalize(n)
                    if norm and norm.get("is_mapped"):
                        for src_k, dst_k in (("atc_code", "atc_code"), ("drug_class", "therapeutic_class_vi"), ("generic_name", "generic_name")):
                            if norm.get(src_k) and not nd.get(dst_k):
                                nd[dst_k] = norm[src_k]
                    atc_val = str(nd.get("atc_code") or "").upper()
                    nd["is_sadmans"] = bool(
                        atc_val.startswith(("A10BB", "C09A", "C03", "A10BA02", "C09C", "M01A", "A10BK"))
                        or any(sm in n for sm in ("metformin", "furosemide", "spironolactone", "hydrochlorothiazide", "indapamide"))
                    )
                    nd["is_high_alert"] = bool(
                        atc_val.startswith(("A10A", "B01A", "N02A", "B05XA", "M03A", "L01"))
                        or any(ha in n for ha in ("insulin", "heparin", "enoxaparin", "warfarin", "morphine", "fentanyl", "potassium"))
                    )
        except Exception as e:
            logger.warning("Could not perform canonical normalization on Drug nodes: %s", e)

    def _connect_orphans(self, G: nx.MultiDiGraph) -> None:
        for n, nd in list(G.nodes(data=True)):
            if G.degree(n) == 0:
                ntype = nd.get("node_type", "Unknown")
                hub_id = f"ROOT_{ntype.upper()}"
                if hub_id not in G:
                    G.add_node(hub_id, node_type="TaxonomyRoot", name_vi=f"Nhóm {ntype}")
                G.add_edge(n, hub_id, key=f"ROOT_{n}", relation="CLASSIFIED_UNDER")

