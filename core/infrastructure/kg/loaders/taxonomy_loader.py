"""Taxonomy, Syndrome Cluster & Specialty Hub Loader (IKGBlockLoader)."""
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

logger = logging.getLogger("CarePulseKG.TaxonomyLoader")


class TaxonomyAndSyndromeLoader(IKGBlockLoader):
    """Nạp 8 Cụm Hội chứng, 30 Syndrome Archetypes, 21 Chương WHO ICD-10, 71+ ICD-10 & 7 Specialty Packs."""

    @property
    def block_name(self) -> str:
        return "taxonomy_and_syndrome"

    def load(self, graph: nx.MultiDiGraph, base_path: Path) -> None:
        self._load_sources(graph, base_path)
        self._load_syndrome_clusters(graph, base_path)
        self._load_icd10_catalogue(graph, base_path)
        self._load_who_chapters(graph, base_path)
        self._load_specialty_packs(graph, base_path)

    def _load_sources(self, G: nx.MultiDiGraph, base: Path) -> None:
        path = base / "shared_standards" / "sources.yaml"
        if not path.exists():
            return
        with open(path, encoding="utf-8") as f:
            data = yaml.load(f, Loader=SafeLoader) or {}
        for src in data.get("sources", []):
            sid = str(src.get("id") or src.get("source_id") or "").strip()
            if not sid:
                continue
            G.add_node(
                sid,
                node_type="GuidelineSource",
                source_id=sid,
                name_vi=src.get("title") or sid,
                reference_code=src.get("reference_code", ""),
                year=src.get("year"),
                access=src.get("access", "local"),
            )
            if G.has_node("SPEC_Nội tổng quát"):
                G.add_edge(sid, "SPEC_Nội tổng quát", key=f"SRC_ANCHOR_{sid}", relation="BELONGS_TO_SPECIALTY")

    def _load_syndrome_clusters(self, G: nx.MultiDiGraph, base: Path) -> None:
        path = base / "shared_standards" / "syndrome_cluster_taxonomy.yaml"
        if not path.exists():
            return
        with open(path, encoding="utf-8") as f:
            data = yaml.load(f, Loader=SafeLoader) or {}
        for cl in data.get("clusters", []):
            cid = cl.get("cluster_id")
            if not cid:
                continue
            G.add_node(
                cid,
                node_type="SyndromeCluster",
                name_vi=cl.get("name_vi", cid),
                specialty=cl.get("specialty", ""),
                icd10_blocks=cl.get("icd10_blocks", []),
                must_not_miss_icds=cl.get("must_not_miss_icds", []),
                stat_workup_loinc=cl.get("stat_workup_loinc", []),
            )
            for sym in cl.get("trigger_symptoms", []):
                G.add_node(sym, node_type="Symptom" if not sym.startswith("E_") else "Evidence")
                G.add_edge(sym, cid, key=f"TRIG_CLU_{sym}_{cid}", relation="TRIGGERS_CLUSTER")
            for icd in cl.get("icd10_codes", []):
                c_up = str(icd).strip().upper()
                if not G.has_node(c_up):
                    G.add_node(c_up, node_type="Condition")
                G.add_edge(cid, c_up, key=f"CLU_COND_{cid}_{c_up}", relation="INCLUDES_CONDITION")
            for sid in cl.get("syndrome_ids", []):
                G.add_node(sid, node_type="SyndromeArchetype")
                G.add_edge(cid, sid, key=f"CLU_ARC_{cid}_{sid}", relation="CONTAINS_ARCHETYPE")

    def _load_icd10_catalogue(self, G: nx.MultiDiGraph, base: Path) -> None:
        path = base / "shared_standards" / "icd10_catalogue.yaml"
        if not path.exists():
            return
        with open(path, encoding="utf-8") as f:
            data = yaml.load(f, Loader=SafeLoader) or {}
        for cat in data.get("categories", []):
            for item in cat.get("codes", []):
                code = str(item.get("icd10") or "").strip().upper()
                if not code:
                    continue
                spec = item.get("specialty") or "Nội tổng quát"
                G.add_node(
                    code,
                    node_type="Condition",
                    name_vi=item.get("title_vi", code),
                    name_en=item.get("title_en", code),
                    specialty=spec,
                    must_not_miss=bool(item.get("must_not_miss", False)),
                    standard_stay_days=item.get("standard_stay_days", 5),
                    mandatory_diagnostic_criteria=item.get("mandatory_diagnostic_criteria", ""),
                    curb65_applicable=bool(item.get("curb65_applicable", False)),
                    coverage_tier=G.nodes[code].get("coverage_tier", "TIER_B_DDX_WORKUP") if G.has_node(code) else "TIER_B_DDX_WORKUP",
                )
                spec_id = f"SPEC_{spec}"
                if not G.has_node(spec_id):
                    G.add_node(spec_id, node_type="MedicalSpecialty", name_vi=spec)
                G.add_edge(code, spec_id, key=f"SPEC_{code}", relation="BELONGS_TO_SPECIALTY")

    def _load_who_chapters(self, G: nx.MultiDiGraph, base: Path) -> None:
        path = base / "shared_standards" / "who_icd10_chapter_guardrails.yaml"
        if not path.exists():
            return
        with open(path, encoding="utf-8") as f:
            data = yaml.load(f, Loader=SafeLoader) or {}
        who_root = "WHO_ICD10_TAXONOMY"
        if not G.has_node(who_root):
            G.add_node(who_root, node_type="WHOChapter", name_vi="Bảng phân loại bệnh tật Quốc tế ICD-10 (WHO)")
        # Anchor root into main connected component via Clinical/Internal medicine
        if G.has_node("SPEC_Nội tổng quát"):
            G.add_edge(who_root, "SPEC_Nội tổng quát", key="WHO_ROOT_SPEC", relation="BELONGS_TO_SPECIALTY")
        for arch in data.get("syndrome_archetypes", []):
            ch = str(arch.get("chapter") or "").strip()
            if not ch:
                continue
            ch_id = f"WHO_CH_{ch}"
            G.add_node(
                ch_id,
                node_type="WHOChapter",
                chapter=ch,
                code_range=arch.get("code_range", ""),
                name_vi=arch.get("name_vi", ch_id),
                specialty=arch.get("specialty", ""),
                baseline_workup=arch.get("baseline_workup", []),
                safe_guardrails=arch.get("safe_guardrails", []),
            )
            G.add_edge(ch_id, who_root, key=f"WHO_PART_{ch}", relation="PART_OF_WHO_TAXONOMY")
            spec = arch.get("specialty") or "Nội tổng quát"
            spec_id = f"SPEC_{spec}"
            if not G.has_node(spec_id):
                G.add_node(spec_id, node_type="MedicalSpecialty", name_vi=spec)
            G.add_edge(ch_id, spec_id, key=f"CH_SPEC_{ch}", relation="BELONGS_TO_SPECIALTY")

    def _load_specialty_packs(self, G: nx.MultiDiGraph, base: Path) -> None:
        packs_dir = base / "specialty_packs"
        if not packs_dir.exists() or not packs_dir.is_dir():
            return
        for pack_path in sorted(packs_dir.glob("*.yaml")):
            try:
                with open(pack_path, encoding="utf-8") as f:
                    pack = yaml.load(f, Loader=SafeLoader) or {}
                hub_id = pack.get("specialty_id") or pack.get("department_id")
                if not hub_id:
                    continue
                if hub_id not in G:
                    G.add_node(
                        hub_id,
                        node_type="SpecialtyHub",
                        display_name=pack.get("display_name_vi", hub_id),
                        department_type=pack.get("department_type", "MEDICAL_SPECIALTY"),
                        lead_focus=str(pack.get("lead_focus", "")).strip(),
                    )
                for icd in pack.get("priority_icd10", []):
                    code = str(icd).strip().upper()
                    if not code:
                        continue
                    if code not in G:
                        G.add_node(code, node_type="Condition")
                    G.add_edge(code, hub_id, key=f"HUB_{code}_{hub_id}", relation="MANAGED_BY_HUB", hub_name=pack.get("display_name_vi", hub_id))
                for cl in pack.get("disease_clusters", []):
                    cl_id = cl.get("cluster_id")
                    if not cl_id:
                        continue
                    if cl_id not in G:
                        G.add_node(cl_id, node_type="DiseaseCluster", display_name=cl.get("display_name_vi", cl_id), lead_department=cl.get("lead_department", hub_id))
                    for code in cl.get("primary_icd10_codes", []) + cl.get("co_morbid_icd10_codes", []):
                        c_up = str(code).strip().upper()
                        if not c_up:
                            continue
                        if c_up not in G:
                            G.add_node(c_up, node_type="Condition")
                        G.add_edge(c_up, cl_id, key=f"CLUSTER_{c_up}_{cl_id}", relation="PART_OF_CLUSTER", cluster_name=cl.get("display_name_vi", cl_id))
                    for lk_idx, lk in enumerate(cl.get("links", [])):
                        src_c = str(lk.get("from") or lk.get("source") or "").strip().upper()
                        dst_c = str(lk.get("to") or lk.get("target") or "").strip().upper()
                        rel_t = str(lk.get("type") or lk.get("relation") or "SYNERGISTIC_RISK").strip().upper()
                        if src_c and dst_c:
                            if src_c not in G:
                                G.add_node(src_c, node_type="Condition")
                            if dst_c not in G:
                                G.add_node(dst_c, node_type="Condition")
                            G.add_edge(
                                src_c,
                                dst_c,
                                key=f"CLU_LINK_{cl_id}_{lk_idx}_{src_c}_{dst_c}",
                                relation=rel_t,
                                mechanism=lk.get("mechanism") or lk.get("clinical_note", ""),
                                cluster_id=cl_id,
                            )
                for cr in pack.get("conflict_resolutions", []):
                    cr_id = cr.get("conflict_id")
                    if not cr_id:
                        continue
                    if cr_id not in G:
                        G.add_node(cr_id, node_type="ConflictResolution", clinical_situation=cr.get("clinical_situation", ""), priority=cr.get("priority", ""), source_id=cr.get("source_id", ""))
                    G.add_edge(
                        hub_id, cr_id,
                        key=f"CR_{hub_id}_{cr_id}",
                        relation="CONFLICT_RESOLUTION",
                        priority=cr.get("priority", ""),
                        reversal_protocol=cr.get("reversal_protocol", {}),
                        action=cr.get("action", ""),
                        rule=cr.get("rule", ""),
                        source_id=cr.get("source_id", ""),
                    )
            except Exception as e:
                logger.warning("Error loading specialty pack %s: %s", pack_path.name, e)

