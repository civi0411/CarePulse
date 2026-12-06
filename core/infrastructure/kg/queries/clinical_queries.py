"""Truy vấn Lâm sàng & Điều dưỡng trên Knowledge Graph (Hub/Cluster, NANDA, CLS, Syndrome, WHO Chapters)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional
import networkx as nx


def get_hub_and_cluster_for_condition(graph: nx.MultiDiGraph, icd_code: str) -> Dict[str, Any]:
    """Truy xuất Chuyên khoa (Hub) và Cụm bệnh liên khoa (Cluster) quản lý mã ICD-10."""
    code_upper = icd_code.upper().strip()
    if not graph.has_node(code_upper):
        prefix = code_upper.split(".")[0]
        if graph.has_node(prefix):
            code_upper = prefix
        else:
            return {"icd_code": icd_code, "hubs": [], "clusters": []}

    hubs: List[Dict[str, Any]] = []
    clusters: List[Dict[str, Any]] = []
    for _, target, edge_data in graph.out_edges(code_upper, data=True):
        rel = edge_data.get("relation")
        t_data = graph.nodes.get(target, {})
        if rel == "MANAGED_BY_HUB":
            hubs.append({
                "hub_id": target,
                "hub_name": edge_data.get("hub_name") or t_data.get("display_name", target),
                "department_type": t_data.get("department_type"),
                "lead_focus": t_data.get("lead_focus"),
            })
        elif rel == "PART_OF_CLUSTER":
            clusters.append({
                "cluster_id": target,
                "cluster_name": edge_data.get("cluster_name") or t_data.get("display_name", target),
                "lead_department": t_data.get("lead_department"),
            })

    return {
        "icd_code": code_upper,
        "condition_name": graph.nodes[code_upper].get("name_vi", ""),
        "hubs": hubs,
        "clusters": clusters,
    }


def get_nanda_care_plan(graph: nx.MultiDiGraph, nanda_id_or_code: str) -> Optional[Dict[str, Any]]:
    """Truy xuất cấu trúc Chăm sóc điều dưỡng: NANDA Diagnosis -> NOC Outcomes & NIC Interventions."""
    nid = nanda_id_or_code.strip()
    if not graph.has_node(nid):
        candidates = [
            n for n, d in graph.nodes(data=True)
            if d.get("node_type") == "NANDADiagnosis"
            and (nid.lower() in str(n).lower() or nid.lower() in str(d.get("display_name", "")).lower())
        ]
        if not candidates:
            return None
        nid = candidates[0]

    n_data = graph.nodes[nid]
    noc_outcomes: List[Dict[str, Any]] = []
    nic_interventions: List[Dict[str, Any]] = []
    for _, target, edge_data in graph.out_edges(nid, data=True):
        rel = edge_data.get("relation")
        t_data = graph.nodes.get(target, {})
        if rel == "NOC_OUTCOME":
            noc_outcomes.append({"noc_id": target, "outcome_text": edge_data.get("outcome_text") or t_data.get("text", "")})
        elif rel == "NANDA_INTERVENTION":
            nic_interventions.append({"nic_id": target, "intervention_name": edge_data.get("intervention_name") or t_data.get("text", "")})

    return {
        "nanda_id": nid,
        "display_name": n_data.get("display_name", nid),
        "procedure": n_data.get("procedure", ""),
        "noc_outcomes": noc_outcomes,
        "nic_interventions": nic_interventions,
    }


def get_cls_triggers(graph: nx.MultiDiGraph, finding_code: str = "") -> List[Dict[str, Any]]:
    """Tra cứu các quy tắc phanh an toàn liên phân hệ cận lâm sàng (CLS Triggers)."""
    return [
        {
            "finding_code": u,
            "target_or_action": v,
            "trigger_id": d.get("trigger_id"),
            "action": d.get("action"),
            "min_authority_tier": d.get("min_authority_tier"),
            "tier_c_action": d.get("tier_c_action"),
            "blocked_atc_codes": d.get("blocked_atc_codes", []),
            "held_atc_codes": d.get("held_atc_codes", []),
            "mandatory_orders": d.get("mandatory_orders", []),
            "source_id": d.get("source_id"),
        }
        for u, v, d in graph.edges(data=True)
        if d.get("relation") == "CLS_TRIGGERS_ACTION" and (not finding_code or u == finding_code)
    ]


def get_conflict_resolutions(graph: nx.MultiDiGraph, specialty_id: str = "") -> List[Dict[str, Any]]:
    """Tra cứu các quy tắc giải quyết xung đột phác đồ liên chuyên khoa."""
    return [
        {
            "specialty_id": u,
            "conflict_id": v,
            "clinical_situation": graph.nodes.get(v, {}).get("clinical_situation", ""),
            "priority": d.get("priority", ""),
            "reversal_protocol": d.get("reversal_protocol", {}),
            "action": d.get("action", ""),
            "rule": d.get("rule", ""),
            "source_id": d.get("source_id", ""),
        }
        for u, v, d in graph.edges(data=True)
        if d.get("relation") == "CONFLICT_RESOLUTION" and (not specialty_id or u == specialty_id)
    ]


def get_imaging_finding(graph: nx.MultiDiGraph, code: str) -> Optional[Dict[str, Any]]:
    """Tra cứu thông tin chi tiết một tổn thương/sóng FIND_* trong KG."""
    if graph.has_node(code) and graph.nodes[code].get("node_type") == "ImagingFinding":
        return dict(graph.nodes[code])
    return None


def resolve_syndrome_clusters(
    graph: nx.MultiDiGraph,
    symptoms: List[str],
    icd10_hint: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Ánh xạ triệu chứng hoặc mã ICD-10 về 8 Cụm Hội chứng chuẩn trong KG."""
    sym_set = {str(s).strip().lower() for s in (symptoms or []) if s}
    icd_up = (icd10_hint or "").strip().upper()
    scores: Dict[str, int] = {}

    for n, nd in graph.nodes(data=True):
        if nd.get("node_type") != "SyndromeCluster":
            continue
        hit = 0
        if icd_up and any(icd_up.startswith(b) for b in nd.get("icd10_blocks", [])):
            hit += 5
        for u, _, d in graph.in_edges(n, data=True):
            if d.get("relation") == "TRIGGERS_CLUSTER" and str(u).lower() in sym_set:
                hit += 2
        if icd_up and graph.has_edge(n, icd_up):
            hit += 5
        if hit > 0:
            scores[n] = hit

    return [
        {
            "cluster_id": cid,
            "score": sc,
            "name_vi": graph.nodes[cid].get("name_vi", cid),
            "must_not_miss_icds": graph.nodes[cid].get("must_not_miss_icds", []),
            "stat_workup_loinc": graph.nodes[cid].get("stat_workup_loinc", []),
        }
        for cid, sc in sorted(scores.items(), key=lambda x: x[1], reverse=True)
    ]


