"""Truy vấn Subgraph, Node Search, và 3-Tier Proxy View cho Clinical Knowledge Graph."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Set
import networkx as nx
import yaml

from core.infrastructure.kg.queries.config import EDGE_RELATION_CONFIG, NODE_TYPE_CONFIG


def get_view(
    graph: nx.MultiDiGraph,
    specialty_id: str = "internal_medicine",
    tenant_id: str = "default_demo_hospital",
) -> Dict[str, Any]:
    """3-Tier KG Proxy View (read-only): Core KG + Specialty Pack + Tenant Overlay."""
    root = Path(__file__).resolve().parents[4] / "knowledge"
    spec_path = root / "specialty_packs" / f"{specialty_id}.yaml"
    specialty_pack: Dict[str, Any] = yaml.safe_load(spec_path.read_text(encoding="utf-8")) or {} if spec_path.exists() else {}

    tenant_dir = root / "hospital_tenants" / tenant_id
    if not tenant_dir.exists():
        tenant_dir = root / "hospital_tenants" / "default_demo_hospital"

    form_path = tenant_dir / "formulary_mapping.yaml"
    formulary = (yaml.safe_load(form_path.read_text(encoding="utf-8")) or {}).get("formulary", []) if form_path.exists() else []

    abg_path = tenant_dir / "wisca_antibiogram.yaml"
    antibiogram_meta: Dict[str, Any] = {}
    if abg_path.exists():
        abg_data = yaml.safe_load(abg_path.read_text(encoding="utf-8")) or {}
        antibiogram_meta = {
            "year": abg_data.get("year"),
            "syndromes": list((abg_data.get("syndromes") or {}).keys()),
            "version": abg_data.get("version"),
        }

    return {
        "core_graph": graph,
        "core_stats": {"nodes": graph.number_of_nodes(), "edges": graph.number_of_edges()},
        "specialty_id": specialty_id,
        "specialty_pack": specialty_pack,
        "tenant_id": tenant_id,
        "tenant_formulary": formulary,
        "tenant_antibiogram": antibiogram_meta,
    }


def search_nodes(
    graph: nx.MultiDiGraph,
    query: str = "",
    node_type: Optional[str] = None,
    limit: int = 20,
) -> List[Dict[str, Any]]:
    """Tìm kiếm node theo từ khóa và phân loại."""
    q = query.lower().strip()
    results = []
    for node_id, data in graph.nodes(data=True):
        n_type = data.get("node_type", "")
        if node_type and n_type.lower() != node_type.lower():
            continue

        if q:
            search_fields = (
                str(node_id).lower(),
                str(data.get("name_vi", "")).lower(),
                str(data.get("name_en", "")).lower(),
                str(data.get("title_vi", "")).lower(),
                str(data.get("label", "")).lower(),
                str(data.get("category", "")).lower(),
                str(data.get("clinical_rationale", "")).lower(),
            )
            if not any(q in f for f in search_fields):
                continue

        cfg = NODE_TYPE_CONFIG.get(n_type, {"color": "#64748b", "size": 16, "label_vi": n_type})
        display_label = data.get("name_vi") or data.get("title_vi") or data.get("label") or str(node_id)
        results.append({
            "id": str(node_id),
            "label": display_label,
            "node_type": n_type,
            "type_label_vi": cfg.get("label_vi", n_type),
            "color": cfg.get("color", "#64748b"),
            "attributes": data,
            "degree": graph.degree(node_id),
        })
        if len(results) >= limit:
            break
    return results


def get_node_details(graph: nx.MultiDiGraph, node_id: str) -> Optional[Dict[str, Any]]:
    """Truy xuất chi tiết một node và các kết nối lân cận (neighbors)."""
    if not graph.has_node(node_id):
        candidates = [n for n in graph.nodes if str(n).lower() == node_id.lower()]
        if not candidates:
            return None
        node_id = candidates[0]

    data = graph.nodes[node_id]
    n_type = data.get("node_type", "Unknown")
    cfg = NODE_TYPE_CONFIG.get(n_type, {"color": "#64748b", "label_vi": n_type})

    out_edges = [
        {
            "target": str(target),
            "target_type": graph.nodes.get(target, {}).get("node_type", "Unknown"),
            "target_label": graph.nodes.get(target, {}).get("name_vi") or graph.nodes.get(target, {}).get("label") or str(target),
            "relation": (rel := edge_data.get("relation", "CONNECTED_TO")),
            "relation_vi": EDGE_RELATION_CONFIG.get(rel, {"label_vi": rel}).get("label_vi", rel),
            "attributes": edge_data,
        }
        for _, target, edge_data in graph.out_edges(node_id, data=True)
    ]

    in_edges = [
        {
            "source": str(source),
            "source_type": graph.nodes.get(source, {}).get("node_type", "Unknown"),
            "source_label": graph.nodes.get(source, {}).get("name_vi") or graph.nodes.get(source, {}).get("label") or str(source),
            "relation": (rel := edge_data.get("relation", "CONNECTED_TO")),
            "relation_vi": EDGE_RELATION_CONFIG.get(rel, {"label_vi": rel}).get("label_vi", rel),
            "attributes": edge_data,
        }
        for source, _, edge_data in graph.in_edges(node_id, data=True)
    ]

    return {
        "id": str(node_id),
        "label": data.get("name_vi") or data.get("title_vi") or data.get("label") or str(node_id),
        "node_type": n_type,
        "type_label_vi": cfg.get("label_vi", n_type),
        "color": cfg.get("color", "#64748b"),
        "attributes": data,
        "outgoing_edges": out_edges,
        "incoming_edges": in_edges,
    }


def _format_viz_edges(graph: nx.MultiDiGraph, nodes: Set[str], prefix: str) -> List[Dict[str, Any]]:
    viz_edges: List[Dict[str, Any]] = []
    for u, v, edge_data in graph.edges(data=True):
        if u in nodes and v in nodes:
            rel = edge_data.get("relation", "CONNECTED_TO")
            rel_cfg = EDGE_RELATION_CONFIG.get(rel, {"color": "#94a3b8", "width": 1.5, "label_vi": rel})
            viz_edges.append({
                "id": f"{prefix}_{len(viz_edges) + 1}_{u}_{v}",
                "source": str(u),
                "target": str(v),
                "relation": rel,
                "relation_vi": rel_cfg.get("label_vi", rel),
                "color": rel_cfg.get("color", "#94a3b8"),
                "width": rel_cfg.get("width", 1.5),
                "dashed": rel_cfg.get("dashed", False),
                "attributes": edge_data,
            })
    return viz_edges


def get_subgraph(
    graph: nx.MultiDiGraph,
    focus_node: Optional[str] = None,
    depth: int = 1,
    max_nodes: int = 40,
    node_types: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Trích xuất đồ thị con (subgraph) phục vụ visualization."""
    if not focus_node or not graph.has_node(focus_node):
        focus_node = "J18.9" if graph.has_node("J18.9") else list(graph.nodes)[0]

    visited_nodes: Set[str] = {focus_node}
    current_layer: Set[str] = {focus_node}

    for _ in range(depth):
        next_layer: Set[str] = set()
        for n in current_layer:
            neighbors = set(graph.successors(n)).union(set(graph.predecessors(n)))
            for nbr in neighbors:
                if node_types and graph.nodes[nbr].get("node_type", "") not in node_types:
                    continue
                next_layer.add(nbr)
                if len(visited_nodes) + len(next_layer) >= max_nodes:
                    break
            if len(visited_nodes) + len(next_layer) >= max_nodes:
                break
        visited_nodes.update(next_layer)
        current_layer = next_layer
        if len(visited_nodes) >= max_nodes:
            break

    if len(visited_nodes) < max_nodes:
        for d in ("warfarin", "levofloxacin", "ceftriaxone", "azithromycin"):
            if graph.has_node(d):
                visited_nodes.add(d)

    viz_nodes = []
    for n in visited_nodes:
        data = graph.nodes[n]
        n_type = data.get("node_type", "Unknown")
        cfg = NODE_TYPE_CONFIG.get(n_type, {"color": "#64748b", "size": 16, "label_vi": n_type})
        label = data.get("name_vi") or data.get("label") or str(n)
        viz_nodes.append({
            "id": str(n),
            "label": label[:32] + "..." if len(label) > 35 else label,
            "full_label": label,
            "node_type": n_type,
            "type_label_vi": cfg.get("label_vi", n_type),
            "color": cfg.get("color", "#64748b"),
            "size": cfg.get("size", 16) * (1.3 if n == focus_node else 1.0),
            "is_focus": (n == focus_node),
            "attributes": data,
        })

    viz_edges = _format_viz_edges(graph, visited_nodes, "edge")
    return {
        "focus_node": focus_node,
        "total_nodes": len(viz_nodes),
        "total_edges": len(viz_edges),
        "nodes": viz_nodes,
        "edges": viz_edges,
    }


