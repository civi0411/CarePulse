"""Paraclinical, LOINC, Imaging Findings & CLS Triggers Loader (IKGBlockLoader)."""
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

logger = logging.getLogger("CarePulseKG.ParaclinicalLoader")


class ParaclinicalTriggerLoader(IKGBlockLoader):
    """Nạp LOINC Reference, Symptom/Condition Lab Edges, Imaging Findings (FIND_*) & CLS Triggers."""

    @property
    def block_name(self) -> str:
        return "paraclinical_and_triggers"

    def load(self, graph: nx.MultiDiGraph, base_path: Path) -> None:
        self._load_icd_indicated_labs_and_meds(graph, base_path)
        self._load_symptom_lab_edges(graph, base_path)
        self._load_condition_lab_edges(graph, base_path)
        self._load_loinc_catalogue(graph, base_path)
        self._load_imaging_findings(graph, base_path)
        self._load_cls_triggers(graph, base_path)

    def _load_icd_indicated_labs_and_meds(self, G: nx.MultiDiGraph, base: Path) -> None:
        path = base / "shared_standards" / "icd10_catalogue.yaml"
        if not path.exists():
            return
        with open(path, encoding="utf-8") as f:
            cat_data = yaml.load(f, Loader=SafeLoader) or {}
        for cat in cat_data.get("categories", []):
            cat_name = cat.get("category", "")
            for c in cat.get("codes", []):
                code = str(c.get("icd10") or "").strip().upper()
                if not code:
                    continue
                if code not in G:
                    G.add_node(code, node_type="Condition")
                G.nodes[code].update({
                    "category": cat_name,
                    "risk_scores": c.get("risk_scores", []),
                })
                for lab_code in c.get("indicated_labs", []):
                    loinc_str = str(lab_code).strip()
                    if loinc_str:
                        if loinc_str not in G:
                            G.add_node(loinc_str, node_type="LabTest")
                        G.add_edge(code, loinc_str, key="INDICATES_WORKUP", relation="INDICATES_WORKUP", priority="high", role="DIAGNOSTIC_INDICATED", rationale=f"Chỉ định xét nghiệm thường quy cho {c.get('title_vi', code)}")
                for med in c.get("recommended_antibiotics", []):
                    med_str = str(med).split("(")[0].strip()
                    med_key = med_str.replace("/", "-").lower() if "/" in med_str else med_str.lower()
                    if med_key:
                        if med_key not in G:
                            G.add_node(med_key, node_type="Drug", name_en=med_str, name_vi=med_str)
                        G.add_edge(code, med_key, key="RECOMMENDED_TREATMENT", relation="RECOMMENDED_TREATMENT", rationale=f"Phác đồ khuyến cáo ban đầu cho {c.get('title_vi', code)}")

    def _load_symptom_lab_edges(self, G: nx.MultiDiGraph, base: Path) -> None:
        path = base / "doctor" / "symptom_lab_edges.yaml"
        if not path.exists():
            return
        with open(path, encoding="utf-8") as f:
            sl_data = yaml.load(f, Loader=SafeLoader) or {}
        for group in sl_data.get("symptom_lab_edges", []):
            s_code = group["symptom_code"]
            if s_code not in G:
                G.add_node(s_code, node_type="Symptom", name_vi=group.get("symptom_vi"))
            for lab in group.get("indicated_labs", []):
                loinc = lab["loinc"]
                if loinc not in G:
                    G.add_node(loinc, node_type="LabTest", name=lab.get("test_name"))
                G.add_edge(s_code, loinc, key="INDICATES_WORKUP", relation="INDICATES_WORKUP", priority=lab.get("priority", "high"), role=lab.get("role", "MANDATORY_CONFIRM"), rationale=lab.get("rationale", ""))

    def _load_condition_lab_edges(self, G: nx.MultiDiGraph, base: Path) -> None:
        path = base / "doctor" / "condition_lab_edges.yaml"
        if not path.exists():
            return
        with open(path, encoding="utf-8") as f:
            cl_data = yaml.load(f, Loader=SafeLoader) or {}
        for item in cl_data.get("edges", []):
            cond = item["condition"].upper()
            loinc = item["lab_test"]
            if cond not in G:
                G.add_node(cond, node_type="Condition")
            if loinc not in G:
                G.add_node(loinc, node_type="LabTest")
            G.add_edge(cond, loinc, key="MONITORED_BY", relation="MONITORED_BY", frequency=item.get("frequency", "daily"), expected_trend=item.get("expected_trend", "stable"), rationale=item.get("clinical_rationale", ""))

    def _load_loinc_catalogue(self, G: nx.MultiDiGraph, base: Path) -> None:
        path = base / "shared_standards" / "loinc_reference_catalogue.yaml"
        if not path.exists():
            return
        with open(path, encoding="utf-8") as f:
            l_data = yaml.load(f, Loader=SafeLoader) or {}
        for item in l_data.get("loinc_catalog", []):
            loinc = item["loinc"]
            panel = item.get("panel")
            if loinc not in G:
                G.add_node(loinc, node_type="LabTest")
            G.nodes[loinc].update({
                "node_type": "LabTest",
                "name_en": item.get("name_en"),
                "name_vi": item.get("name_vi"),
                "panel": panel,
                "unit": item.get("unit"),
                "sanity_bounds": item.get("sanity_bounds", {}),
                "clinical_bounds": item.get("clinical_bounds", {}),
                "normal_min": item.get("clinical_bounds", {}).get("normal_min"),
                "normal_max": item.get("clinical_bounds", {}).get("normal_max"),
                "critical_high": item.get("clinical_bounds", {}).get("critical_high"),
                "critical_low": item.get("clinical_bounds", {}).get("critical_low"),
            })
            if panel:
                if panel not in G:
                    G.add_node(panel, node_type="LabPanel", name_vi=panel)
                G.add_edge(loinc, panel, key="PART_OF_PANEL", relation="PART_OF_PANEL")

    def _load_imaging_findings(self, G: nx.MultiDiGraph, base: Path) -> None:
        path = base / "shared_standards" / "imaging_findings.yaml"
        if not path.exists():
            return
        try:
            with open(path, encoding="utf-8") as f:
                img_data = yaml.load(f, Loader=SafeLoader) or {}
            for item in img_data.get("findings", []):
                code = str(item.get("code") or "").strip()
                if not code:
                    continue
                organ = item.get("organ_system", "RESPIRATORY")
                if code not in G:
                    G.add_node(
                        code,
                        node_type="ImagingFinding",
                        modality=item.get("modality", "XRAY"),
                        organ_system=organ,
                        severity=item.get("severity", "MILD"),
                        surgical_urgency=item.get("surgical_urgency", False),
                        title_en=item.get("title_en", code),
                        vi_aliases=item.get("vi_aliases", []),
                        source_id=item.get("source_id", ""),
                    )
                if organ:
                    organ_norm = organ.lower().strip()
                    if organ_norm not in G:
                        G.add_node(organ_norm, node_type="OrganSystem", name_vi=organ)
                    G.add_edge(code, organ_norm, key="AFFECTS_ORGAN", relation="AFFECTS_ORGAN")
        except Exception as e:
            logger.warning("Error loading imaging findings: %s", e)

    def _load_cls_triggers(self, G: nx.MultiDiGraph, base: Path) -> None:
        path = base / "shared_standards" / "cls_triggers.yaml"
        if not path.exists():
            return
        try:
            with open(path, encoding="utf-8") as f:
                cls_data = yaml.load(f, Loader=SafeLoader) or {}
            for tr in cls_data.get("cls_triggers", []):
                t_id = tr.get("trigger_id")
                f_code = tr.get("finding_code") or t_id
                action = tr.get("action", "WARN")
                if f_code not in G:
                    G.add_node(f_code, node_type="ImagingFinding", title_en=tr.get("title", f_code))
                target_node = tr.get("target_specialty") or f"ACTION_{action}"
                if target_node not in G:
                    G.add_node(target_node, node_type="ClinicalAction", action=action)
                G.add_edge(
                    f_code, target_node,
                    key=f"CLS_{f_code}_{target_node}",
                    relation="CLS_TRIGGERS_ACTION",
                    trigger_id=t_id,
                    action=action,
                    min_authority_tier=tr.get("min_authority_tier", "TIER_A"),
                    tier_c_action=tr.get("tier_c_action", "PENDING_CLINICIAN_CONFIRM"),
                    blocked_atc_codes=tr.get("blocked_atc_codes", []),
                    held_atc_codes=tr.get("held_atc_codes", []),
                    mandatory_orders=tr.get("mandatory_orders", []),
                    source_id=tr.get("source_id", ""),
                )
        except Exception as e:
            logger.warning("Error loading CLS triggers: %s", e)

