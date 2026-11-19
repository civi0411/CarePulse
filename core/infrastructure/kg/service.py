"""
Clinical Knowledge Graph Service & Query Engine.
Cung cấp API và truy vấn cấu trúc đồ thị tri thức lâm sàng CarePulse:
- 479 Nodes: Drug, OrganFunction, DrugClass, Condition, NursingProtocol, HourlyTask, Evidence, Symptom, LabTest.
- 508 Edges: INTERACTS_WITH, DOSE_ADJUSTED_FOR, BELONGS_TO, CROSS_REACTS_WITH, TRIGGERS,
             PRESENTS_SYMPTOM, HAS_CANDIDATE_DDX, MONITORED_BY, SCHEDULES, INDICATES_WORKUP.
"""
from collections import Counter
import logging
from typing import Any, Dict, List, Optional, Set
import networkx as nx

from core.domain.ports import BaseKnowledgeRetriever, RetrievedChunk

logger = logging.getLogger("ClinicalKnowledgeGraphService")

# Bảng màu hiển thị trực quan đồ thị tri thức
NODE_TYPE_CONFIG = {
    "Condition": {"color": "#ef4444", "size": 24, "icon": "activity", "label_vi": "Bệnh lý / ICD-10"},
    "Drug": {"color": "#3b82f6", "size": 20, "icon": "pill", "label_vi": "Dược chất"},
    "DrugClass": {"color": "#60a5fa", "size": 18, "icon": "layers", "label_vi": "Nhóm thuốc"},
    "Symptom": {"color": "#f59e0b", "size": 18, "icon": "alert-circle", "label_vi": "Triệu chứng lâm sàng"},
    "Evidence": {"color": "#fbbf24", "size": 16, "icon": "help-circle", "label_vi": "Bằng chứng hỏi bệnh"},
    "LabTest": {"color": "#10b981", "size": 18, "icon": "flask-conical", "label_vi": "Xét nghiệm LOINC"},
    "NursingProtocol": {"color": "#8b5cf6", "size": 20, "icon": "clipboard-list", "label_vi": "Quy trình điều dưỡng"},
    "HourlyTask": {"color": "#a78bfa", "size": 16, "icon": "clock", "label_vi": "Y lệnh theo giờ"},
    "OrganFunction": {"color": "#ec4899", "size": 18, "icon": "heart-pulse", "label_vi": "Chức năng cơ quan"}
}

EDGE_RELATION_CONFIG = {
    "INTERACTS_WITH": {"color": "#ef4444", "width": 2.5, "dashed": False, "label_vi": "Tương tác thuốc (DDI)"},
    "DOSE_ADJUSTED_FOR": {"color": "#f97316", "width": 2.0, "dashed": True, "label_vi": "Chỉnh liều theo thận"},
    "CROSS_REACTS_WITH": {"color": "#dc2626", "width": 2.0, "dashed": True, "label_vi": "Dị ứng chéo"},
    "BELONGS_TO": {"color": "#93c5fd", "width": 1.5, "dashed": False, "label_vi": "Thuộc nhóm dược lý"},
    "PRESENTS_SYMPTOM": {"color": "#f59e0b", "width": 1.5, "dashed": False, "label_vi": "Biểu hiện triệu chứng"},
    "HAS_CANDIDATE_DDX": {"color": "#6366f1", "width": 1.5, "dashed": True, "label_vi": "Chẩn đoán phân biệt"},
    "INDICATES_WORKUP": {"color": "#10b981", "width": 2.0, "dashed": False, "label_vi": "Chỉ định cận lâm sàng"},
    "MONITORED_BY": {"color": "#34d399", "width": 1.5, "dashed": True, "label_vi": "Theo dõi xét nghiệm"},
    "TRIGGERS": {"color": "#8b5cf6", "width": 2.0, "dashed": False, "label_vi": "Kích hoạt phác đồ điều dưỡng"},
    "SCHEDULES": {"color": "#a78bfa", "width": 1.5, "dashed": False, "label_vi": "Lên lịch can thiệp theo giờ"}
}