_CONDITION_REL_ALLOWLIST = {
    "HAS_CANDIDATE_DDX",
    "INDICATES_WORKUP",
    "REQUIRES_PREREQUISITE_WORKUP",
    "MONITORED_BY",
    "CONTRAINDICATED_IN",
    "RELATIVE_PRECAUTION",
    "CAUSAL_PROGRESSION",
    "SYNERGISTIC_RISK",
    "ACUTE_EMERGENCY_PIVOT",
    "GERIATRIC_TRAP",
    "TRIGGERS",
}
_DRUG_REL_ALLOWLIST = {
    "INTERACTS_WITH",
    "BYT_5948_CONTRAINDICATED",
    "SAFETY_CONSTRAINT",
    "ALTERS_LAB",
    "DOSE_ADJUSTED_FOR",
    "IV_INCOMPATIBLE_WITH",
    "LACTATION_RISK",
}


def _normalize_drug_node(graph: nx.MultiDiGraph, raw_drug: str) -> Optional[str]:
    clean = str(raw_drug or "").strip().lower()
    if not clean:
        return None
    if graph.has_node(clean) and graph.nodes[clean].get("node_type") == "Drug":
        return clean
    try:
        from core.infrastructure.kg.drug_normalizer import drug_normalizer

        norm = drug_normalizer.normalize(raw_drug)
        if norm.get("is_mapped") and norm.get("key"):
            k = str(norm["key"]).lower()
            if graph.has_node(k):
                return k
    except Exception as exc:
        logger.debug("Subgraph drug normalization fallback for %s: %s", raw_drug, exc)
    # Fallback: tách liều (VD: "warfarin 3mg" -> "warfarin")
    head = clean.split()[0].strip(",;()")
    if head and graph.has_node(head) and graph.nodes[head].get("node_type") == "Drug":
        return head
    for n, d in graph.nodes(data=True):
        if d.get("node_type") == "Drug" and str(n).lower() == clean:
            return str(n)
    return None


