"""
6 Typed Read-Only LLM Tools (v4.1 — Adapter 4 / LLM Plane).
LLM chỉ gọi các công cụ có kiểu (typed, read-only) để đọc dữ liệu ca bệnh và tri thức
thay vì nhận toàn bộ hồ sơ bệnh án thô.
Mỗi công cụ trả về chuẩn: {data, data_quality, coverage_report, fact_ids}.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from core.clinical_domains.doctor.disposition import load_disease_card
from core.clinical_domains.pharmacy.safety_grid import safety_grid
from core.domain.encounter import Encounter
from core.domain.timeline import DerivedTimeline


def get_snapshot(
    encounter: Encounter,
    previous_labs: Optional[Dict[str, Any]] = None,
    as_of: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Tool 1: Ảnh chụp trạng thái ca bệnh tại thời điểm as_of."""
    tl = DerivedTimeline.build(encounter, previous_labs=previous_labs, as_of=as_of)
    return {
        "tool": "get_snapshot",
        "data": {
            "encounter_id": getattr(encounter, "ephemeral_id", "ENC-SESSION-01"),
            "as_of": tl.as_of,
            "treatment_day": tl.treatment_day,
            "vitals": tl.vital_snapshot,
            "problem_list": [p.model_dump() for p in tl.problem_list],
            "allergy_status": tl.allergy_status,
            "allergies": encounter.allergies,
        },
        "data_quality": tl.data_quality,
        "coverage_report": {
            "has_vitals": bool(tl.vital_snapshot),
            "has_primary_diagnosis": encounter.primary_diagnosis is not None,
        },
        "fact_ids": list(tl.fact_catalog.keys()),
    }


