"""Clinical Order Sets Knowledge Graph Block Loader (Clean OOP)."""
from __future__ import annotations

import logging
from pathlib import Path
import networkx as nx
import yaml

try:
    from yaml import CSafeLoader as SafeLoader
except ImportError:
    from yaml import SafeLoader

from core.infrastructure.kg.loaders.base import IKGBlockLoader

logger = logging.getLogger("OrderSetKGLoader")


class OrderSetKGLoader(IKGBlockLoader):
    """Loader nạp bộ y lệnh lâm sàng mẫu (Clinical Order Sets) vào Knowledge Graph."""

    @property
    def block_name(self) -> str:
        return "order_sets"

    def load(self, graph: nx.MultiDiGraph, base_path: Path) -> None:
        from core.infrastructure.kg.drug_normalizer import drug_normalizer

        order_sets_file = base_path / "doctor" / "clinical_order_sets.yaml"
        if not order_sets_file.exists():
            return

        try:
            with open(order_sets_file, encoding="utf-8") as f:
                data = yaml.load(f, Loader=SafeLoader) or {}
            for os_item in data.get("order_sets", []):
                code = str(os_item.get("icd10") or "").strip().upper()
                if not code:
                    continue
                if code not in graph:
                    graph.add_node(code, node_type="Condition")
                graph.nodes[code].update({
                    "name_vi": os_item.get("condition_name_vi", code),
                    "name_en": os_item.get("condition_name_en", code),
                    "organ_system": os_item.get("organ_system", "GENERAL"),
                    "emergency_priority": os_item.get("emergency_priority", "ROUTINE"),
                    "has_order_set": True,
                })
                self._add_workup_edges(graph, code, os_item)
                self._add_medication_edges(graph, code, os_item, drug_normalizer)
                self._add_nursing_edges(graph, code, os_item)
        except (OSError, yaml.YAMLError) as e:
            logger.warning("Failed loading clinical order sets: %s", e)

    @staticmethod
    def _add_workup_edges(G: nx.MultiDiGraph, code: str, os_item: dict) -> None:
        for w in os_item.get("prerequisite_workup", []) or os_item.get("workup", []):
            w_code = str(w.get("code") or w.get("loinc", "")).strip()
            if not w_code:
                continue
            ntype = "ImagingFinding" if w.get("modality") in ("XRAY", "CT", "MRI", "ULTRASOUND", "ECG") else "LabTest"
            if w_code not in G:
                G.add_node(w_code, node_type=ntype, name_vi=w.get("name", w_code), priority=w.get("timing", "ROUTINE"), prerequisite=w.get("mandatory", False))
            G.add_edge(code, w_code, key=f"REQ_WORKUP_{code}_{w_code}", relation="REQUIRES_PREREQUISITE_WORKUP", mandatory=w.get("mandatory", True), timing=w.get("timing", "STAT"), rationale=w.get("rationale", ""))
            G.add_edge(code, w_code, key="INCLUDES_ORDER", relation="INCLUDES_ORDER", order_type="WORKUP", priority=w.get("timing", "ROUTINE"), rationale=w.get("rationale", ""))

    @staticmethod
    def _add_medication_edges(G: nx.MultiDiGraph, code: str, os_item: dict, drug_normalizer: object) -> None:
        for med in os_item.get("medications", []) or os_item.get("treatment", []):
            raw_name = str(med.get("drug") or "").strip()
            if not raw_name:
                continue
            norm = drug_normalizer.normalize(raw_name)  # type: ignore[attr-defined]
            # Use DrugNormalizer canonical key (e.g. 'ceftriaxone', 'aspirin') to avoid creating duplicate raw+normalized nodes
            norm_drug = (
                str(norm.get("key") or "").lower()
                if norm.get("is_mapped") and norm.get("key")
                else str(norm.get("normalized_query") or raw_name.lower()).strip()
            )
            if norm_drug not in G:
                G.add_node(
                    norm_drug,
                    node_type="Drug",
                    name_en=norm.get("generic_name") or raw_name,
                    name_vi=norm.get("vietnamese_name") or raw_name,
                    atc_code=norm.get("atc_code") or med.get("atc_code", ""),
                )
            G.add_edge(
                code,
                norm_drug,
                key=f"REC_ORDER_{code}_{norm_drug[:20]}",
                relation="RECOMMENDS_INITIAL_ORDER",
                order_text=raw_name,
                dose=med.get("dose", ""),
                route=med.get("route", "PO"),
                frequency=med.get("frequency", ""),
                rationale=med.get("rationale", ""),
                atc_code=norm.get("atc_code") or med.get("atc_code", ""),
                is_high_alert=med.get("is_high_alert", False),
            )
            G.add_edge(
                code,
                norm_drug,
                key="INCLUDES_ORDER",
                relation="INCLUDES_ORDER",
                order_type="MEDICATION",
                route=med.get("route", "IV"),
                dose=med.get("dose", ""),
                frequency=med.get("frequency", ""),
            )

    @staticmethod
    def _add_nursing_edges(G: nx.MultiDiGraph, code: str, os_item: dict) -> None:
        nursing = os_item.get("nursing_profile") or {}
        nanda_code = nursing.get("nanda_code")
        proc_id = nursing.get("procedure_id")
        if not nanda_code:
            return
        if nanda_code not in G:
            G.add_node(nanda_code, node_type="NANDADiagnosis", label=nursing.get("nanda_label", nanda_code))
        G.add_edge(code, nanda_code, key=f"NANDA_{code}_{nanda_code}", relation="TRIGGERS", monitoring_schedule=nursing.get("monitoring_schedule", ""), positioning=nursing.get("positioning", ""), procedure_id=proc_id or "")
        G.add_edge(code, nanda_code, key="INCLUDES_ORDER", relation="INCLUDES_ORDER", order_type="NURSING", monitoring_schedule=nursing.get("monitoring_schedule", ""), procedure_id=proc_id or "")
        if proc_id:
            if proc_id not in G:
                G.add_node(proc_id, node_type="SOPProcedure", name_vi=proc_id)
            G.add_edge(nanda_code, proc_id, key=f"SOP_{nanda_code}_{proc_id}", relation="EXECUTES_SOP")