def get_patient_clinical_subgraph(
    graph: nx.MultiDiGraph,
    symptoms: List[str],
    condition_icd: Optional[str] = "J18.9",
    active_meds: Optional[List[str]] = None,
    proposed_drug: Optional[str] = None,
    condition_icds: Optional[List[str]] = None,
    max_nodes: int = 50,
) -> Dict[str, Any]:
    """Trích xuất đồ thị cá thể hóa đa hạt giống có phân bổ ngân sách nút công bằng giữa Bệnh, Triệu chứng và Thuốc."""
    active_meds = active_meds or []
    patient_nodes: Set[str] = set()
    raw_seeds = list(condition_icds or ([] if not condition_icd else [condition_icd]))
    seeds: List[str] = []
    for raw_icd in raw_seeds:
        c = str(raw_icd or "").strip().upper()
        if not c:
            continue
        if c not in seeds:
            seeds.append(c)
        if "." in c:
            prefix = c.split(".")[0]
            if graph.has_node(prefix) and prefix not in seeds:
                seeds.append(prefix)

    all_drugs_raw = list(active_meds) + ([proposed_drug] if proposed_drug else [])
    resolved_drugs: List[str] = []
    for dr in all_drugs_raw:
        dn = _normalize_drug_node(graph, dr)
        if dn and dn not in resolved_drugs:
            resolved_drugs.append(dn)

    # Phân bổ hạn mức nút để NANDA/NIC của một bệnh không chiếm hết chỗ của Triệu chứng và Thuốc
    reserve_drugs = min(16, len(resolved_drugs) * 3) if resolved_drugs else 0
    reserve_syms = min(10, len(symptoms) * 2) if symptoms else 0
    cond_cap = max(12, max_nodes - reserve_drugs - reserve_syms)

    for icd in seeds:
        if len(patient_nodes) >= cond_cap:
            break
        if icd and graph.has_node(icd):
            patient_nodes.add(icd)
            nanda_added = 0
            for _, target, d in graph.out_edges(icd, data=True):
                rel = d.get("relation")
                if rel in _CONDITION_REL_ALLOWLIST:
                    if rel in ("CONTRAINDICATED_IN", "RELATIVE_PRECAUTION") and resolved_drugs and target not in resolved_drugs:
                        continue
                    patient_nodes.add(target)
                    if rel == "TRIGGERS" and nanda_added < 4:
                        nanda_added += 1
                        for _, task, _ in list(graph.out_edges(target, data=True))[:2]:
                            if len(patient_nodes) < cond_cap:
                                patient_nodes.add(task)
                if len(patient_nodes) >= cond_cap:
                    break

    sym_cap = max_nodes - reserve_drugs
    for s in symptoms:
        if len(patient_nodes) >= sym_cap:
            break
        s_clean = s.strip().lower()
        if not s_clean:
            continue
        for n, d in graph.nodes(data=True):
            if d.get("node_type") in ("Symptom", "Evidence"):
                name_vi = str(d.get("name_vi", "")).lower()
                nid_low = str(n).lower()
                exact_or_word = (
                    s_clean == nid_low
                    or s_clean == name_vi
                    or (len(s_clean) >= 4 and (s_clean in name_vi or s_clean in nid_low))
                )
                if exact_or_word:
                    patient_nodes.add(n)
                    for _, lab, _ in list(graph.out_edges(n, data=True))[:3]:
                        if len(patient_nodes) < sym_cap:
                            patient_nodes.add(lab)
                    break

    for dn in resolved_drugs:
        if len(patient_nodes) >= max_nodes:
            break
        patient_nodes.add(dn)
        for _, target, ed in graph.out_edges(dn, data=True):
            rel = ed.get("relation")
            if rel in _DRUG_REL_ALLOWLIST:
                if rel in ("BYT_5948_CONTRAINDICATED", "INTERACTS_WITH", "IV_INCOMPATIBLE_WITH") and target not in resolved_drugs:
                    continue
                patient_nodes.add(target)
                if len(patient_nodes) >= max_nodes:
                    break

    proposed_norm = _normalize_drug_node(graph, proposed_drug) if proposed_drug else None
    viz_nodes = []
    for n in patient_nodes:
        if not graph.has_node(n):
            continue
        data = graph.nodes[n]
        n_type = data.get("node_type", "Unknown")
        cfg = NODE_TYPE_CONFIG.get(n_type, {"color": "#64748b", "size": 16, "label_vi": n_type})
        label = data.get("name_vi") or data.get("display_name") or data.get("label") or str(n)
        is_warning = bool(proposed_norm and str(n).lower() == proposed_norm.lower())
        viz_nodes.append({
            "id": str(n),
            "label": label[:32] + "..." if len(label) > 35 else label,
            "full_label": label,
            "node_type": n_type,
            "type_label_vi": cfg.get("label_vi", n_type),
            "color": "#ef4444" if is_warning else cfg.get("color", "#64748b"),
            "size": cfg.get("size", 16) * 1.2,
            "attributes": data,
        })

    viz_edges = _format_viz_edges(graph, patient_nodes, "p_edge")
    return {
        "condition": condition_icd,
        "total_nodes": len(viz_nodes),
        "total_edges": len(viz_edges),
        "nodes": viz_nodes,
        "edges": viz_edges,
    }


