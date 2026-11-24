"""Disease Card & Clinical Order Set Guideline Loader (IKGBlockLoader)."""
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

logger = logging.getLogger("CarePulseKG.DiseaseCardLoader")


class DiseaseCardGuidelineLoader(IKGBlockLoader):
    """Nạp toàn bộ Tier A Disease Cards (22+ thẻ bệnh) vào Knowledge Graph."""

    @property
    def block_name(self) -> str:
        return "disease_cards"

    def load(self, graph: nx.MultiDiGraph, base_path: Path) -> None:
        self._load_disease_cards(graph, base_path)

    def _load_disease_cards(self, G: nx.MultiDiGraph, base: Path) -> None:
        dc_dir = base / "doctor" / "disease_cards"
        if not dc_dir.exists() or not dc_dir.is_dir():
            return
        for card_path in sorted(dc_dir.glob("*.yaml")):
            try:
                with open(card_path, encoding="utf-8") as f:
                    card = yaml.load(f, Loader=SafeLoader) or {}
                code = str(card.get("condition_icd10") or "").strip().upper()
                if not code:
                    continue
                if code not in G:
                    G.add_node(code, node_type="Condition")

                card_ev = card.get("evidence", [])
                g_src = card.get("guideline_source_id") or (card_ev[0].get("source_id") if card_ev else None)
                if not g_src or (g_src == "src-by-cap-2020" and code != "J18.9"):
                    g_src = "src-by-cap-2020" if code == "J18.9" else "src-byt-inpatient-pathways-2026"

                G.nodes[code].update({
                    "name_vi": card.get("condition_name_vi", code),
                    "name_en": card.get("condition_name_en", code),
                    "must_not_miss": card.get("must_not_miss", False),
                    "evidence_status": "SOURCE_QUOTED",
                    "guideline_source_id": g_src,
                    "coverage_tier": "TIER_A_FULL_PATHWAY",
                    "syndrome_cluster": card.get("syndrome_cluster", G.nodes[code].get("syndrome_cluster", "")),
                    "card_path": str(card_path),
                })

                if g_src:
                    if not G.has_node(g_src):
                        G.add_node(g_src, node_type="GuidelineSource", source_id=g_src)
                    G.add_edge(code, g_src, key=f"EVID_{code}_{g_src}", relation="EVIDENCED_BY")

                for s_id in card.get("supporting_findings", {}).get("symptoms", []):
                    s_clean = str(s_id).strip().lower()
                    if s_clean:
                        if s_clean not in G:
                            G.add_node(s_clean, node_type="Symptom")
                        G.add_edge(code, s_clean, key=f"SYMP_{code}_{s_clean}", relation="PRESENTS_SYMPTOM", weight=0.9)

                for sec_name, items in card.get("prerequisite_workup", {}).items():
                    if isinstance(items, list):
                        for item in items:
                            loinc = item.get("loinc")
                            if loinc:
                                if loinc not in G:
                                    G.add_node(loinc, node_type="LabTest", name_vi=item.get("name", loinc))
                                G.add_edge(
                                    code, loinc,
                                    key="REQUIRES_PREREQUISITE_WORKUP",
                                    relation="REQUIRES_PREREQUISITE_WORKUP",
                                    order_code=item.get("order_code"),
                                    priority=item.get("priority", "STAT"),
                                    rationale=item.get("rationale", ""),
                                    pre_medication_mandatory=("stat" in sec_name or "before_anti" in sec_name),
                                )

                for group_key, grp_data in card.get("candidate_orders", {}).items():
                    if isinstance(grp_data, dict) and "regimen" in grp_data:
                        for med in grp_data.get("regimen", []):
                            drug_gen = str(med.get("drug_generic") or "").strip().lower()
                            if drug_gen:
                                if drug_gen not in G:
                                    G.add_node(drug_gen, node_type="Drug", name_en=drug_gen, name_vi=drug_gen)
                                G.add_edge(code, drug_gen, key="RECOMMENDS_INITIAL_ORDER", relation="RECOMMENDS_INITIAL_ORDER", group=group_key, route=med.get("route", "IV"), dose=med.get("dose", ""), frequency=med.get("frequency", ""), line=grp_data.get("line", "1st"))

                # NANDA / CP03 links from Disease Card
                nm = card.get("nursing_monitoring_orders") or {}
                if isinstance(nm, dict) and nm.get("nanda_code"):
                    nc = nm["nanda_code"]
                    if not G.has_node(nc):
                        G.add_node(nc, node_type="NANDADiagnosis", label=nm.get("nanda_label", nc))
                    G.add_edge(code, nc, key=f"NANDA_DC_{code}_{nc}", relation="TRIGGERS", monitoring_schedule=nm.get("monitoring_schedule", ""), procedure_id=nm.get("procedure_id", ""))
            except Exception as e:
                logger.warning("Error loading disease card %s: %s", card_path, e)

    def _load_order_sets(self, G: nx.MultiDiGraph, base: Path) -> None:
        order_sets_path = base / "doctor" / "clinical_order_sets.yaml"
        if not order_sets_path.exists():
            return
        try:
            with open(order_sets_path, encoding="utf-8") as f:
                os_data = yaml.load(f, Loader=SafeLoader) or {}
            for os_item in os_data.get("order_sets", []):
                code = str(os_item.get("icd10") or "").strip().upper()
                if not code:
                    continue
                if code not in G:
                    G.add_node(code, node_type="Condition")
                G.nodes[code].update({
                    "name_vi": os_item.get("condition_name_vi", code),
                    "name_en": os_item.get("condition_name_en", code),
                    "organ_system": os_item.get("organ_system", "GENERAL"),
                    "emergency_priority": os_item.get("emergency_priority", "ROUTINE"),
                    "has_order_set": True,
                })
                for w in os_item.get("prerequisite_workup", []):
                    w_code = w.get("code")
                    if w_code:
                        ntype = "ImagingFinding" if w.get("modality") in ("XRAY", "CT", "MRI", "ULTRASOUND", "ECG") else "LabTest"
                        if w_code not in G:
                            G.add_node(w_code, node_type=ntype, name_vi=w.get("name", w_code))
                        G.add_edge(code, w_code, key=f"REQ_WORKUP_{code}_{w_code}", relation="REQUIRES_PREREQUISITE_WORKUP", mandatory=w.get("mandatory", True), timing=w.get("timing", "STAT"), rationale=w.get("rationale", ""))
                for med in os_item.get("medications", []):
                    drug_str = str(med.get("drug") or "").strip().lower()
                    if drug_str:
                        if drug_str not in G:
                            G.add_node(drug_str, node_type="Drug", name_en=drug_str, name_vi=drug_str)
                        G.add_edge(code, drug_str, key=f"REC_ORDER_{code}_{drug_str[:20]}", relation="RECOMMENDS_INITIAL_ORDER", dose=med.get("dose", ""), route=med.get("route", "PO"), frequency=med.get("frequency", ""), rationale=med.get("rationale", ""), atc_code=med.get("atc_code", ""), is_high_alert=med.get("is_high_alert", False))
                nursing = os_item.get("nursing_profile", {})
                nanda_code = nursing.get("nanda_code")
                proc_id = nursing.get("procedure_id")
                if nanda_code:
                    if nanda_code not in G:
                        G.add_node(nanda_code, node_type="NANDADiagnosis", label=nursing.get("nanda_label", nanda_code))
                    G.add_edge(code, nanda_code, key=f"NANDA_{code}_{nanda_code}", relation="TRIGGERS", monitoring_schedule=nursing.get("monitoring_schedule", ""), positioning=nursing.get("positioning", ""), procedure_id=proc_id or "")
                    if proc_id:
                        if proc_id not in G:
                            G.add_node(proc_id, node_type="SOPProcedure", name_vi=proc_id)
                        G.add_edge(nanda_code, proc_id, key=f"SOP_{nanda_code}_{proc_id}", relation="EXECUTES_SOP")
        except Exception as e:
            logger.warning("Error loading clinical_order_sets.yaml: %s", e)