class ClinicalKnowledgeGraphService(BaseKnowledgeRetriever):
    """
    Service singleton quản lý truy vấn và trích xuất đồ thị tri thức (GraphRAG).
    Kế thừa chuẩn OOP từ `BaseKnowledgeRetriever` (Hexagonal Port/Adapter & Strategy Pattern).
    """

    retriever_id = "kg.clinical_graph"
    domain_scope = "all"

    def __init__(self, kg: Optional[nx.MultiDiGraph] = None):
        self._kg = kg
        self._ensure_loaded()

    def _do_retrieve(self, clean_query: str, top_k: int = 5, **filters: Any) -> List[RetrievedChunk]:
        """Hiện thực hợp đồng `BaseKnowledgeRetriever`: Truy xuất đỉnh và dữ kiện đa chặng từ Knowledge Graph."""
        chunks: List[RetrievedChunk] = []
        drugs = filters.get("drugs") or ([clean_query] if clean_query else [])
        allergies = filters.get("allergies")
        for idx, fact in enumerate(self.retrieve_drug_graph_facts(drugs, allergies=allergies), 1):
            chunks.append(
                RetrievedChunk(
                    chunk_id=f"kg-fact-{idx}-{fact.get('drug', 'node')}",
                    source_id=fact.get("source_id", "src-pharmacist-safety-grid"),
                    title="Đồ thị Tri thức Lâm sàng (Clinical Knowledge Graph)",
                    section=f"{fact.get('relation', 'EDGE')}: {fact.get('drug', '')}",
                    text=fact.get("text", ""),
                    score=1.0,
                    strategy="graph",
                    metadata=fact,
                )
            )
        if clean_query and len(chunks) < top_k:
            for node in self.search_nodes(query=clean_query, node_type=filters.get("node_type"), limit=top_k):
                chunks.append(
                    RetrievedChunk(
                        chunk_id=f"kg-node-{node['id']}",
                        source_id="src-clinical-kg",
                        title=f"KG Node · {node['type_label_vi']}",
                        section=node["id"],
                        text=f"{node['label']} ({node['node_type']})",
                        score=0.85,
                        strategy="graph",
                        metadata=node.get("attributes", {}),
                    )
                )
        return chunks[:top_k]

    def _ensure_loaded(self) -> None:
        if self._kg is None:
            try:
                from core.infrastructure.kg.builder import build_knowledge_graph
                self._kg = build_knowledge_graph()
                logger.info(f"Loaded Knowledge Graph: {self._kg.number_of_nodes()} nodes, {self._kg.number_of_edges()} edges.")
            except Exception as e:
                logger.error(f"Lỗi khi nạp Knowledge Graph: {e}")
                self._kg = nx.MultiDiGraph()

    @property
    def graph(self) -> nx.MultiDiGraph:
        self._ensure_loaded()
        return self._kg

    def get_stats(self) -> Dict[str, Any]:
        """Thống kê tổng quan toàn bộ Knowledge Graph."""
        G = self.graph
        node_types = Counter(d.get("node_type", "Unknown") for _, d in G.nodes(data=True))
        edge_relations = Counter(d.get("relation", "Unknown") for _, _, d in G.edges(data=True))
        return {
            "total_nodes": G.number_of_nodes(),
            "total_edges": G.number_of_edges(),
            "node_types": dict(node_types),
            "edge_relations": dict(edge_relations),
            "node_type_config": NODE_TYPE_CONFIG,
            "edge_relation_config": EDGE_RELATION_CONFIG
        }

    def search_nodes(self, query: str = "", node_type: Optional[str] = None, limit: int = 20) -> List[Dict[str, Any]]:
        """Tìm kiếm node theo từ khóa và phân loại."""
        G = self.graph
        q = query.lower().strip()
        results = []

        for node_id, data in G.nodes(data=True):
            n_type = data.get("node_type", "")
            if node_type and n_type.lower() != node_type.lower():
                continue

            # Kiểm tra khớp từ khóa
            match = False
            if not q:
                match = True
            else:
                search_fields = [
                    str(node_id).lower(),
                    str(data.get("name_vi", "")).lower(),
                    str(data.get("name_en", "")).lower(),
                    str(data.get("title_vi", "")).lower(),
                    str(data.get("label", "")).lower(),
                    str(data.get("category", "")).lower(),
                    str(data.get("clinical_rationale", "")).lower()
                ]
                if any(q in f for f in search_fields):
                    match = True

            if match:
                cfg = NODE_TYPE_CONFIG.get(n_type, {"color": "#64748b", "size": 16, "label_vi": n_type})
                display_label = data.get("name_vi") or data.get("title_vi") or data.get("label") or str(node_id)
                results.append({
                    "id": str(node_id),
                    "label": display_label,
                    "node_type": n_type,
                    "type_label_vi": cfg.get("label_vi", n_type),
                    "color": cfg.get("color", "#64748b"),
                    "attributes": data,
                    "degree": G.degree(node_id)
                })

            if len(results) >= limit:
                break

        return results

    def get_node_details(self, node_id: str) -> Optional[Dict[str, Any]]:
        """Truy xuất chi tiết một node và các kết nối lân cận (neighbors)."""
        G = self.graph
        if not G.has_node(node_id):
            # Thử tìm dạng chữ hoa / chữ thường
            candidates = [n for n in G.nodes if str(n).lower() == node_id.lower()]
            if candidates:
                node_id = candidates[0]
            else:
                return None

        data = G.nodes[node_id]
        n_type = data.get("node_type", "Unknown")
        cfg = NODE_TYPE_CONFIG.get(n_type, {"color": "#64748b", "label_vi": n_type})

        # Cạnh đi ra (Outgoing edges)
        out_edges = []
        for _, target, edge_data in G.out_edges(node_id, data=True):
            t_data = G.nodes.get(target, {})
            rel = edge_data.get("relation", "CONNECTED_TO")
            rel_cfg = EDGE_RELATION_CONFIG.get(rel, {"color": "#94a3b8", "label_vi": rel})
            out_edges.append({
                "target": str(target),
                "target_type": t_data.get("node_type", "Unknown"),
                "target_label": t_data.get("name_vi") or t_data.get("label") or str(target),
                "relation": rel,
                "relation_vi": rel_cfg.get("label_vi", rel),
                "attributes": edge_data
            })

        # Cạnh đi vào (Incoming edges)
        in_edges = []
        for source, _, edge_data in G.in_edges(node_id, data=True):
            s_data = G.nodes.get(source, {})
            rel = edge_data.get("relation", "CONNECTED_TO")
            rel_cfg = EDGE_RELATION_CONFIG.get(rel, {"color": "#94a3b8", "label_vi": rel})
            in_edges.append({
                "source": str(source),
                "source_type": s_data.get("node_type", "Unknown"),
                "source_label": s_data.get("name_vi") or s_data.get("label") or str(source),
                "relation": rel,
                "relation_vi": rel_cfg.get("label_vi", rel),
                "attributes": edge_data
            })

        return {
            "id": str(node_id),
            "label": data.get("name_vi") or data.get("title_vi") or data.get("label") or str(node_id),
            "node_type": n_type,
            "type_label_vi": cfg.get("label_vi", n_type),
            "color": cfg.get("color", "#64748b"),
            "attributes": data,
            "outgoing_edges": out_edges,
            "incoming_edges": in_edges
        }

    def get_subgraph(
        self,
        focus_node: Optional[str] = None,
        depth: int = 1,
        max_nodes: int = 40,
        node_types: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Trích xuất đồ thị con (subgraph) phục vụ visualization.
        Nếu không có focus_node: Trích xuất cụm lâm sàng trung tâm (Pneumonia J18.9 + DDI + LOINC).
        """
        G = self.graph
        if not focus_node or not G.has_node(focus_node):
            # Mặc định lấy trọng tâm Viêm phổi J18.9
            focus_node = "J18.9" if G.has_node("J18.9") else list(G.nodes)[0]

        visited_nodes: Set[str] = {focus_node}
        current_layer: Set[str] = {focus_node}

        for _ in range(depth):
            next_layer: Set[str] = set()
            for n in current_layer:
                # Lấy cả hàng xóm đi ra và đi vào
                neighbors = set(G.successors(n)).union(set(G.predecessors(n)))
                for nbr in neighbors:
                    if node_types:
                        nbr_type = G.nodes[nbr].get("node_type", "")
                        if nbr_type not in node_types:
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

        # Nếu còn chỗ, bổ sung thêm cụm DDI tương tác thuốc cốt lõi
        if len(visited_nodes) < max_nodes:
            core_drugs = ["warfarin", "levofloxacin", "ceftriaxone", "azithromycin"]
            for d in core_drugs:
                if G.has_node(d):
                    visited_nodes.add(d)

        # Xây dựng danh sách node & edge cho đồ thị trực quan
        viz_nodes = []
        for n in visited_nodes:
            data = G.nodes[n]
            n_type = data.get("node_type", "Unknown")
            cfg = NODE_TYPE_CONFIG.get(n_type, {"color": "#64748b", "size": 16, "label_vi": n_type})
            label = data.get("name_vi") or data.get("label") or str(n)
            # Rút gọn label nếu quá dài
            short_label = label[:32] + "..." if len(label) > 35 else label
            viz_nodes.append({
                "id": str(n),
                "label": short_label,
                "full_label": label,
                "node_type": n_type,
                "type_label_vi": cfg.get("label_vi", n_type),
                "color": cfg.get("color", "#64748b"),
                "size": cfg.get("size", 16) * (1.3 if n == focus_node else 1.0),
                "is_focus": (n == focus_node),
                "attributes": data
            })

        viz_edges = []
        edge_counter = 0
        for u, v, edge_data in G.edges(data=True):
            if u in visited_nodes and v in visited_nodes:
                rel = edge_data.get("relation", "CONNECTED_TO")
                rel_cfg = EDGE_RELATION_CONFIG.get(rel, {"color": "#94a3b8", "width": 1.5, "label_vi": rel})
                edge_counter += 1
                viz_edges.append({
                    "id": f"edge_{edge_counter}_{u}_{v}",
                    "source": str(u),
                    "target": str(v),
                    "relation": rel,
                    "relation_vi": rel_cfg.get("label_vi", rel),
                    "color": rel_cfg.get("color", "#94a3b8"),
                    "width": rel_cfg.get("width", 1.5),
                    "dashed": rel_cfg.get("dashed", False),
                    "attributes": edge_data
                })

        return {
            "focus_node": focus_node,
            "total_nodes": len(viz_nodes),
            "total_edges": len(viz_edges),
            "nodes": viz_nodes,
            "edges": viz_edges
        }

    def get_patient_clinical_subgraph(
        self,
        symptoms: List[str],
        condition_icd: Optional[str] = "J18.9",
        active_meds: Optional[List[str]] = None,
        proposed_drug: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Trích xuất đồ thị cá thể hóa cho một ca bệnh cụ thể:
        Triệu chứng -> Bệnh lý -> DDx -> Chỉ định LOINC -> Phác đồ điều dưỡng & Tương tác thuốc (DDI).
        """
        active_meds = active_meds or []
        G = self.graph
        patient_nodes: Set[str] = set()

        # 1. Bệnh lý trọng tâm
        if condition_icd and G.has_node(condition_icd):
            patient_nodes.add(condition_icd)
            # Thêm các DDx liên quan trực tiếp
            for _, ddx_target, d in G.out_edges(condition_icd, data=True):
                if d.get("relation") == "HAS_CANDIDATE_DDX":
                    patient_nodes.add(ddx_target)
            # Thêm các quy trình điều dưỡng kích hoạt
            for _, protocol, d in G.out_edges(condition_icd, data=True):
                if d.get("relation") == "TRIGGERS":
                    patient_nodes.add(protocol)
                    for _, task, _ in G.out_edges(protocol, data=True):
                        patient_nodes.add(task)

        # 2. Triệu chứng lâm sàng
        for s in symptoms:
            s_clean = s.lower()
            for n, d in G.nodes(data=True):
                if d.get("node_type") in ["Symptom", "Evidence"]:
                    name_vi = str(d.get("name_vi", "")).lower()
                    if s_clean in name_vi or s_clean in str(n).lower():
                        patient_nodes.add(n)
                        # Kéo theo xét nghiệm cận lâm sàng được chỉ định
                        for _, lab, _ in G.out_edges(n, data=True):
                            patient_nodes.add(lab)
                        break

        # 3. Thuốc đang dùng & Thuốc đề xuất
        all_drugs = list(active_meds)
        if proposed_drug:
            all_drugs.append(proposed_drug)

        for drug in all_drugs:
            d_clean = drug.lower()
            for n, d in G.nodes(data=True):
                if d.get("node_type") == "Drug" and d_clean in str(n).lower():
                    patient_nodes.add(n)
                    # Kéo theo các tương tác thuốc DDI
                    for _, target_d, _ in G.out_edges(n, data=True):
                        if G.nodes[target_d].get("node_type") == "Drug":
                            patient_nodes.add(target_d)
                    # Kéo theo chỉnh liều thận
                    for _, organ, _ in G.out_edges(n, data=True):
                        patient_nodes.add(organ)

        # Lắp ráp danh sách node & edge
        viz_nodes = []
        for n in patient_nodes:
            if not G.has_node(n):
                continue
            data = G.nodes[n]
            n_type = data.get("node_type", "Unknown")
            cfg = NODE_TYPE_CONFIG.get(n_type, {"color": "#64748b", "size": 16, "label_vi": n_type})
            label = data.get("name_vi") or data.get("label") or str(n)
            short_label = label[:32] + "..." if len(label) > 35 else label

            is_warning = False
            if proposed_drug and str(n).lower() == proposed_drug.lower():
                is_warning = True

            viz_nodes.append({
                "id": str(n),
                "label": short_label,
                "full_label": label,
                "node_type": n_type,
                "type_label_vi": cfg.get("label_vi", n_type),
                "color": "#ef4444" if is_warning else cfg.get("color", "#64748b"),
                "size": cfg.get("size", 16) * 1.2,
                "attributes": data
            })

        viz_edges = []
        edge_counter = 0
        for u, v, edge_data in G.edges(data=True):
            if u in patient_nodes and v in patient_nodes:
                rel = edge_data.get("relation", "CONNECTED_TO")
                rel_cfg = EDGE_RELATION_CONFIG.get(rel, {"color": "#94a3b8", "width": 1.5, "label_vi": rel})
                edge_counter += 1
                viz_edges.append({
                    "id": f"p_edge_{edge_counter}_{u}_{v}",
                    "source": str(u),
                    "target": str(v),
                    "relation": rel,
                    "relation_vi": rel_cfg.get("label_vi", rel),
                    "color": rel_cfg.get("color", "#94a3b8"),
                    "width": rel_cfg.get("width", 1.5),
                    "dashed": rel_cfg.get("dashed", False),
                    "attributes": edge_data
                })

        return {
            "condition": condition_icd,
            "total_nodes": len(viz_nodes),
            "total_edges": len(viz_edges),
            "nodes": viz_nodes,
            "edges": viz_edges
        }

    def retrieve_drug_graph_facts(
        self,
        drug_keys: List[str],
        allergies: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        GraphRAG Retrieval cho Phân hệ Dược:
        Truy xuất đa chặng từ Knowledge Graph (Drug -> DrugClass -> Cross-Allergy / DDI / OrganFunction).
        """
        G = self.graph
        facts: List[Dict[str, Any]] = []
        clean_keys = [k.lower().strip() for k in drug_keys if k]
        allergy_set = {a.lower().strip() for a in (allergies or []) if a}

        for k in clean_keys:
            if not G.has_node(k):
                continue
            node_data = G.nodes[k]
            # 1. Duyệt nhóm dược lý (BELONGS_TO -> DrugClass) & Dị ứng chéo (CROSS_REACTS_WITH)
            for _, target_cls, edge_data in G.out_edges(k, data=True):
                if edge_data.get("relation") == "BELONGS_TO":
                    facts.append({
                        "source_id": "src-pharmacist-safety-grid",
                        "relation": "BELONGS_TO",
                        "drug": k,
                        "drug_class": target_cls,
                        "atc_code": node_data.get("atc_code"),
                        "text": f"Hoạt chất {node_data.get('name_vi', k)} thuộc nhóm dược lý {target_cls}."
                    })
                    for _, cross_cls, cr_data in G.out_edges(target_cls, data=True):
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
                                    "text": f"Dị ứng chéo đồ thị ({target_cls} ↔ {cross_cls}, nguy cơ {int(float(cr_data.get('risk_percentage', 0)) * 100)}%): {cr_data.get('advice', '')}"
                                })
                elif edge_data.get("relation") == "DOSE_ADJUSTED_FOR":
                    facts.append({
                        "source_id": "src-pharmacist-safety-grid",
                        "relation": "DOSE_ADJUSTED_FOR",
                        "drug": k,
                        "organ_metric": target_cls,
                        "threshold": edge_data.get("threshold"),
                        "text": f"Chỉnh liều đồ thị ({k} theo {target_cls} < {edge_data.get('threshold')}): {edge_data.get('action')} -> {edge_data.get('new_dose')}"
                    })
        return facts


# Singleton instance
kg_service = ClinicalKnowledgeGraphService()