_EXCLUDED_RELATIONS = frozenset({
    "BYT_5948_CONTRAINDICATED",
    "CROSS_REACTS_WITH",
    "IV_INCOMPATIBLE_WITH",
    "CONTRAINDICATED_IN",
    "SAFETY_CONSTRAINT",
})

_RELATION_PRIORITY = {
    "BYT_5948_CONTRAINDICATED": 100,
    "CROSS_REACTS_WITH": 98,
    "IV_INCOMPATIBLE_WITH": 96,
    "CONTRAINDICATED_IN": 94,
    "SAFETY_CONSTRAINT": 92,
    "ALTERS_LAB": 85,
    "CONFLICT_RESOLUTION": 84,
    "ACUTE_EMERGENCY_PIVOT": 83,
    "DOSE_ADJUSTED_FOR": 82,
    "INTERACTS_WITH": 80,
    "GERIATRIC_TRAP": 79,
    "SYNERGISTIC_RISK": 78,
    "CAUSAL_PROGRESSION": 77,
    "RELATIVE_PRECAUTION": 76,
    "CLS_TRIGGERS_ACTION": 74,
    "LACTATION_RISK": 70,
    "NANDA_INTERVENTION": 65,
    "NOC_OUTCOME": 62,
    "EXECUTES_SOP": 60,
    "SCHEDULES": 58,
    "REQUIRES_PREREQUISITE_WORKUP": 55,
    "MONITORED_BY": 54,
    "INDICATES_WORKUP": 52,
    "HAS_CANDIDATE_DDX": 50,
    "TRIGGERS": 48,
    "BELONGS_TO": 40,
}