def get_lab_trend(
    encounter: Encounter,
    previous_labs: Optional[Dict[str, Any]] = None,
    as_of: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Tool 2: Xu hướng xét nghiệm (Delta tuyệt đối, %, trạng thái preliminary/final)."""
    tl = DerivedTimeline.build(encounter, previous_labs=previous_labs, as_of=as_of)
    return {
        "tool": "get_lab_trend",
        "data": tl.lab_trends,
        "data_quality": {
            "preliminary_labs": tl.data_quality.get("preliminary_labs", []),
            "as_of": tl.as_of,
        },
        "coverage_report": {"lab_count": len(tl.lab_trends)},
        "fact_ids": [v["fact_id"] for v in tl.lab_trends.values() if "fact_id" in v],
    }


def get_med_timeline(
    encounter: Encounter,
    as_of: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Tool 3: Dòng thời gian thuốc (đối chiếu y lệnh kê vs MAR đã thực hiện + DOT)."""
    tl = DerivedTimeline.build(encounter, as_of=as_of)
    return {
        "tool": "get_med_timeline",
        "data": {
            "medication_reconciliation": tl.medication_reconciliation,
            "days_of_therapy": tl.days_of_therapy,
            "active_medications": encounter.active_medications,
        },
        "data_quality": {
            "medication_history_status": tl.medication_history_status,
            "has_mar_records": tl.data_quality.get("has_mar_records", False),
        },
        "coverage_report": {
            "orders_count": len(tl.medication_reconciliation),
            "mar_drugs_tracked": len(tl.days_of_therapy),
        },
        "fact_ids": [m["fact_id"] for m in tl.medication_reconciliation if "fact_id" in m],
    }


def get_encounter_events(encounter: Encounter) -> Dict[str, Any]:
    """Tool 4: Danh sách sự kiện cận lâm sàng (ServiceRequest, DiagnosticReport, MicrobiologyAST)."""
    fact_ids: List[str] = []
    events: List[Dict[str, Any]] = []
    for idx, rep in enumerate(encounter.diagnostic_reports, 1):
        fid = f"FACT-REP-{idx:03d}"
        fact_ids.append(fid)
        events.append({
            "fact_id": fid,
            "type": "diagnostic_report",
            "title": rep.report_title,
            "impression": rep.impression,
            "reported_at": rep.reported_at,
        })
    for idx, ast in enumerate(encounter.microbiology_ast, 1):
        fid = f"FACT-AST-{idx:03d}"
        fact_ids.append(fid)
        events.append({
            "fact_id": fid,
            "type": "microbiology_ast",
            "organism": ast.organism_name,
            "antibiotic": ast.antibiotic_name,
            "interpretation": ast.interpretation,
            "mic": ast.mic_value,
        })
    return {
        "tool": "get_encounter_events",
        "data": events,
        "data_quality": {"reports_count": len(encounter.diagnostic_reports), "ast_count": len(encounter.microbiology_ast)},
        "coverage_report": {"total_events": len(events)},
        "fact_ids": fact_ids,
    }


def get_guideline_rules(condition_icd10: str) -> Dict[str, Any]:
    """Tool 5: Truy xuất phác đồ chuẩn từ Disease Card (Tier A) kèm metadata phiên bản."""
    card = load_disease_card(condition_icd10.upper())
    if not card:
        return {
            "tool": "get_guideline_rules",
            "data": None,
            "data_quality": {"found": False, "status": "NO_GOLD_CARD"},
            "coverage_report": {"tier": "TIER_B_OR_UNKNOWN"},
            "fact_ids": [],
        }
    return {
        "tool": "get_guideline_rules",
        "data": {
            "icd10": card.get("condition_icd10"),
            "name_vi": card.get("condition_name_vi"),
            "version": card.get("version"),
            "effective_from": card.get("effective_from"),
            "confidence_level": card.get("confidence_level"),
            "disposition_criteria": card.get("disposition_criteria"),
            "candidate_orders": card.get("candidate_orders"),
            "nursing_monitoring_orders": card.get("nursing_monitoring_orders"),
            "daily_trajectory_rules": card.get("daily_trajectory_rules"),
            "evidence": card.get("evidence"),
        },
        "data_quality": {"found": True, "confidence_level": card.get("confidence_level", "HUMAN_REVIEWED")},
        "coverage_report": {"tier": "TIER_A_GOLD_CARD"},
        "fact_ids": [f"FACT-GL-{card.get('condition_icd10', condition_icd10)}"],
    }


def check_constraints(
    proposed_drug: str,
    active_meds: List[str],
    egfr: Optional[float] = None,
    allergies: Optional[List[str]] = None,
    allergy_details: Optional[List[Dict[str, Any]]] = None,
    comorbidities: Optional[List[str]] = None,
    is_pregnant: bool = False,
    is_lactating: bool = False,
    trimester: Optional[int] = None,
    age_days: Optional[int] = None,
) -> Dict[str, Any]:
    """Tool 6: Chạy Phanh An toàn Tiền định (DDI, eGFR, IV, Allergy R1, Pregnancy/LactMed)."""
    drug_res = safety_grid.check_drug_safety(
        proposed_drug=proposed_drug,
        active_meds=active_meds,
        egfr=egfr,
        comorbidities=comorbidities,
        is_pregnant=is_pregnant,
        is_lactating=is_lactating,
        trimester=trimester,
        age_days=age_days,
    )
    allergy_res = safety_grid.check_allergy(
        drug=proposed_drug,
        allergies=allergies or [],
        allergy_details=allergy_details,
    )
    all_blocks = drug_res.get("hard_blocks", []) + allergy_res.get("blocks", [])
    all_warnings = drug_res.get("warnings", []) + allergy_res.get("warnings", [])
    fact_ids = [f"FACT-SAFE-BLK-{i}" for i in range(1, len(all_blocks) + 1)] + [
        f"FACT-SAFE-WRN-{i}" for i in range(1, len(all_warnings) + 1)
    ]
    return {
        "tool": "check_constraints",
        "data": {
            "proposed_drug": proposed_drug,
            "safe": len(all_blocks) == 0,
            "hard_blocks": all_blocks,
            "warnings": all_warnings,
        },
        "data_quality": {"egfr_provided": egfr is not None, "allergy_checked": allergies is not None},
        "coverage_report": {"blocks_count": len(all_blocks), "warnings_count": len(all_warnings)},
        "fact_ids": fact_ids,
    }


def query_kg_subgraph(
    center_node: str,
    depth: int = 1,
    relation_filter: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Tool 7: Truy vấn đồ thị con xung quanh một nút tri thức trong Clinical Knowledge Graph."""
    from core.infrastructure.kg.service import ClinicalKnowledgeGraphService

    kg_service = ClinicalKnowledgeGraphService()
    G = kg_service.graph

    center_clean = center_node.strip()
    target_node = None
    if G.has_node(center_clean):
        target_node = center_clean
    else:
        for n in G.nodes():
            if str(n).lower() == center_clean.lower():
                target_node = n
                break

    if target_node is None:
        return {
            "tool": "query_kg_subgraph",
            "data": {"center": center_node, "nodes": [], "edges": []},
            "data_quality": {"found": False, "center_node": center_node},
            "coverage_report": {"node_count": 0, "edge_count": 0},
            "fact_ids": [],
        }

    nodes = {target_node}
    edges_out: List[Dict[str, Any]] = []
    fact_ids: List[str] = []

    for u, v, k, d in G.out_edges(target_node, keys=True, data=True):
        rel = d.get("relation", "")
        if relation_filter and rel not in relation_filter:
            continue
        nodes.add(v)
        fid = f"FACT-KG-{len(edges_out)+1:03d}"
        fact_ids.append(fid)
        edges_out.append({
            "fact_id": fid,
            "source": u,
            "target": v,
            "relation": rel,
            "attributes": {k_attr: v_attr for k_attr, v_attr in d.items() if k_attr != "relation"},
        })

    for u, v, k, d in G.in_edges(target_node, keys=True, data=True):
        rel = d.get("relation", "")
        if relation_filter and rel not in relation_filter:
            continue
        nodes.add(u)
        fid = f"FACT-KG-{len(edges_out)+1:03d}"
        fact_ids.append(fid)
        edges_out.append({
            "fact_id": fid,
            "source": u,
            "target": v,
            "relation": rel,
            "attributes": {k_attr: v_attr for k_attr, v_attr in d.items() if k_attr != "relation"},
        })

    node_details = []
    for n in nodes:
        attrs = dict(G.nodes[n])
        node_details.append({
            "id": n,
            "node_type": attrs.get("node_type", "Unknown"),
            "display_name": attrs.get("display_name") or attrs.get("name_vi") or attrs.get("name_en") or str(n),
        })

    return {
        "tool": "query_kg_subgraph",
        "data": {
            "center": target_node,
            "nodes": node_details,
            "edges": edges_out,
        },
        "data_quality": {"found": True, "node_type": G.nodes[target_node].get("node_type")},
        "coverage_report": {"node_count": len(node_details), "edge_count": len(edges_out)},
        "fact_ids": fact_ids,
    }


def search_clinical_evidence(
    query: str,
    domain: Optional[str] = None,
    top_k: int = 3,
    role: Optional[str] = None,
    task: Optional[str] = None,
    encounter: Optional[Encounter] = None,
    runtime_overrides: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Tool 8: Tìm kiếm bằng chứng và hướng dẫn lâm sàng (RAG) từ kho tri thức chuẩn hóa (Dual-Vector + FilterEngine)."""
    from core.infrastructure.vector.qdrant_store import get_unified_vector_store

    store = get_unified_vector_store()
    trace_info = None

    if role:
        hits, trace = store.retrieve_with_filter_engine(
            query=query,
            role=role,
            task=task,
            encounter=encounter,
            runtime_overrides=runtime_overrides,
        )
        trace_info = trace.model_dump() if hasattr(trace, "model_dump") else trace
    else:
        hits = store.search_chunks(query=query, domain=domain, limit=top_k)

    fact_ids: List[str] = []
    evidence_items: List[Dict[str, Any]] = []
    for idx, hit in enumerate(hits, 1):
        fid = f"FACT-EVID-{idx:03d}"
        fact_ids.append(fid)
        evidence_items.append({
            "fact_id": fid,
            "title": hit.get("title") or hit.get("doc_title", "Tài liệu Y khoa"),
            "source_id": hit.get("source_id", "src-clinical-evidence"),
            "domain": hit.get("domain", domain or "general"),
            "doc_type": hit.get("doc_type", "guideline"),
            "score": hit.get("score", 1.0),
            "snippet": (hit.get("text") or hit.get("content") or "")[:400],
        })

    return {
        "tool": "search_clinical_evidence",
        "data": evidence_items,
        "data_quality": {
            "hits_count": len(evidence_items),
            "query": query,
            "filter_trace": trace_info,
        },
        "coverage_report": {"domain": domain or role or "all", "retrieved_count": len(evidence_items)},
        "fact_ids": fact_ids,
    }


def check_drug_lab_interferences(
    active_meds: List[str],
    abnormal_loincs: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Tool 9 (R&D CLS Detective): Kiểm tra cạnh Drug -[ALTERS_LAB]-> LabTest để tách nhiễu thuốc vs bệnh lý thực."""
    from core.infrastructure.kg.drug_normalizer import drug_normalizer
    from core.infrastructure.kg.service import ClinicalKnowledgeGraphService

    G = ClinicalKnowledgeGraphService().graph
    loinc_filter = {l.strip() for l in (abnormal_loincs or []) if l}
    matches: List[Dict[str, Any]] = []
    fact_ids: List[str] = []

    for med in active_meds:
        norm = drug_normalizer.normalize(med)
        d_key = str(norm["key"]).lower() if norm.get("is_mapped") and norm.get("key") else med.strip().lower()
        if not G.has_node(d_key):
            continue
        for _, target_loinc, _, edge_data in G.out_edges(d_key, keys=True, data=True):
            if edge_data.get("relation") != "ALTERS_LAB":
                continue
            if loinc_filter and str(target_loinc) not in loinc_filter:
                continue
            fid = f"FACT-DRUGLAB-{len(matches) + 1:03d}"
            fact_ids.append(fid)
            matches.append({
                "fact_id": fid,
                "drug": d_key,
                "loinc": target_loinc,
                "test_name": G.nodes[target_loinc].get("name_vi", str(target_loinc)),
                "direction": edge_data.get("direction"),
                "is_artifact": bool(edge_data.get("is_artifact", False)),
                "interference_type": edge_data.get("interference_type", ""),
                "mechanism": edge_data.get("mechanism", ""),
                "clinical_action": edge_data.get("clinical_action", ""),
                "source_id": edge_data.get("source_id", "src-clinical-kg"),
            })

    return {
        "tool": "check_drug_lab_interferences",
        "data": matches,
        "data_quality": {"checked_meds": len(active_meds), "matched_edges": len(matches)},
        "coverage_report": {"artifacts_found": sum(1 for m in matches if m["is_artifact"])},
        "fact_ids": fact_ids,
    }


def compute_multivariate_slopes(
    encounter: Encounter,
    previous_labs: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Tool 10 (R&D Radar Sớm): Tính vận tốc biến thiên đa biến từ DerivedTimeline và trạng thái ModelRegistry."""
    from core.infrastructure.ml.model_registry import ModelRegistry

    tl = DerivedTimeline.build(encounter, previous_labs=previous_labs)
    registry = ModelRegistry()
    active_models = registry.list_active_models()
    fact_ids = [v["fact_id"] for v in tl.lab_trends.values() if "fact_id" in v]
    return {
        "tool": "compute_multivariate_slopes",
        "data": {
            "lab_trends": tl.lab_trends,
            "vital_snapshot": tl.vital_snapshot,
            "active_ml_models": active_models,
        },
        "data_quality": tl.data_quality,
        "coverage_report": {"tracked_labs": len(tl.lab_trends), "active_ml_count": len(active_models)},
        "fact_ids": fact_ids,
    }


def simulate_what_if(
    proposed_drug: str,
    active_meds: List[str],
    hypothetical_egfr: Optional[float] = None,
    allergies: Optional[List[str]] = None,
    comorbidities: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Tool 11 (R&D Counterfactual Simulator): Mô phỏng phản thực SafetyGrid trên thay đổi giả định (<30ms)."""
    return {
        **check_constraints(
            proposed_drug=proposed_drug,
            active_meds=active_meds,
            egfr=hypothetical_egfr,
            allergies=allergies,
            comorbidities=comorbidities,
        ),
        "tool": "simulate_what_if",
        "hypothetical_egfr": hypothetical_egfr,
    }


CLINICAL_TOOLS_REGISTRY: Dict[str, Any] = {
    "get_snapshot": get_snapshot,
    "get_lab_trend": get_lab_trend,
    "get_med_timeline": get_med_timeline,
    "get_encounter_events": get_encounter_events,
    "get_guideline_rules": get_guideline_rules,
    "check_constraints": check_constraints,
    "query_kg_subgraph": query_kg_subgraph,
    "search_clinical_evidence": search_clinical_evidence,
}

RD_INVESTIGATION_TOOLS_REGISTRY: Dict[str, Any] = {
    "check_drug_lab_interferences": check_drug_lab_interferences,
    "compute_multivariate_slopes": compute_multivariate_slopes,
    "simulate_what_if": simulate_what_if,
}

ALL_CLINICAL_TOOLS_REGISTRY: Dict[str, Any] = {
    **CLINICAL_TOOLS_REGISTRY,
    **RD_INVESTIGATION_TOOLS_REGISTRY,
}

CLINICAL_TOOLS_SCHEMA: List[Dict[str, Any]] = [
    {
        "name": "get_snapshot",
        "description": "Ảnh chụp trạng thái ca bệnh (vitals, problem list, allergies, eGFR) không chứa PHI.",
        "parameters": {
            "type": "object",
            "properties": {
                "encounter": {"type": "object", "description": "Đối tượng ca bệnh"},
            },
            "required": ["encounter"],
        },
    },
    {
        "name": "get_lab_trend",
        "description": "Xu hướng xét nghiệm lâm sàng (Delta tuyệt đối, %, trạng thái preliminary/final).",
        "parameters": {
            "type": "object",
            "properties": {
                "encounter": {"type": "object", "description": "Đối tượng ca bệnh"},
            },
            "required": ["encounter"],
        },
    },
    {
        "name": "get_med_timeline",
        "description": "Dòng thời gian thuốc đối chiếu y lệnh kê vs MAR đã thực hiện + DOT.",
        "parameters": {
            "type": "object",
            "properties": {
                "encounter": {"type": "object", "description": "Đối tượng ca bệnh"},
            },
            "required": ["encounter"],
        },
    },
    {
        "name": "get_encounter_events",
        "description": "Danh sách sự kiện cận lâm sàng (ServiceRequest, DiagnosticReport, MicrobiologyAST).",
        "parameters": {
            "type": "object",
            "properties": {
                "encounter": {"type": "object", "description": "Đối tượng ca bệnh"},
            },
            "required": ["encounter"],
        },
    },
    {
        "name": "get_guideline_rules",
        "description": "Truy xuất phác đồ chuẩn từ Disease Card (Tier A) theo mã ICD-10.",
        "parameters": {
            "type": "object",
            "properties": {
                "condition_icd10": {"type": "string", "description": "Mã bệnh ICD-10 (vd: J18.9)"},
            },
            "required": ["condition_icd10"],
        },
    },
    {
        "name": "check_constraints",
        "description": "Chạy Phanh An toàn Tiền định (DDI, eGFR, IV, Allergy, Thai kỳ/Cho con bú).",
        "parameters": {
            "type": "object",
            "properties": {
                "proposed_drug": {"type": "string", "description": "Tên hoạt chất đề xuất"},
                "active_meds": {"type": "array", "items": {"type": "string"}, "description": "Thuốc đang dùng"},
                "egfr": {"type": "number", "description": "Mức lọc cầu thận eGFR"},
                "allergies": {"type": "array", "items": {"type": "string"}, "description": "Tiền sử dị ứng"},
            },
            "required": ["proposed_drug", "active_meds"],
        },
    },
    {
        "name": "query_kg_subgraph",
        "description": "Truy vấn đồ thị con xung quanh một nút tri thức trong Clinical Knowledge Graph.",
        "parameters": {
            "type": "object",
            "properties": {
                "center_node": {"type": "string", "description": "Tên đỉnh trung tâm (thuốc, ICD-10, LOINC)"},
                "depth": {"type": "integer", "description": "Độ sâu đồ thị con (mặc định 1)"},
            },
            "required": ["center_node"],
        },
    },
    {
        "name": "search_clinical_evidence",
        "description": "Tìm kiếm bằng chứng và hướng dẫn lâm sàng (RAG) từ kho tri thức chuẩn hóa Unified Qdrant.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Câu truy vấn lâm sàng"},
                "domain": {"type": "string", "description": "doctor | pharmacy | nursing"},
                "top_k": {"type": "integer", "description": "Số lượng chunk trả về"},
            },
            "required": ["query"],
        },
    },
]

RD_INVESTIGATION_TOOLS_SCHEMA: List[Dict[str, Any]] = [
    {
        "name": "check_drug_lab_interferences",
        "description": "Kiểm tra cạnh Drug -[ALTERS_LAB]-> LabTest trong KG để phân biệt nhiễu xét nghiệm do thuốc vs bệnh lý thực.",
        "parameters": {
            "type": "object",
            "properties": {
                "active_meds": {"type": "array", "items": {"type": "string"}, "description": "Thuốc đang dùng"},
                "abnormal_loincs": {"type": "array", "items": {"type": "string"}, "description": "Mã LOINC bất thường"},
            },
            "required": ["active_meds"],
        },
    },
    {
        "name": "compute_multivariate_slopes",
        "description": "Tính vận tốc biến thiên cận lâm sàng và liệt kê ML model ACTIVE từ ModelRegistry.",
        "parameters": {
            "type": "object",
            "properties": {
                "encounter": {"type": "object", "description": "Đối tượng ca bệnh"},
            },
            "required": ["encounter"],
        },
    },
    {
        "name": "simulate_what_if",
        "description": "Mô phỏng phản thực SafetyGrid trên các giả định eGFR hoặc thuốc thay thế (<30ms).",
        "parameters": {
            "type": "object",
            "properties": {
                "proposed_drug": {"type": "string", "description": "Thuốc giả định"},
                "active_meds": {"type": "array", "items": {"type": "string"}, "description": "Thuốc đang dùng"},
                "hypothetical_egfr": {"type": "number", "description": "Mức lọc cầu thận giả định"},
            },
            "required": ["proposed_drug", "active_meds"],
        },
    },
]

ALL_CLINICAL_TOOLS_SCHEMA: List[Dict[str, Any]] = CLINICAL_TOOLS_SCHEMA + RD_INVESTIGATION_TOOLS_SCHEMA