def get_guideline_source_for_icd(graph: nx.MultiDiGraph, icd10: str) -> str:
    """Tra cứu động guideline source_id của một mã ICD-10 từ KG."""
    code = (icd10 or "").strip().upper()
    if code and graph.has_node(code):
        src = graph.nodes[code].get("guideline_source_id")
        if src:
            return str(src)
        for _, v, d in graph.out_edges(code, data=True):
            if d.get("relation") == "EVIDENCED_BY":
                return str(v)
    return "src-byt-inpatient-pathways-2026"


def _icd_tuple(raw: str) -> tuple[str, int]:
    clean = str(raw or "").strip().upper()
    if not clean:
        return ("", -1)
    letter = clean[0]
    digits = clean[1:3]
    return (letter, int(digits) if digits.isdigit() else 0)


def get_tier_c_chapter_fallback(graph: nx.MultiDiGraph, icd10: str) -> Dict[str, Any]:
    """Tra cứu gói tầm soát nền tảng & guardrails từ 21 Chương WHO ICD-10 trong KG."""
    code = (icd10 or "").strip().upper()
    c_tup = _icd_tuple(code)
    if c_tup[0]:
        for _, nd in graph.nodes(data=True):
            if nd.get("node_type") != "WHOChapter":
                continue
            rng = str(nd.get("code_range") or "")
            if "-" in rng:
                start, end = rng.split("-", 1)
                if start and end and _icd_tuple(start) <= c_tup <= _icd_tuple(end):
                    return {
                        "chapter": nd.get("chapter"),
                        "name_vi": nd.get("name_vi"),
                        "baseline_workup": nd.get("baseline_workup", []),
                        "safe_guardrails": nd.get("safe_guardrails", []),
                    }
    return {
        "chapter": "GENERAL",
        "name_vi": "Tổng quát nội khoa",
        "baseline_workup": [
            {"code": "6690-2", "name": "Tổng phân tích tế bào máu (CBC)", "rationale": "Đánh giá nhiễm trùng và thiếu máu"},
            {"code": "2160-0", "name": "Creatinine & eGFR", "rationale": "Đánh giá chức năng thận trước điều trị"},
            {"code": "2951-2", "name": "Điện giải đồ (Na, K, Cl)", "rationale": "Đánh giá cân bằng điện giải"},
        ],
        "safe_guardrails": ["Yêu cầu bác sĩ chuyên khoa xác nhận chẩn đoán."],
    }


def get_nursing_pathway(graph: nx.MultiDiGraph, icd10: str) -> Dict[str, Any]:
    """Tra cứu động mã NANDA & quy trình CP03 (qt01..qt21) cho mã ICD-10 từ KG."""
    code = (icd10 or "").strip().upper()
    if code and graph.has_node(code):
        for _, v, d in graph.out_edges(code, data=True):
            if d.get("relation") in ("TRIGGERS", "MAPS_TO_NURSING"):
                return {
                    "nanda_code": v,
                    "nanda_label": graph.nodes[v].get("label", graph.nodes[v].get("display_name", v)),
                    "procedure_id": d.get("procedure_id") or "",
                    "monitoring_schedule": d.get("monitoring_schedule", ""),
                }
    return {"nanda_code": "", "nanda_label": "", "procedure_id": "", "monitoring_schedule": ""}