_DEFAULT_SOURCE_BY_REL = {
    "BYT_5948_CONTRAINDICATED": "S-BYT-5948-2021",
    "IV_INCOMPATIBLE_WITH": "src-vn-duoc-thu-2022",
    "LACTATION_RISK": "SRC_NCBI_LACTMED_2024",
    "NANDA_INTERVENTION": "src-nanda-i-2023",
    "NOC_OUTCOME": "src-nic-noc-7th",
    "EXECUTES_SOP": "src-nurse-cp03",
}


def _resolve_graph_source_id(rel: str, edge_data: Dict[str, Any]) -> str:
    raw = str(edge_data.get("source_id") or "").strip()
    if raw and raw != "SRC_NCBI_LACTMED_2023":
        return raw
    if rel in _DEFAULT_SOURCE_BY_REL:
        return _DEFAULT_SOURCE_BY_REL[rel]
    if rel in _EXCLUDED_RELATIONS or rel in ("INTERACTS_WITH", "DOSE_ADJUSTED_FOR", "ALTERS_LAB", "RELATIVE_PRECAUTION", "BELONGS_TO"):
        return "src-pharmacist-safety-grid"
    return "src-clinical-kg"


def _format_pruned_edge_claim(graph: nx.MultiDiGraph, u: str, v: str, rel: str, ed: Dict[str, Any]) -> str:
    u_lbl = str(graph.nodes.get(u, {}).get("name_vi") or graph.nodes.get(u, {}).get("label") or u)
    v_lbl = str(graph.nodes.get(v, {}).get("name_vi") or graph.nodes.get(v, {}).get("label") or v)
    detail = (
        ed.get("consequence")
        or ed.get("advice")
        or ed.get("adult_message")
        or ed.get("nursing_action")
        or ed.get("action")
        or ed.get("intervention_name")
        or ed.get("outcome_text")
        or ed.get("mechanism")
        or ed.get("effect")
        or ed.get("summary")
        or ed.get("resolution")
        or ""
    )
    tail = f": {detail}" if detail else ""
    return f"[{rel}] {u_lbl} -> {v_lbl}{tail}"


