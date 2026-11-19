"""
Clinical Knowledge Graph Builder & Integrity Validator.
Nạp toàn bộ dữ liệu từ thư mục knowledge/ vào NetworkX MultiDiGraph:
1. DDI (Drug -> Drug)
2. Chỉnh liều thận (Drug -> OrganFunction / LabTest)
3. Phân loại & Dị ứng chéo (Drug -> DrugClass -> DrugClass)
4. Quy trình điều dưỡng (Condition -> NursingProtocol -> HourlyTask)
5. Ma trận 49 Bệnh ↔ Triệu chứng ↔ DDx (Condition -> Symptom/Evidence, Condition -> Condition)
6. Chỉ định Cận lâm sàng LOINC (Symptom -> LabTest)
7. Theo dõi cận lâm sàng (Condition -> LabTest)
8. Danh mục 146 LOINC với 2 lớp ngưỡng (Sanity bounds + Clinical bounds)
9. Cây từ điển Bằng chứng lâm sàng (Evidence roots & qualifiers)
"""
import json
import logging
from pathlib import Path
import networkx as nx
import yaml

logger = logging.getLogger("ClinicalKnowledgeGraph")


def _find_path(base: Path, primary: str, fallback: str) -> Path:
    p = base / primary
    if p.exists():
        return p
    return base / fallback


