"""Symptom & Clinical Evidence Block Loader (IKGBlockLoader)."""
from __future__ import annotations

import json
import logging
from pathlib import Path
import networkx as nx
import yaml

try:
    from yaml import CSafeLoader as SafeLoader
except ImportError:
    from yaml import SafeLoader

from core.infrastructure.kg.loaders.base import IKGBlockLoader

logger = logging.getLogger("CarePulseKG.SymptomLoader")


class SymptomEvidenceLoader(IKGBlockLoader):
    """Nạp 204 Evidence roots, symptom_disease_matching, clinical_evidences & clinical_conditions."""

    @property
    def block_name(self) -> str:
        return "symptom_and_evidence"

    def load(self, graph: nx.MultiDiGraph, base_path: Path) -> None:
        self._load_evidence_bridge(graph, base_path)
        self._load_symptom_disease_matching(graph, base_path)
        self._load_localized_evidences(graph, base_path)
        self._load_localized_conditions(graph, base_path)

    def _load_evidence_bridge(self, G: nx.MultiDiGraph, base: Path) -> None:
        path = base / "shared_standards" / "symptom_evidence_bridge.yaml"
        if not path.exists():
            return
        with open(path, encoding="utf-8") as f:
            bridge_data = yaml.load(f, Loader=SafeLoader) or {}
        for item in bridge_data.get("evidences", []):
            code = item["evidence_code"]
            can_id = item.get("canonical_id")
            G.add_node(
                code,
                node_type="Evidence",
                canonical_id=can_id,
                kind=item.get("kind", "SYMPTOM"),
                data_type=item.get("data_type", "B"),
                name_vi=item.get("name_vi"),
                name_en=item.get("name_en"),
                question_vi=item.get("question_vi"),
                question_en=item.get("question_en"),
                default_value=item.get("default_value"),
            )
            if can_id:
                if can_id not in G:
                    G.add_node(can_id, node_type="Symptom")
                G.add_edge(code, can_id, key="MAPS_TO_CANONICAL", relation="MAPS_TO_CANONICAL")
            else:
                if "ANTECEDENT_RISK_FACTOR" not in G:
                    G.add_node("ANTECEDENT_RISK_FACTOR", node_type="EvidenceCategory", name_vi="Yếu tố nguy cơ nền")
                G.add_edge(code, "ANTECEDENT_RISK_FACTOR", key="CATEGORIZED_AS", relation="CATEGORIZED_AS")

    def _load_symptom_disease_matching(self, G: nx.MultiDiGraph, base: Path) -> None:
        path = base / "doctor" / "symptom_disease_matching.yaml"
        if not path.exists():
            return
        with open(path, encoding="utf-8") as f:
            sd_data = yaml.load(f, Loader=SafeLoader) or {}
        for cond in sd_data.get("conditions", []):
            icd = cond["icd10"].upper()
            G.add_node(
                icd,
                node_type="Condition",
                name_en=cond.get("condition_name_en"),
                name_vi=cond.get("condition_name_vi"),
                category=cond.get("category"),
                coverage_tier=cond.get("coverage_tier", "TIER_B_DDX_WORKUP"),
                severity_tier=cond.get("severity_tier", 3),
                must_not_miss=cond.get("must_not_miss", False),
                curb65_applicable=cond.get("curb65_applicable", False),
            )
            for s in cond.get("cardinal_symptoms", []):
                s_code = s["code"]
                if s_code not in G:
                    G.add_node(s_code, node_type="Symptom", name_en=s.get("symptom_en"), name_vi=s.get("symptom_vi"))
                G.add_edge(icd, s_code, key="PRESENTS_SYMPTOM", relation="PRESENTS_SYMPTOM", weight=s.get("weight", 0.8))
            for ddx_icd in cond.get("differential_diagnoses", []):
                ddx_clean = ddx_icd.upper()
                if ddx_clean not in G:
                    G.add_node(ddx_clean, node_type="Condition")
                G.add_edge(icd, ddx_clean, key="HAS_CANDIDATE_DDX", relation="HAS_CANDIDATE_DDX")

    def _load_localized_evidences(self, G: nx.MultiDiGraph, base: Path) -> None:
        evs_path = base / "doctor" / "clinical_evidences.json"
        if not evs_path.exists():
            return
        with open(evs_path, encoding="utf-8") as f:
            evs = json.load(f)
        for k, item in evs.items():
            cat = item.get("category", "TRIEU_CHUNG")
            ntype = "Antecedent" if cat == "TIEN_SU" or item.get("is_antecedent") else "Symptom"
            if k not in G:
                G.add_node(k, node_type=ntype)
            G.nodes[k].update({
                "node_type": ntype,
                "code": k,
                "name_vi": item.get("label_vi"),
                "question_vi": item.get("question_vi"),
                "question_en": item.get("question_en"),
                "category": cat,
                "data_type": item.get("data_type", "B"),
            })
            cat_norm = f"CAT_{cat}"
            if cat_norm not in G:
                G.add_node(cat_norm, node_type="EvidenceCategory", name_vi=cat)
            G.add_edge(k, cat_norm, key="CATEGORIZED_AS", relation="CATEGORIZED_AS")

    def _load_localized_conditions(self, G: nx.MultiDiGraph, base: Path) -> None:
        conds_path = base / "doctor" / "clinical_conditions.json"
        if not conds_path.exists():
            return
        with open(conds_path, encoding="utf-8") as f:
            conds = json.load(f)
        for _, item in conds.items():
            icd = str(item.get("icd10") or "").strip().upper()
            if not icd:
                continue
            if icd not in G:
                G.add_node(icd, node_type="Condition")
            spec = item.get("specialty")
            G.nodes[icd].update({
                "node_type": "Condition",
                "name_vi": item.get("name_vi"),
                "name_en": item.get("condition_en"),
                "specialty": spec,
                "typical_disposition": item.get("typical_disposition"),
                "must_not_miss": item.get("must_not_miss", False),
                "red_flags": item.get("red_flags", []),
                "prerequisite_tests": item.get("prerequisite_tests", []),
                "severity_score": item.get("severity_score", 2),
            })
            if spec:
                spec_norm = spec.lower().strip()
                if spec_norm not in G:
                    G.add_node(spec_norm, node_type="MedicalSpecialty", name_vi=spec)
                G.add_edge(icd, spec_norm, key="BELONGS_TO_SPECIALTY", relation="BELONGS_TO_SPECIALTY")