def extract_pruned_graph_facts(
    graph: nx.MultiDiGraph,
    *,
    condition_icds: Optional[List[str]] = None,
    symptoms: Optional[List[str]] = None,
    active_meds: Optional[List[str]] = None,
    proposed_drug: Optional[str] = None,
    allergies: Optional[List[str]] = None,
    nanda_codes: Optional[List[str]] = None,
    max_edges: int = 25,
) -> List[Dict[str, Any]]:
    """
    Anomaly-Pruned Subgraph Traversal cho Patient-Conditioned GraphRAG (Làn 2 & Ngăn Tra cứu).
    Tận dụng `get_patient_clinical_subgraph` và bổ sung quét dị ứng chéo 2 chặng, `ALTERS_LAB`,
    `CONFLICT_RESOLUTION`, `NANDA/NIC/NOC` đang mở; giới hạn cứng tối đa `max_edges` (mặc định 25).
    """
    cap = max(1, min(int(max_edges), 25))
    icds = [str(c).strip().upper() for c in (condition_icds or []) if c]
    meds = [str(m).strip().lower() for m in (active_meds or []) if m]
    if proposed_drug:
        p_clean = str(proposed_drug).strip().lower()
        if p_clean and p_clean not in meds:
            meds.append(p_clean)
    allergy_set = {str(a).strip().lower() for a in (allergies or []) if a}

    # Mở rộng cả mã ICD chi tiết (4 ký tự) VÀ mã nhóm 3 ký tự (để bắt CONTRAINDICATED_IN như I50 -> ibuprofen)
    expanded_icds: List[str] = []
    for icd in icds:
        if graph.has_node(icd) and icd not in expanded_icds:
            expanded_icds.append(icd)
        if "." in icd:
            prefix = icd.split(".")[0]
            if graph.has_node(prefix) and prefix not in expanded_icds:
                expanded_icds.append(prefix)

    drug_nodes: List[str] = []
    for d in meds:
        dn = _normalize_drug_node(graph, d)
        if dn and dn not in drug_nodes:
            drug_nodes.append(dn)
    proposed_norm = _normalize_drug_node(graph, proposed_drug) if proposed_drug else None

    # Tận dụng subgraph đa hạt giống sẵn có
    sub = get_patient_clinical_subgraph(
        graph,
        symptoms=list(symptoms or []),
        condition_icd=expanded_icds[0] if expanded_icds else None,
        condition_icds=expanded_icds,
        active_meds=drug_nodes,
        proposed_drug=proposed_norm,
        max_nodes=50,
    )

    candidates: Dict[tuple[str, str, str], Dict[str, Any]] = {}

    def _add_edge(u: str, v: str, ed: Dict[str, Any], boost: int = 0) -> None:
        rel = str(ed.get("relation") or "")
        if rel not in _RELATION_PRIORITY:
            return
        key = (str(u), str(v), rel)
        prio = _RELATION_PRIORITY[rel] + boost
        if key in candidates and candidates[key]["priority"] >= prio:
            return
        is_excl = rel in _EXCLUDED_RELATIONS
        candidates[key] = {
            "source": str(u),
            "target": str(v),
            "relation": rel,
            "priority": prio,
            "score": round(min(1.0, prio / 100.0), 3),
            "is_excluded": is_excl,
            "source_id": _resolve_graph_source_id(rel, ed),
            "text": _format_pruned_edge_claim(graph, str(u), str(v), rel, ed),
            "drug": str(u) if graph.nodes.get(u, {}).get("node_type") == "Drug" else "",
        }

    # 1. Nạp các cạnh đã trích từ subgraph
    for e in sub.get("edges", []):
        u, v, rel = e.get("source", ""), e.get("target", ""), e.get("relation", "")
        if graph.has_edge(u, v):
            for _, ed in graph.get_edge_data(u, v).items():
                if ed.get("relation") == rel:
                    _add_edge(u, v, ed)

    # 2. Quét cạnh thuốc <-> thuốc, dị ứng chéo 2 chặng (BELONGS_TO -> CROSS_REACTS_WITH), ALTERS_LAB, DOSE_ADJUSTED_FOR
    drug_set = set(drug_nodes)
    for d_node in drug_nodes:
        for _, tgt, ed in graph.out_edges(d_node, data=True):
            rel = str(ed.get("relation") or "")
            if rel in ("BYT_5948_CONTRAINDICATED", "INTERACTS_WITH", "IV_INCOMPATIBLE_WITH") and str(tgt) not in drug_set:
                continue
            if rel in _RELATION_PRIORITY:
                boost = 5 if (proposed_norm and d_node == proposed_norm) else 0
                _add_edge(d_node, str(tgt), ed, boost=boost)
                if rel == "BELONGS_TO":
                    for _, cross_cls, cr_ed in graph.out_edges(tgt, data=True):
                        if cr_ed.get("relation") == "CROSS_REACTS_WITH":
                            al_hit = any(a in str(cross_cls).lower() or str(cross_cls).lower() in a for a in allergy_set)
                            _add_edge(str(tgt), str(cross_cls), cr_ed, boost=10 if al_hit else 0)

    for i in range(len(drug_nodes)):
        for j in range(i + 1, len(drug_nodes)):
            d1, d2 = drug_nodes[i], drug_nodes[j]
            for a, b in ((d1, d2), (d2, d1)):
                if graph.has_edge(a, b):
                    for _, ed in graph.get_edge_data(a, b).items():
                        _add_edge(a, b, ed, boost=8)

    # 3. Quét CONFLICT_RESOLUTION (2 chặng qua SpecialtyHub), CONTRAINDICATED_IN & lộ trình NANDA từ bệnh nền
    nanda_seeds: Set[str] = {str(nc).strip() for nc in (nanda_codes or []) if nc and graph.has_node(str(nc).strip())}
    for icd in expanded_icds:
        for _, tgt, ed in graph.out_edges(icd, data=True):
            rel = str(ed.get("relation") or "")
            if rel in ("CONTRAINDICATED_IN", "RELATIVE_PRECAUTION"):
                if not drug_set or str(tgt) in drug_set:
                    _add_edge(icd, str(tgt), ed, boost=8 if str(tgt) in drug_set else 0)
            elif rel in (
                "CONFLICT_RESOLUTION",
                "ACUTE_EMERGENCY_PIVOT",
                "GERIATRIC_TRAP",
                "SYNERGISTIC_RISK",
                "CAUSAL_PROGRESSION",
                "HAS_CANDIDATE_DDX",
                "INDICATES_WORKUP",
                "REQUIRES_PREREQUISITE_WORKUP",
                "MONITORED_BY",
            ):
                _add_edge(icd, str(tgt), ed, boost=4)
            elif rel == "MANAGED_BY_HUB":
                for _, cr_tgt, cr_ed in graph.out_edges(tgt, data=True):
                    if cr_ed.get("relation") == "CONFLICT_RESOLUTION":
                        _add_edge(str(tgt), str(cr_tgt), cr_ed, boost=3)
            elif rel in ("TRIGGERS", "MAPS_TO_NURSING"):
                _add_edge(icd, str(tgt), ed, boost=2)
                if graph.nodes.get(tgt, {}).get("node_type") in ("NANDADiagnosis", "NursingProtocol"):
                    nanda_seeds.add(str(tgt))

    for nid in nanda_seeds:
        for _, tgt, ed in graph.out_edges(nid, data=True):
            if ed.get("relation") in ("NANDA_INTERVENTION", "NOC_OUTCOME", "EXECUTES_SOP", "SCHEDULES"):
                _add_edge(nid, str(tgt), ed, boost=3)

    ranked = sorted(
        candidates.values(),
        key=lambda item: (-int(item["priority"]), item["relation"], item["source"], item["target"]),
    )
    return ranked[:cap]

