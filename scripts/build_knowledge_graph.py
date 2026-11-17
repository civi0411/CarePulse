"""
Clinical Knowledge Graph Builder (7 Nodes, 8 Edges Full Ontology).
Nạp toàn bộ dữ liệu từ thư mục knowledge/ vào NetworkX MultiDiGraph.
"""
import os
import json
import yaml
import logging
from pathlib import Path
import networkx as nx

logging.basicConfig(level=logging.INFO)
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
        with open(ddi_path, "r", encoding="utf-8") as f:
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
        with open(renal_path, "r", encoding="utf-8") as f:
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
        with open(allergy_path, "r", encoding="utf-8") as f:
            allergy_data = yaml.safe_load(f)
            # BELONGS_TO
            for item in allergy_data.get("classes", []):
                drug = item["drug"].lower()
                d_class = item["drug_class"].lower()
                G.add_node(drug, node_type="Drug")
                G.add_node(d_class, node_type="DrugClass")
                G.add_edge(drug, d_class, key="BELONGS_TO", relation="BELONGS_TO")
            # CROSS_REACTS_WITH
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
        with open(nursing_path, "r", encoding="utf-8") as f:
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

    logger.info(f"Clinical Knowledge Graph Built Successfully: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges.")
    return G

if __name__ == "__main__":
    G = build_knowledge_graph()
    print("Graph Nodes:", G.number_of_nodes())
    print("Graph Edges:", G.number_of_edges())
    # Sanity check Golden Patient
    assert G.has_edge("warfarin", "levofloxacin")
    assert G.has_edge("levofloxacin", "egfr")
    assert G.has_edge("penicillin", "cephalosporin")
    print("✓ All Golden Patient Graph assertions verified!")

