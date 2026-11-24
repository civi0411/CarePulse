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


def get_patient_clinical_subgraph(
    graph: nx.MultiDiGraph,
    symptoms: List[str],
    condition_icd: Optional[str] = "J18.9",
    active_meds: Optional[List[str]] = None,
    proposed_drug: Optional[str] = None,
) -> Dict[str, Any]:
    """Trích xuất đồ thị cá thể hóa cho một ca bệnh cụ thể."""
    active_meds = active_meds or []
    patient_nodes: Set[str] = set()

    if condition_icd and graph.has_node(condition_icd):
        patient_nodes.add(condition_icd)
        for _, target, d in graph.out_edges(condition_icd, data=True):
            rel = d.get("relation")
            if rel == "HAS_CANDIDATE_DDX":
                patient_nodes.add(target)
            elif rel == "TRIGGERS":
                patient_nodes.add(target)
                for _, task, _ in graph.out_edges(target, data=True):
                    patient_nodes.add(task)

    for s in symptoms:
        s_clean = s.lower()
        for n, d in graph.nodes(data=True):
            if d.get("node_type") in ("Symptom", "Evidence"):
                if s_clean in str(d.get("name_vi", "")).lower() or s_clean in str(n).lower():
                    patient_nodes.add(n)
                    for _, lab, _ in graph.out_edges(n, data=True):
                        patient_nodes.add(lab)
                    break

    all_drugs = list(active_meds) + ([proposed_drug] if proposed_drug else [])
    for drug in all_drugs:
        d_clean = drug.lower()
        for n, d in graph.nodes(data=True):
            if d.get("node_type") == "Drug" and d_clean in str(n).lower():
                patient_nodes.add(n)
                for _, target, _ in graph.out_edges(n, data=True):
                    patient_nodes.add(target)

    viz_nodes = []
    for n in patient_nodes:
        if not graph.has_node(n):
            continue
        data = graph.nodes[n]
        n_type = data.get("node_type", "Unknown")
        cfg = NODE_TYPE_CONFIG.get(n_type, {"color": "#64748b", "size": 16, "label_vi": n_type})
        label = data.get("name_vi") or data.get("label") or str(n)
        is_warning = bool(proposed_drug and str(n).lower() == proposed_drug.lower())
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

