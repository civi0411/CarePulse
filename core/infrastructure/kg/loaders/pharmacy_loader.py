"""Pharmacy Knowledge Graph Block Loader (Clean OOP)."""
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

logger = logging.getLogger("PharmacyKGLoader")


class PharmacyKGLoader(IKGBlockLoader):
    """Loader nạp toàn bộ tri thức Dược lý, An toàn thuốc, DDI, eGFR, IV & BHYT vào Knowledge Graph."""

    @property
    def block_name(self) -> str:
        return "pharmacy"

    def load(self, graph: nx.MultiDiGraph, base_path: Path) -> None:
        self._load_ddi_and_renal_and_allergy(graph, base_path)
        self._load_drug_registry_and_constraints(graph, base_path)
        self._load_contraindications_iv_lactation_byt(graph, base_path)

    def _load_ddi_and_renal_and_allergy(self, G: nx.MultiDiGraph, base: Path) -> None:
        ddi_path = base / "pharmacist" / "drug_interactions.yaml"
        if ddi_path.exists():
            with open(ddi_path, encoding="utf-8") as f:
                for idx, item in enumerate((yaml.load(f, Loader=SafeLoader) or {}).get("interactions", [])):
                    d_a, d_b = item["drug_a"].lower(), item["drug_b"].lower()
                    third = str(item.get("third_drug") or "").strip().lower()
                    G.add_node(d_a, node_type="Drug")
                    G.add_node(d_b, node_type="Drug")
                    # Với tương tác bộ ba (Triple Whammy), ghi rõ điều kiện cần thuốc thứ 3 để không báo nhầm cặp 2 thuốc
                    sev = "MODERATE" if third else item.get("severity", "MAJOR")
                    mech = item.get("mechanism", "")
                    if third:
                        mech = f"[Cần đồng thời {third} — Triple Whammy] {mech}".strip()
                    for src_d, dst_d in (((d_a, d_b), (d_b, d_a)) if d_a != d_b else ((d_a, d_b),)):
                        edge_key = (
                            f"INTERACTS_WITH_{idx}_{src_d}_{dst_d}"
                            if G.has_edge(src_d, dst_d, key="INTERACTS_WITH") or third
                            else "INTERACTS_WITH"
                        )
                        G.add_edge(
                            src_d,
                            dst_d,
                            key=edge_key,
                            relation="INTERACTS_WITH",
                            severity=sev,
                            raw_severity=item.get("severity", "MAJOR"),
                            third_drug=third or None,
                            clinical_effect=item.get("clinical_effect", ""),
                            mechanism=mech,
                            management=item.get("management_advice", ""),
                        )

        renal_path = base / "pharmacist" / "renal_adjustments.yaml"
        if renal_path.exists():
            with open(renal_path, encoding="utf-8") as f:
                for idx, item in enumerate((yaml.load(f, Loader=SafeLoader) or {}).get("adjustments", [])):
                    drug, metric = item["drug"].lower(), item["metric"].lower()
                    thresh = float(item.get("threshold", 50.0))
                    G.add_node(drug, node_type="Drug")
                    G.add_node(metric, node_type="OrganFunction")
                    G.add_edge(
                        drug,
                        metric,
                        key=f"DOSE_ADJUSTED_FOR_{thresh:g}_{idx}",
                        relation="DOSE_ADJUSTED_FOR",
                        threshold=thresh,
                        action=item.get("action", "Adjust dose"),
                        new_dose=item.get("new_dose", ""),
                        clinical_note=item.get("clinical_note", ""),
                    )

        allergy_path = base / "pharmacist" / "allergy_taxonomy.yaml"
        if allergy_path.exists():
            with open(allergy_path, encoding="utf-8") as f:
                adata = yaml.load(f, Loader=SafeLoader) or {}
                for item in adata.get("classes", []):
                    drug, d_class = item["drug"].lower(), item["drug_class"].lower()
                    G.add_node(drug, node_type="Drug")
                    G.add_node(d_class, node_type="DrugClass")
                    G.add_edge(drug, d_class, key="BELONGS_TO", relation="BELONGS_TO")
                for item in adata.get("cross_reactions", []):
                    s_c, t_c = item["source_class"].lower(), item["target_class"].lower()
                    G.add_node(s_c, node_type="DrugClass")
                    G.add_node(t_c, node_type="DrugClass")
                    G.add_edge(
                        s_c,
                        t_c,
                        key="CROSS_REACTS_WITH",
                        relation="CROSS_REACTS_WITH",
                        risk_percentage=item.get("risk_percentage", 0.0),
                        severity=item.get("severity", "WARNING"),
                        advice=item.get("advice", ""),
                    )

    def _load_drug_registry_and_constraints(self, G: nx.MultiDiGraph, base: Path) -> None:
        try:
            from core.clinical_domains.pharmacy.rag.drugs import DRUGS

            for drug in DRUGS:
                d_key = drug.key.lower()
                if d_key not in G:
                    G.add_node(d_key, node_type="Drug")
                G.nodes[d_key].update({
                    "node_type": "Drug",
                    "name_vi": getattr(drug, "vi", None) or getattr(drug, "vietnamese_name", d_key),
                    "name_en": getattr(drug, "generic_name", d_key),
                    "atc_code": getattr(drug, "atc", None) or getattr(drug, "atc_code", ""),
                    "source_id": "src-vn-duoc-thu-2022",
                })
        except (ImportError, AttributeError) as e:
            logger.warning("Could not enrich Drug nodes from pharmacy registry: %s", e)

        drug_cat_path = base / "shared_standards" / "drug_catalogue.yaml"
        if drug_cat_path.exists():
            with open(drug_cat_path, encoding="utf-8") as f:
                for item in (yaml.load(f, Loader=SafeLoader) or {}).get("drugs", []):
                    d_key = str(item.get("key") or item.get("generic_name") or "").strip().lower()
                    if not d_key:
                        continue
                    if d_key not in G:
                        G.add_node(d_key, node_type="Drug")
                    G.nodes[d_key].update({
                        "node_type": "Drug",
                        "name_en": item.get("generic_name", d_key),
                        "name_vi": item.get("vietnamese_name", d_key),
                        "atc_code": item.get("atc_code", G.nodes[d_key].get("atc_code")),
                        "therapeutic_class_vi": item.get("drug_class", ""),
                        "routes": item.get("routes", []),
                    })
                    d_cls = str(item.get("drug_class") or "").strip().lower()
                    if d_cls:
                        cls_id = f"CLS_{d_cls[:32]}"
                        if cls_id not in G:
                            G.add_node(cls_id, node_type="DrugClass", name_vi=item.get("drug_class"))
                        G.add_edge(d_key, cls_id, key="BELONGS_TO", relation="BELONGS_TO")

        safety_path = base / "shared_standards" / "safety_constraints.yaml"
        if safety_path.exists():
            with open(safety_path, encoding="utf-8") as f:
                for item in (yaml.load(f, Loader=SafeLoader) or {}).get("constraints", []):
                    subj = str(item.get("subject") or "").strip().lower()
                    c_id = item.get("id")
                    if subj not in G:
                        G.add_node(subj, node_type="Drug", name_en=subj, name_vi=subj)
                    self._add_safety_constraint_edge(G, subj, c_id, item)

        rec_path = base / "shared_standards" / "clinical_recommendations.yaml"
        if rec_path.exists():
            with open(rec_path, encoding="utf-8") as f:
                for item in (yaml.load(f, Loader=SafeLoader) or {}).get("recommendations", []):
                    cond_code = str(item.get("condition_icd10") or "").strip().upper()
                    rec = item.get("recommendation", {})
                    drug_str = str(rec.get("drug") or "").strip().lower()
                    rec_id = item.get("rec_id")
                    if cond_code not in G:
                        G.add_node(cond_code, node_type="Condition")
                    if drug_str not in G:
                        G.add_node(drug_str, node_type="Drug", name_en=drug_str, name_vi=drug_str)
                    G.add_edge(
                        cond_code,
                        drug_str,
                        key=f"REC_{rec_id}",
                        relation="RECOMMENDS_DRUG",
                        rec_id=rec_id,
                        population=item.get("population"),
                        route=rec.get("route", "IV"),
                        dose_guidance=rec.get("dose_guidance", ""),
                        line=rec.get("line", "1ST_LINE"),
                        exact_quote=item.get("exact_quote", ""),
                        source_id=item.get("source_id", "src-by-cap-2020"),
                        evidence_status=item.get("evidence_status", "VERIFIED_BYT"),
                    )

    @staticmethod
    def _add_safety_constraint_edge(G: nx.MultiDiGraph, subj: str, c_id: str, item: dict) -> None:
        applies = item.get("applies_if", {})
        common = dict(
            key=f"SAFETY_{c_id}",
            relation="SAFETY_CONSTRAINT",
            constraint_id=c_id,
            action=item.get("action", "WARN"),
            severity=item.get("severity", "MAJOR"),
            mechanism=item.get("mechanism", ""),
            management=item.get("management", ""),
            source_id=item.get("source_id", "src-vn-duoc-thu-2022"),
            evidence_status=item.get("evidence_status", "VERIFIED_BYT"),
        )
        if "interacting_drug" in applies:
            tgt = str(applies["interacting_drug"]).strip().lower()
            if tgt not in G:
                G.add_node(tgt, node_type="Drug", name_en=tgt, name_vi=tgt)
            G.add_edge(subj, tgt, alternatives=item.get("alternatives", []), **common)
        elif "allergy_to" in applies:
            al_cls = str(applies["allergy_to"]).strip().lower()
            if al_cls not in G:
                G.add_node(al_cls, node_type="DrugClass", name_vi=al_cls)
            G.add_edge(subj, al_cls, allergy_to=al_cls, alternatives=item.get("alternatives", []), **common)
        elif "renal_egfr_lt" in applies or "renal_egfr_range" in applies:
            if "organ-kidney" not in G:
                G.add_node("organ-kidney", node_type="OrganFunction", name_vi="Chức năng thận (eGFR)")
            G.add_edge(
                subj,
                "organ-kidney",
                threshold=applies.get("renal_egfr_lt"),
                renal_egfr_range=applies.get("renal_egfr_range"),
                alternatives=item.get("alternatives", []),
                **common,
            )
        elif applies.get("pregnancy") is True:
            if "state-pregnancy" not in G:
                G.add_node("state-pregnancy", node_type="PhysiologicalState", name_vi="Thai kỳ")
            G.add_edge(subj, "state-pregnancy", alternatives=item.get("alternatives", []), **common)

    @staticmethod
    def _expand_icd_spec(raw_spec: str) -> list[str]:
        """Mở rộng chuỗi mã ICD dạng 'J44/J45' hoặc 'K70-K74' thành từng tiền tố 3 ký tự."""
        out: list[str] = []
        for part in str(raw_spec or "").upper().split("/"):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                s_code, e_code = [x.strip() for x in part.split("-", 1)]
                if len(s_code) >= 3 and len(e_code) >= 3 and s_code[0] == e_code[0] and s_code[1:3].isdigit() and e_code[1:3].isdigit():
                    letter = s_code[0]
                    for num in range(int(s_code[1:3]), int(e_code[1:3]) + 1):
                        out.append(f"{letter}{num:02d}")
                    continue
            out.append(part)
        return out

    def _load_contraindications_iv_lactation_byt(self, G: nx.MultiDiGraph, base: Path) -> None:
        contra_path = base / "shared_standards" / "disease_contraindications.yaml"
        if contra_path.exists():
            with open(contra_path, encoding="utf-8") as f:
                for grp in (yaml.load(f, Loader=SafeLoader) or {}).get("disease_contraindications", []):
                    for cond_code in self._expand_icd_spec(str(grp.get("condition_icd10") or "")):
                        if cond_code not in G:
                            G.add_node(cond_code, node_type="Condition", name_vi=grp.get("condition_name_vi"))
                        for drug in grp.get("absolute_contraindications", grp.get("contraindicated_drugs", [])):
                            d_clean = str(drug.get("drug") if isinstance(drug, dict) else drug).strip().lower()
                            if d_clean:
                                if d_clean not in G:
                                    G.add_node(d_clean, node_type="Drug", name_en=d_clean, name_vi=d_clean)
                                G.add_edge(
                                    cond_code,
                                    d_clean,
                                    key=f"CONTRA_{cond_code}_{d_clean}",
                                    relation="CONTRAINDICATED_IN",
                                    severity="ABSOLUTE",
                                    reason=drug.get("reason", "") if isinstance(drug, dict) else "",
                                    source_id="src-vn-duoc-thu-2022",
                                )
                        for drug in grp.get("relative_precautions", []):
                            d_clean = str(drug.get("drug") if isinstance(drug, dict) else drug).strip().lower()
                            if d_clean:
                                if d_clean not in G:
                                    G.add_node(d_clean, node_type="Drug", name_en=d_clean, name_vi=d_clean)
                                G.add_edge(
                                    cond_code,
                                    d_clean,
                                    key=f"PRECAUTION_{cond_code}_{d_clean}",
                                    relation="RELATIVE_PRECAUTION",
                                    severity="PRECAUTION",
                                    reason=drug.get("reason", "") if isinstance(drug, dict) else "",
                                    source_id="src-vn-duoc-thu-2022",
                                )

        iv_path = base / "pharmacist" / "iv_compatibility.yaml"
        if iv_path.exists():
            with open(iv_path, encoding="utf-8") as f:
                iv_data = yaml.load(f, Loader=SafeLoader) or {}
                for rule in iv_data.get("iv_rules", iv_data.get("iv_compatibility_rules", [])):
                    d_a = str(rule.get("drug_a") or "").strip().lower()
                    b_list = rule.get("drug_b_keywords") or ([rule.get("drug_b")] if rule.get("drug_b") else [])
                    for b_raw in b_list:
                        d_b = str(b_raw or "").strip().lower()
                        if d_a and d_b:
                            for dn in (d_a, d_b):
                                if dn not in G:
                                    G.add_node(dn, node_type="Drug", name_en=dn, name_vi=dn)
                            pairs = ((d_a, d_b), (d_b, d_a)) if d_a != d_b else ((d_a, d_b),)
                            for src_d, dst_d in pairs:
                                G.add_edge(
                                    src_d,
                                    dst_d,
                                    key=f"IV_{src_d}_{dst_d}",
                                    relation="IV_INCOMPATIBLE_WITH",
                                    rule_id=rule.get("rule_id", f"IV-{src_d}-{dst_d}"),
                                    status=rule.get("status", "INCOMPATIBLE"),
                                    severity=rule.get("severity") or rule.get("adult_severity", "CRITICAL"),
                                    adult_severity=rule.get("adult_severity") or rule.get("severity", "CRITICAL"),
                                    adult_message=rule.get("adult_message") or rule.get("mechanism", ""),
                                    nursing_action=rule.get("nursing_action") or rule.get("management", ""),
                                    mechanism=rule.get("mechanism") or rule.get("adult_message", ""),
                                    management=rule.get("management") or rule.get("nursing_action", ""),
                                    age_dependent=rule.get("age_dependent", False),
                                    neonate_cutoff_days=rule.get("neonate_cutoff_days"),
                                    neonate_severity=rule.get("neonate_severity"),
                                    neonate_alert=rule.get("age_dependent", False),
                                    neonate_message=rule.get("neonate_message"),
                                    source_id=rule.get("source_id", "src-vn-duoc-thu-2022"),
                                )

        lact_path = base / "shared_standards" / "lactation_safety.yaml"
        if lact_path.exists():
            with open(lact_path, encoding="utf-8") as f:
                if "state-lactation" not in G:
                    G.add_node("state-lactation", node_type="PhysiologicalState", name_vi="Nuôi con bằng sữa mẹ (Lactation)")
                for r in (yaml.load(f, Loader=SafeLoader) or {}).get("lactation_safety_rules", []):
                    d_name = str(r.get("drug_name") or "").strip().lower()
                    if not d_name:
                        continue
                    if d_name not in G:
                        G.add_node(d_name, node_type="Drug", name_en=d_name, name_vi=d_name)
                    G.add_edge(
                        d_name,
                        "state-lactation",
                        key=f"LACT_{d_name}",
                        relation="LACTATION_RISK",
                        risk_level=r.get("risk_level", "UNKNOWN"),
                        relative_infant_dose_pct=r.get("relative_infant_dose_pct"),
                        safety_assessment=r.get("safety_assessment", ""),
                        summary=r.get("summary", ""),
                        source_id="SRC_NCBI_LACTMED_2024",
                    )

        byt_file = (base.parent / "data" / "pharmacist" / "lookup" / "qd5948_ccd.json").resolve()
        if byt_file.exists():
            try:
                from core.infrastructure.kg.drug_normalizer import drug_normalizer

                def _canon_drug(raw: str) -> str:
                    norm = drug_normalizer.normalize(raw)
                    if norm.get("is_mapped") and norm.get("key"):
                        return str(norm["key"]).lower()
                    return raw.strip().lower()

                with open(byt_file, encoding="utf-8") as f:
                    for pair in (json.load(f) or {}).get("pairs", []):
                        raw_a, raw_b = pair.get("a", "").strip(), pair.get("b", "").strip()
                        d_a, d_b = _canon_drug(raw_a), _canon_drug(raw_b)
                        if d_a and d_b:
                            for dn, raw_lbl in ((d_a, raw_a), (d_b, raw_b)):
                                if dn not in G:
                                    G.add_node(dn, node_type="Drug", name_en=dn, name_vi=raw_lbl.lower())
                            pairs = ((d_a, d_b), (d_b, d_a)) if d_a != d_b else ((d_a, d_b),)
                            for s_d, t_d in pairs:
                                G.add_edge(
                                    s_d,
                                    t_d,
                                    key=f"BYT5948_{s_d}_{t_d}",
                                    relation="BYT_5948_CONTRAINDICATED",
                                    stt=pair.get("stt"),
                                    mechanism=pair.get("mechanism", ""),
                                    consequence=pair.get("consequence", ""),
                                    management=pair.get("management", ""),
                                    source_id="S-BYT-5948-2021",
                                    severity="CRITICAL",
                                )
            except (OSError, json.JSONDecodeError) as e:
                logger.warning("Error loading QĐ 5948 pairs: %s", e)
