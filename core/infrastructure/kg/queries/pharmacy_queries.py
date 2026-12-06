"""Truy vấn GraphRAG Dược lâm sàng (DDI, Chỉnh liều thận, Dị ứng chéo, IV, LactMed, QĐ 5948)."""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
import networkx as nx

logger = logging.getLogger(__name__)


def _resolve_drug_key(graph: nx.MultiDiGraph, raw: str) -> str:
    clean = str(raw or "").strip().lower()
    if not clean:
        return ""
    if graph.has_node(clean):
        return clean
    try:
        from core.infrastructure.kg.drug_normalizer import drug_normalizer

        norm = drug_normalizer.normalize(raw)
        if norm.get("is_mapped") and norm.get("key"):
            k = str(norm["key"]).lower()
            if graph.has_node(k):
                return k
    except Exception as exc:
        logger.debug("Drug key normalization fallback for %s: %s", raw, exc)
    return clean


def retrieve_drug_graph_facts(
    graph: nx.MultiDiGraph,
    drug_keys: List[str],
    allergies: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """GraphRAG Retrieval cho Phân hệ Dược: Drug -> DrugClass -> Cross-Allergy / DDI / OrganFunction."""
    facts: List[Dict[str, Any]] = []
    clean_keys: List[str] = []
    for raw_k in drug_keys:
        rk = _resolve_drug_key(graph, raw_k)
        if rk and rk not in clean_keys:
            clean_keys.append(rk)
    allergy_set = {a.lower().strip() for a in (allergies or []) if a}

    for k in clean_keys:
        if not graph.has_node(k):
            continue
        node_data = graph.nodes[k]
        for _, target_cls, edge_data in graph.out_edges(k, data=True):
            rel = edge_data.get("relation")
            if rel == "BELONGS_TO":
                facts.append({
                    "source_id": "src-pharmacist-safety-grid",
                    "relation": "BELONGS_TO",
                    "drug": k,
                    "drug_class": target_cls,
                    "atc_code": node_data.get("atc_code"),
                    "text": f"Hoạt chất {node_data.get('name_vi', k)} thuộc nhóm dược lý {target_cls}.",
                })
                for _, cross_cls, cr_data in graph.out_edges(target_cls, data=True):
                    if cr_data.get("relation") == "CROSS_REACTS_WITH" and cross_cls != target_cls:
                        if not allergy_set or cross_cls in allergy_set:
                            facts.append({
                                "source_id": "src-pharmacist-safety-grid",
                                "relation": "CROSS_REACTS_WITH",
                                "drug": k,
                                "source_class": target_cls,
                                "target_class": cross_cls,
                                "risk_percentage": cr_data.get("risk_percentage", 0.0),
                                "severity": cr_data.get("severity", "WARNING"),
                                "text": f"Dị ứng chéo đồ thị ({target_cls} ↔ {cross_cls}, nguy cơ {int(float(cr_data.get('risk_percentage', 0)) * 100)}%): {cr_data.get('advice', '')}",
                            })
            elif rel == "DOSE_ADJUSTED_FOR":
                facts.append({
                    "source_id": "src-pharmacist-safety-grid",
                    "relation": "DOSE_ADJUSTED_FOR",
                    "drug": k,
                    "organ_metric": target_cls,
                    "threshold": edge_data.get("threshold"),
                    "text": f"Chỉnh liều đồ thị ({k} theo {target_cls} < {edge_data.get('threshold')}): {edge_data.get('action')} -> {edge_data.get('new_dose')}",
                })
            elif rel == "LACTATION_RISK":
                facts.append({
                    "source_id": edge_data.get("source_id", "SRC_NCBI_LACTMED_2024"),
                    "relation": "LACTATION_RISK",
                    "drug": k,
                    "risk_level": edge_data.get("risk_level"),
                    "rid_pct": edge_data.get("relative_infant_dose_pct"),
                    "text": f"Đánh giá cho con bú ({k}): Mức độ nguy cơ {edge_data.get('risk_level')}. {edge_data.get('summary', '')}",
                })
            elif rel == "SAFETY_CONSTRAINT" and target_cls in ("organ-kidney", "state-pregnancy"):
                facts.append({
                    "source_id": edge_data.get("source_id", "src-vn-duoc-thu-2022"),
                    "relation": "SAFETY_CONSTRAINT",
                    "drug": k,
                    "severity": edge_data.get("severity", "MAJOR"),
                    "text": f"Ràng buộc an toàn ({k} -> {target_cls}): {edge_data.get('mechanism', '')} Xử trí: {edge_data.get('management', '')}".strip(),
                })

    for i in range(len(clean_keys)):
        for j in range(i + 1, len(clean_keys)):
            d1, d2 = clean_keys[i], clean_keys[j]
            if not (graph.has_node(d1) and graph.has_node(d2)) or not graph.has_edge(d1, d2):
                continue
            for _, edge_data in graph.get_edge_data(d1, d2).items():
                rel = edge_data.get("relation")
                if rel == "IV_INCOMPATIBLE_WITH":
                    facts.append({
                        "source_id": edge_data.get("source_id", "src-vn-duoc-thu-2022"),
                        "relation": "IV_INCOMPATIBLE_WITH",
                        "drug_pair": [d1, d2],
                        "severity": edge_data.get("adult_severity", "WARNING"),
                        "text": f"Tương kỵ tĩnh mạch ({d1} ↔ {d2}): {edge_data.get('adult_message', '')}. Hành động: {edge_data.get('nursing_action', '')}",
                    })
                elif rel == "BYT_5948_CONTRAINDICATED":
                    facts.append({
                        "source_id": edge_data.get("source_id", "S-BYT-5948-2021"),
                        "relation": "BYT_5948_CONTRAINDICATED",
                        "drug_pair": [d1, d2],
                        "severity": "CRITICAL",
                        "text": f"Chống chỉ định tuyệt đối QĐ 5948/QĐ-BYT ({d1} ↔ {d2}): {edge_data.get('consequence', '')}. Xử trí: {edge_data.get('management', '')}",
                    })
                elif rel == "INTERACTS_WITH":
                    facts.append({
                        "source_id": edge_data.get("source_id", "src-pharmacist-safety-grid"),
                        "relation": "INTERACTS_WITH",
                        "drug_pair": [d1, d2],
                        "severity": edge_data.get("severity", "MAJOR"),
                        "text": f"Tương tác dược lý ({d1} ↔ {d2}, mức {edge_data.get('severity', 'MAJOR')}): {edge_data.get('mechanism', '')} Xử trí: {edge_data.get('management', '')}".strip(),
                    })
    return facts


def check_iv_incompatibility(
    graph: nx.MultiDiGraph,
    drug_a: str,
    drug_b: str,
    age_days: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Kiểm tra tương kỵ đường truyền tĩnh mạch (IV Y-site) giữa 2 hoạt chất."""
    d_a = drug_a.lower().strip()
    d_b = drug_b.lower().strip()
    if not (graph.has_node(d_a) and graph.has_node(d_b)) or not graph.has_edge(d_a, d_b):
        return []

    results: List[Dict[str, Any]] = []
    for _, edge_data in graph.get_edge_data(d_a, d_b).items():
        if edge_data.get("relation") != "IV_INCOMPATIBLE_WITH":
            continue
        is_neonate = (
            edge_data.get("age_dependent")
            and age_days is not None
            and age_days <= int(edge_data.get("neonate_cutoff_days", 28))
        )
        results.append({
            "rule_id": edge_data.get("rule_id"),
            "drug_a": d_a,
            "drug_b": d_b,
            "is_neonate": is_neonate,
            "severity": edge_data.get("neonate_severity", "CRITICAL") if is_neonate else edge_data.get("adult_severity", "WARNING"),
            "message": edge_data.get("neonate_message") if is_neonate else edge_data.get("adult_message", ""),
            "nursing_action": edge_data.get("nursing_action", ""),
            "source_id": edge_data.get("source_id", "src-vn-duoc-thu-2022"),
        })
    return results


def get_lactation_safety(graph: nx.MultiDiGraph, drug: str) -> Optional[Dict[str, Any]]:
    """Tra cứu mức độ an toàn cho con bú (LactMed / Dược thư Quốc gia VN)."""
    d_clean = drug.lower().strip()
    if not graph.has_node(d_clean):
        return None
    for _, target, edge_data in graph.out_edges(d_clean, data=True):
        if edge_data.get("relation") == "LACTATION_RISK":
            return {
                "drug": d_clean,
                "target_state": target,
                "risk_level": edge_data.get("risk_level", "UNKNOWN"),
                "relative_infant_dose_pct": edge_data.get("relative_infant_dose_pct"),
                "safety_assessment": edge_data.get("safety_assessment", ""),
                "summary": edge_data.get("summary", ""),
                "source_id": edge_data.get("source_id", "SRC_NCBI_LACTMED_2023"),
            }
    return None


def check_byt_5948_contraindication(
    graph: nx.MultiDiGraph,
    drug_a: str,
    drug_b: str,
) -> Optional[Dict[str, Any]]:
    """Kiểm tra cặp thuốc chống chỉ định tuyệt đối theo Quyết định 5948/QĐ-BYT Bộ Y tế."""
    d_a = drug_a.lower().strip()
    d_b = drug_b.lower().strip()
    if not (graph.has_node(d_a) and graph.has_node(d_b)) or not graph.has_edge(d_a, d_b):
        return None
    for _, edge_data in graph.get_edge_data(d_a, d_b).items():
        if edge_data.get("relation") == "BYT_5948_CONTRAINDICATED":
            return {
                "drug_a": d_a,
                "drug_b": d_b,
                "stt": edge_data.get("stt"),
                "severity": "CRITICAL",
                "mechanism": edge_data.get("mechanism", ""),
                "consequence": edge_data.get("consequence", ""),
                "management": edge_data.get("management", "Chống chỉ định phối hợp theo QĐ 5948/QĐ-BYT."),
                "source_id": edge_data.get("source_id", "S-BYT-5948-2021"),
            }
    return None


def get_byt_5948_contraindications(graph: nx.MultiDiGraph, drug: str) -> List[Dict[str, Any]]:
    """Liệt kê toàn bộ các thuốc bị chống chỉ định tuyệt đối với một hoạt chất theo QĐ 5948/QĐ-BYT."""
    d_clean = drug.lower().strip()
    if not graph.has_node(d_clean):
        return []
    results: List[Dict[str, Any]] = []
    for _, partner, edge_data in graph.out_edges(d_clean, data=True):
        if edge_data.get("relation") == "BYT_5948_CONTRAINDICATED":
            p_data = graph.nodes.get(partner, {})
            results.append({
                "drug": d_clean,
                "contraindicated_partner": partner,
                "partner_name_vi": p_data.get("name_vi", partner),
                "stt": edge_data.get("stt"),
                "mechanism": edge_data.get("mechanism", ""),
                "consequence": edge_data.get("consequence", ""),
                "management": edge_data.get("management", ""),
                "source_id": edge_data.get("source_id", "S-BYT-5948-2021"),
            })
    return results