def build_knowledge_graph(knowledge_base_path: str = "knowledge") -> nx.MultiDiGraph:
    base = Path(knowledge_base_path)
    G = nx.MultiDiGraph()

    # 1. Edge: INTERACTS_WITH (Drug -> Drug)
    ddi_path = _find_path(base, "pharmacist/drug_interactions.yaml", "root2/medication_safety_rules/drug_interactions.yaml")
    if ddi_path.exists():
        with open(ddi_path, encoding="utf-8") as f:
            ddi_data = yaml.safe_load(f)
            for item in ddi_data.get("interactions", []):
                d_a = item["drug_a"].lower()
                d_b = item["drug_b"].lower()
                G.add_node(d_a, node_type="Drug")
                G.add_node(d_b, node_type="Drug")
                G.add_edge(
                    d_a, d_b,
                    key="INTERACTS_WITH",
                    relation="INTERACTS_WITH",
                    severity=item.get("severity", "MAJOR"),
                    mechanism=item.get("mechanism", ""),
                    management=item.get("management_advice", "")
                )
        logger.info(f"Loaded DDI rules from {ddi_path}")

    # 2. Edge: DOSE_ADJUSTED_FOR (Drug -> OrganFunction / LabTest)
    renal_path = _find_path(base, "pharmacist/renal_adjustments.yaml", "root2/medication_safety_rules/renal_adjustments.yaml")
    if renal_path.exists():
        with open(renal_path, encoding="utf-8") as f:
            renal_data = yaml.safe_load(f)
            for item in renal_data.get("adjustments", []):
                drug = item["drug"].lower()
                metric = item["metric"].lower()
                G.add_node(drug, node_type="Drug")
                G.add_node(metric, node_type="OrganFunction")
                G.add_edge(
                    drug, metric,
                    key="DOSE_ADJUSTED_FOR",
                    relation="DOSE_ADJUSTED_FOR",
                    threshold=float(item.get("threshold", 50.0)),
                    action=item.get("action", "Adjust dose"),
                    new_dose=item.get("new_dose", "")
                )
        logger.info(f"Loaded Renal adjustments from {renal_path}")

    # 3. Edge: BELONGS_TO & CROSS_REACTS_WITH (Drug -> DrugClass, DrugClass -> DrugClass)
    allergy_path = _find_path(base, "pharmacist/allergy_taxonomy.yaml", "root2/medication_safety_rules/allergy_taxonomy.yaml")
    if allergy_path.exists():
        with open(allergy_path, encoding="utf-8") as f:
            allergy_data = yaml.safe_load(f)
            for item in allergy_data.get("classes", []):
                drug = item["drug"].lower()
                d_class = item["drug_class"].lower()
                G.add_node(drug, node_type="Drug")
                G.add_node(d_class, node_type="DrugClass")
                G.add_edge(drug, d_class, key="BELONGS_TO", relation="BELONGS_TO")
            for item in allergy_data.get("cross_reactions", []):
                s_class = item["source_class"].lower()
                t_class = item["target_class"].lower()
                G.add_node(s_class, node_type="DrugClass")
                G.add_node(t_class, node_type="DrugClass")
                G.add_edge(
                    s_class, t_class,
                    key="CROSS_REACTS_WITH",
                    relation="CROSS_REACTS_WITH",
                    risk_percentage=item.get("risk_percentage", 0.0),
                    severity=item.get("severity", "WARNING"),
                    advice=item.get("advice", "")
                )
        logger.info(f"Loaded Drug class & Allergy cross-reactivity from {allergy_path}")

    # 4. Edge: TRIGGERS & SCHEDULES (Condition -> NursingProtocol -> HourlyTask)
    nursing_path = _find_path(base, "nurse/protocols/nanda_nic_edges.json", "root2/nursing_intervention_library/nanda_nic_edges.json")
    if nursing_path.exists():
        with open(nursing_path, encoding="utf-8") as f:
            nursing_data = json.load(f)
            for mapping in nursing_data.get("mappings", []):
                icd10 = mapping["icd10"].upper()
                nanda = mapping["nanda_code"]
                G.add_node(icd10, node_type="Condition", display_name=mapping.get("diagnosis_label"))
                G.add_node(nanda, node_type="NursingProtocol", label=mapping.get("diagnosis_label"))
                G.add_edge(icd10, nanda, key="TRIGGERS", relation="TRIGGERS")

                for task in mapping.get("nic_tasks", []):
                    t_id = task["task_id"]
                    G.add_node(t_id, node_type="HourlyTask", description=task.get("action_description"))
                    G.add_edge(
                        nanda, t_id,
                        key="SCHEDULES",
                        relation="SCHEDULES",
                        default_hour=task.get("default_hour", 8),
                        interval_hours=task.get("interval_hours", 4),
                        authority=task.get("authority", "autonomous")
                    )
        logger.info(f"Loaded Nursing protocols & Hourly tasks from {nursing_path}")

    # 5. Nodes: Standardized Evidence Roots (symptom_evidence_bridge.yaml)
    ev_bridge_path = base / "shared_standards" / "symptom_evidence_bridge.yaml"
    if ev_bridge_path.exists():
        with open(ev_bridge_path, encoding="utf-8") as f:
            bridge_data = yaml.safe_load(f)
            for item in bridge_data.get("evidences", []):
                code = item["evidence_code"]
                G.add_node(
                    code,
                    node_type="Evidence",
                    canonical_id=item.get("canonical_id"),
                    kind=item.get("kind", "SYMPTOM"),
                    data_type=item.get("data_type", "B"),
                    name_vi=item.get("name_vi"),
                    name_en=item.get("name_en"),
                    question_vi=item.get("question_vi"),
                    question_en=item.get("question_en"),
                    default_value=item.get("default_value")
                )
        logger.info(f"Loaded Standardized Evidence roots from {ev_bridge_path}")

    # 6. Edge: PRESENTS_SYMPTOM & HAS_CANDIDATE_DDX (Condition -> Symptom, Condition -> Condition)
    symp_disease_path = base / "doctor" / "symptom_disease_matching.yaml"
    if symp_disease_path.exists():
        with open(symp_disease_path, encoding="utf-8") as f:
            sd_data = yaml.safe_load(f)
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
                    curb65_applicable=cond.get("curb65_applicable", False)
                )
                # Cạnh triệu chứng
                for s in cond.get("cardinal_symptoms", []):
                    s_code = s["code"]
                    if s_code not in G:
                        G.add_node(s_code, node_type="Symptom", name_en=s.get("symptom_en"), name_vi=s.get("symptom_vi"))
                    G.add_edge(
                        icd, s_code,
                        key="PRESENTS_SYMPTOM",
                        relation="PRESENTS_SYMPTOM",
                        weight=s.get("weight", 0.8)
                    )
                # Cạnh chẩn đoán phân biệt DDx
                for ddx_icd in cond.get("differential_diagnoses", []):
                    ddx_clean = ddx_icd.upper()
                    if ddx_clean not in G:
                        G.add_node(ddx_clean, node_type="Condition")
                    G.add_edge(
                        icd, ddx_clean,
                        key="HAS_CANDIDATE_DDX",
                        relation="HAS_CANDIDATE_DDX"
                    )
        logger.info(f"Loaded Symptom-Disease matching & DDx rules from {symp_disease_path}")

    # 6b. Enrich & Expand Conditions from Canonical ICD-10 Catalogue (shared_standards/icd10_catalogue.yaml)
    icd10_cat_path = base / "shared_standards" / "icd10_catalogue.yaml"
    if icd10_cat_path.exists():
        with open(icd10_cat_path, encoding="utf-8") as f:
            cat_data = yaml.safe_load(f) or {}
            for cat in cat_data.get("categories", []):
                cat_name = cat.get("category", "")
                for c in cat.get("codes", []):
                    code = str(c.get("icd10") or "").strip().upper()
                    if not code:
                        continue
                    if code not in G:
                        G.add_node(code, node_type="Condition")
                    G.nodes[code].update({
                        "node_type": "Condition",
                        "name_vi": c.get("title_vi"),
                        "name_en": c.get("title_en"),
                        "category": cat_name,
                        "specialty": c.get("specialty"),
                        "standard_stay_days": c.get("standard_stay_days"),
                        "mandatory_diagnostic_criteria": c.get("mandatory_diagnostic_criteria"),
                        "risk_scores": c.get("risk_scores", []),
                        "must_not_miss": c.get("must_not_miss", False),
                        "curb65_applicable": c.get("curb65_applicable", False),
                    })
                    # Add Condition -> LabTest edges for indicated labs
                    for lab_code in c.get("indicated_labs", []):
                        loinc_str = str(lab_code).strip()
                        if loinc_str:
                            if loinc_str not in G:
                                G.add_node(loinc_str, node_type="LabTest")
                            G.add_edge(
                                code, loinc_str,
                                key="INDICATES_WORKUP",
                                relation="INDICATES_WORKUP",
                                priority="high",
                                role="DIAGNOSTIC_INDICATED",
                                rationale=f"Chỉ định xét nghiệm thường quy cho {c.get('title_vi', code)}",
                            )
                    # Add Condition -> Drug edges for recommended antibiotics/medications
                    for med in c.get("recommended_antibiotics", []):
                        med_str = str(med).split("(")[0].strip()
                        if "/" in med_str:
                            med_key = med_str.replace("/", "-").lower()
                        else:
                            med_key = med_str.lower()
                        if med_key:
                            if med_key not in G:
                                G.add_node(med_key, node_type="Drug", name_en=med_str, name_vi=med_str)
                            G.add_edge(
                                code, med_key,
                                key="RECOMMENDED_TREATMENT",
                                relation="RECOMMENDED_TREATMENT",
                                rationale=f"Phác đồ khuyến cáo ban đầu cho {c.get('title_vi', code)}",
                            )
        logger.info(f"Enriched Clinical Conditions, Labs & Treatments from {icd10_cat_path}")

    # 7. Edge: INDICATES_WORKUP (Symptom -> LabTest)
    symp_lab_path = base / "doctor" / "symptom_lab_edges.yaml"
    if symp_lab_path.exists():
        with open(symp_lab_path, encoding="utf-8") as f:
            sl_data = yaml.safe_load(f)
            for group in sl_data.get("symptom_lab_edges", []):
                s_code = group["symptom_code"]
                if s_code not in G:
                    G.add_node(s_code, node_type="Symptom", name_vi=group.get("symptom_vi"))
                for lab in group.get("indicated_labs", []):
                    loinc = lab["loinc"]
                    if loinc not in G:
                        G.add_node(loinc, node_type="LabTest", name=lab.get("test_name"))
                    G.add_edge(
                        s_code, loinc,
                        key="INDICATES_WORKUP",
                        relation="INDICATES_WORKUP",
                        priority=lab.get("priority", "high"),
                        role=lab.get("role", "MANDATORY_CONFIRM"),
                        rationale=lab.get("rationale", "")
                    )
        logger.info(f"Loaded Symptom-Lab indication edges from {symp_lab_path}")

    # 8. Edge: MONITORED_BY (Condition -> LabTest)
    cond_lab_path = base / "doctor" / "condition_lab_edges.yaml"
    if cond_lab_path.exists():
        with open(cond_lab_path, encoding="utf-8") as f:
            cl_data = yaml.safe_load(f)
            for item in cl_data.get("edges", []):
                cond = item["condition"].upper()
                loinc = item["lab_test"]
                if cond not in G:
                    G.add_node(cond, node_type="Condition")
                if loinc not in G:
                    G.add_node(loinc, node_type="LabTest")
                G.add_edge(
                    cond, loinc,
                    key="MONITORED_BY",
                    relation="MONITORED_BY",
                    frequency=item.get("frequency", "daily"),
                    expected_trend=item.get("expected_trend", "stable"),
                    rationale=item.get("clinical_rationale", "")
                )
        logger.info(f"Loaded Condition-Lab monitoring edges from {cond_lab_path}")

    # 9. Node: LabTest Reference Catalogue Attributes (Dual Thresholds: Sanity + Clinical)
    loinc_cat_path = base / "shared_standards" / "loinc_reference_catalogue.yaml"
    if loinc_cat_path.exists():
        with open(loinc_cat_path, encoding="utf-8") as f:
            l_data = yaml.safe_load(f)
            for item in l_data.get("loinc_catalog", []):
                loinc = item["loinc"]
                if loinc not in G:
                    G.add_node(loinc, node_type="LabTest")
                G.nodes[loinc].update({
                    "node_type": "LabTest",
                    "name_en": item.get("name_en"),
                    "name_vi": item.get("name_vi"),
                    "panel": item.get("panel"),
                    "unit": item.get("unit"),
                    "sanity_bounds": item.get("sanity_bounds", {}),
                    "clinical_bounds": item.get("clinical_bounds", {}),
                    "normal_min": item.get("clinical_bounds", {}).get("normal_min"),
                    "normal_max": item.get("clinical_bounds", {}).get("normal_max"),
                    "critical_high": item.get("clinical_bounds", {}).get("critical_high"),
                    "critical_low": item.get("clinical_bounds", {}).get("critical_low")
                })
        logger.info(f"Enriched LabTest node attributes from {loinc_cat_path}")

    # 10. Enrich Drug Nodes from Canonical Pharmacy Drug Registry & Brand-ATC Normalizer
    try:
        from core.clinical_domains.pharmacy.rag.drugs import DRUGS
        from core.infrastructure.kg.drug_normalizer import COMMON_BRAND_TO_GENERIC

        atc_by_generic = {
            info["generic"].lower().replace("/", "-"): (brand, info["atc"], info["class"])
            for brand, info in COMMON_BRAND_TO_GENERIC.items()
        }
        for d in DRUGS:
            if d.key not in G:
                G.add_node(d.key, node_type="Drug")
            atc_info = atc_by_generic.get(d.key)
            G.nodes[d.key].update({
                "node_type": "Drug",
                "name_vi": d.vi,
                "name_en": d.fda,
                "parts": list(d.parts),
                "aliases": list(d.aliases),
                "routes": list(d.routes),
                **({"atc_code": atc_info[1], "therapeutic_class_vi": atc_info[2]} if atc_info else {}),
            })
    except Exception as e:
        logger.warning(f"Could not enrich KG from pharmacy drug registry: {e}")

    # 11. Enrich KG from Disease Cards (knowledge/doctor/disease_cards/*.yaml)
    dc_dir = base / "doctor" / "disease_cards"
    if dc_dir.exists() and dc_dir.is_dir():
        for card_path in sorted(dc_dir.glob("*.yaml")):
            try:
                with open(card_path, encoding="utf-8") as f:
                    card = yaml.safe_load(f) or {}
                code = str(card.get("condition_icd10") or "").strip().upper()
                if not code:
                    continue

                if code not in G:
                    G.add_node(code, node_type="Condition")
                G.nodes[code].update({
                    "name_vi": card.get("condition_name_vi", code),
                    "name_en": card.get("condition_name_en", code),
                    "must_not_miss": card.get("must_not_miss", False),
                    "evidence_status": "SOURCE_QUOTED",
                    "card_path": str(card_path),
                })

                # Cạnh: REQUIRES_PREREQUISITE_WORKUP (Condition -> LabTest)
                p_workup = card.get("prerequisite_workup", {})
                for sec_name, items in p_workup.items():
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

                # Cạnh: RECOMMENDS_INITIAL_ORDER (Condition -> Drug)
                c_orders = card.get("candidate_orders", {})
                for group_key, grp_data in c_orders.items():
                    if isinstance(grp_data, dict) and "regimen" in grp_data:
                        for med in grp_data.get("regimen", []):
                            drug_gen = str(med.get("drug_generic") or "").strip().lower()
                            if drug_gen:
                                if drug_gen not in G:
                                    G.add_node(drug_gen, node_type="Drug", name_en=drug_gen, name_vi=drug_gen)
                                G.add_edge(
                                    code, drug_gen,
                                    key="RECOMMENDS_INITIAL_ORDER",
                                    relation="RECOMMENDS_INITIAL_ORDER",
                                    group=group_key,
                                    route=med.get("route", "IV"),
                                    dose=med.get("dose", ""),
                                    frequency=med.get("frequency", ""),
                                    line=grp_data.get("line", "1st"),
                                )
            except Exception as e:
                logger.warning(f"Error loading disease card {card_path} into KG: {e}")
        logger.info(f"Enriched KG with Disease Cards from {dc_dir}")

    validate_knowledge_graph(G)
    logger.info(f"Clinical Knowledge Graph Built Successfully: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges.")
    return G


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

    for n, d in G.nodes(data=True):
        assert "node_type" in d, f"Node {n} missing node_type"

    return True

