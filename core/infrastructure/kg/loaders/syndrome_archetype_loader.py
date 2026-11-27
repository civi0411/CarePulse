"""SyndromeArchetypeKGLoader — nạp 30 Clinical Syndrome Archetypes vào Knowledge Graph."""
from __future__ import annotations

import logging
from pathlib import Path

import networkx as nx

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None  # type: ignore[assignment]

from core.infrastructure.kg.loaders.base import IKGBlockLoader

logger = logging.getLogger("SyndromeArchetypeLoader")

# Ánh xạ 30 syndrome_id thực tế trong knowledge/doctor/syndrome_archetypes.yaml sang mã ICD-10
_SYNDROME_TO_ICD: dict[str, list[str]] = {
    "syn-asthma-attack": ["J45.9"],
    "syn-aecopd": ["J44.1"],
    "syn-pleural-effusion": ["J90"],
    "syn-adhf": ["I50.9", "J81.0"],
    "syn-acs": ["I21.9", "I20.0"],
    "syn-hypertensive-urgency": ["I10"],
    "syn-ugib": ["K92.0", "K26.5"],
    "syn-acute-pancreatitis": ["K85.9"],
    "syn-cirrhosis-sbp": ["K74.6", "K65.0"],
    "syn-aki": ["N17.9"],
    "syn-hyponatremia": ["E87.1"],
    "syn-hyperkalemia": ["E87.5"],
    "syn-dka": ["E10.1", "E11.1"],
    "syn-hhs": ["E11.0", "E11.9"],
    "syn-hypoglycemia": ["E16.2"],
    "syn-ischemic-stroke": ["I63.9"],
    "syn-ich": ["I61.9"],
    "syn-seizure": ["G40.9"],
    "syn-acute-gout": ["M10.0"],
    "syn-septic-arthritis": ["M00.9"],
    "syn-frailty-fall": ["R29.6"],
    "syn-dengue-warning": ["A97.1", "A97.0"],
    "syn-gram-negative-sepsis": ["A41.9"],
    "syn-ssti": ["L03.9"],
    "syn-severe-anemia": ["D64.9"],
    "syn-itp": ["D69.3"],
    "syn-dic": ["D65"],
    "syn-anaphylaxis": ["T78.0"],
    "syn-sle-flare": ["M32"],
    "syn-acute-urticaria-angioedema": ["T78.3"],
}


class SyndromeArchetypeKGLoader(IKGBlockLoader):
    """Loader nạp 30 Clinical Syndrome Archetypes và liên kết với SyndromeCluster + Condition."""

    @property
    def block_name(self) -> str:
        return "syndrome_archetypes"

    def load(self, graph: nx.MultiDiGraph, base_path: Path) -> None:
        if yaml is None:
            logger.error("PyYAML not installed — skipping SyndromeArchetypeLoader")
            return

        arch_file = base_path / "doctor" / "syndrome_archetypes.yaml"
        if not arch_file.exists():
            logger.warning("Syndrome archetype file not found: %s", arch_file)
            return

        # Xây mapping ngược từ syndrome_id -> cluster_id theo syndrome_cluster_taxonomy.yaml
        syn_to_cluster: dict[str, str] = {}
        tax_file = base_path / "shared_standards" / "syndrome_cluster_taxonomy.yaml"
        if tax_file.exists():
            with open(tax_file, encoding="utf-8") as f:
                tax = yaml.safe_load(f) or {}
            for cl in tax.get("clusters", []):
                cid = cl.get("cluster_id")
                for sid in cl.get("syndrome_ids", []):
                    if cid and sid:
                        syn_to_cluster[sid] = cid

        try:
            with open(arch_file, encoding="utf-8") as f:
                data = yaml.safe_load(f)
        except Exception as exc:
            logger.warning("Failed to load syndrome_archetypes.yaml: %s", exc)
            return

        syndromes = data.get("syndromes", []) if isinstance(data, dict) else []
        loaded = 0
        for syn in syndromes:
            sid = (syn.get("syndrome_id") or "").strip()
            if not sid:
                continue

            graph.add_node(
                sid,
                node_type="SyndromeArchetype",
                name_vi=syn.get("name_vi", sid),
                specialty=syn.get("specialty", ""),
                trigger_keywords=syn.get("trigger_keywords", []),
                nursing_module_ids=syn.get("nursing_module_ids", []),
            )

            cluster_id = syn_to_cluster.get(sid)
            if cluster_id and graph.has_node(cluster_id):
                graph.add_edge(sid, cluster_id, key=f"PART_OF_{sid}_{cluster_id}", relation="PART_OF_CLUSTER")

            for icd in _SYNDROME_TO_ICD.get(sid, []):
                icd_up = icd.upper()
                if not graph.has_node(icd_up):
                    graph.add_node(icd_up, node_type="Condition", icd10=icd_up)
                graph.add_edge(sid, icd_up, key=f"MAPS_{sid}_{icd_up}", relation="MAPS_TO_ICD10")
                graph.add_edge(icd_up, sid, key=f"SYNDROME_{icd_up}_{sid}", relation="HAS_SYNDROME_ARCHETYPE")

            for drug in syn.get("home_meds_to_hold", []):
                d_lower = str(drug).lower().strip()
                if d_lower and graph.has_node(d_lower):
                    graph.add_edge(sid, d_lower, key=f"HOLD_{sid}_{d_lower}", relation="HOME_MED_HOLD_ON_ADMIT")

            loaded += 1

        logger.info("SyndromeArchetypeLoader: loaded %d syndrome archetypes.", loaded)
