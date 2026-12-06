"""
Clinical Knowledge Graph Service & Query Engine.
Facade điều phối các truy vấn cấu trúc đồ thị tri thức lâm sàng CarePulse.
"""
from collections import Counter
import logging
from typing import Any, Dict, List, Optional
import networkx as nx

from core.domain.ports import BaseKnowledgeRetriever, RetrievedChunk
from core.infrastructure.kg.queries import (
    EDGE_RELATION_CONFIG,
    NODE_TYPE_CONFIG,
    clinical_queries,
    pharmacy_queries,
    subgraph_queries,
)

logger = logging.getLogger("ClinicalKnowledgeGraphService")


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
        """Hiện thực hợp đồng `BaseKnowledgeRetriever`: Trích xuất Anomaly-Pruned Subgraph (tối đa 25 cạnh) hoặc drug/node facts."""
        chunks: List[RetrievedChunk] = []
        drugs = list(filters.get("drugs") or [])
        active_meds = list(filters.get("active_meds") or drugs)
        proposed_drug = filters.get("proposed_drug")
        condition_icds = list(filters.get("condition_icds") or [])
        if filters.get("condition_icd"):
            condition_icds.append(str(filters["condition_icd"]))
        symptoms = list(filters.get("symptoms") or [])
        allergies = list(filters.get("allergies") or [])
        nanda_codes = list(filters.get("nanda_codes") or [])
        max_edges = min(int(filters.get("kg_max_edges", 25)), 25)

        has_patient_ctx = bool(condition_icds or active_meds or proposed_drug or symptoms or nanda_codes)
        if has_patient_ctx:
            pruned_facts = self.get_anomaly_pruned_facts(
                condition_icds=condition_icds,
                symptoms=symptoms,
                active_meds=active_meds,
                proposed_drug=proposed_drug,
                allergies=allergies,
                nanda_codes=nanda_codes,
                max_edges=max_edges,
            )
            for idx, fact in enumerate(pruned_facts, 1):
                chunks.append(
                    RetrievedChunk(
                        chunk_id=f"kg-pruned-{idx}-{fact['relation']}-{fact['source']}",
                        source_id=fact["source_id"],
                        title="Đồ thị Tri thức Lâm sàng (Anomaly-Pruned KG)",
                        section=f"{fact['relation']}: {fact['source']} -> {fact['target']}",
                        text=fact["text"],
                        score=float(fact.get("score", 0.9)),
                        strategy="graph",
                        channel="KG",
                        is_excluded=bool(fact.get("is_excluded", False)),
                        metadata=fact,
                    )
                )
            return chunks[: max(top_k, max_edges)]

        drug_query = drugs or ([clean_query] if clean_query else [])
        for idx, fact in enumerate(self.retrieve_drug_graph_facts(drug_query, allergies=allergies), 1):
            rel = str(fact.get("relation", "EDGE"))
            chunks.append(
                RetrievedChunk(
                    chunk_id=f"kg-fact-{idx}-{fact.get('drug', 'node')}",
                    source_id=fact.get("source_id", "src-pharmacist-safety-grid"),
                    title="Đồ thị Tri thức Lâm sàng (Clinical Knowledge Graph)",
                    section=f"{rel}: {fact.get('drug', '')}",
                    text=fact.get("text", ""),
                    score=1.0,
                    strategy="graph",
                    channel="KG",
                    is_excluded=rel in ("BYT_5948_CONTRAINDICATED", "CROSS_REACTS_WITH", "IV_INCOMPATIBLE_WITH"),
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
                        channel="KG",
                        metadata=node.get("attributes", {}),
                    )
                )
        return chunks[:top_k]

    def _ensure_loaded(self) -> None:
        if self._kg is None:
            try:
                from core.infrastructure.kg.builder import build_knowledge_graph
                self._kg = build_knowledge_graph()
                logger.info("Loaded Knowledge Graph: %s nodes, %s edges.", self._kg.number_of_nodes(), self._kg.number_of_edges())
            except Exception as e:
                logger.error("Lỗi khi nạp Knowledge Graph: %s", e)
                self._kg = nx.MultiDiGraph()

    @property
    def graph(self) -> nx.MultiDiGraph:
        self._ensure_loaded()
        return self._kg

    def get_stats(self) -> Dict[str, Any]:
        G = self.graph
        return {
            "total_nodes": G.number_of_nodes(),
            "total_edges": G.number_of_edges(),
            "node_types": dict(Counter(d.get("node_type", "Unknown") for _, d in G.nodes(data=True))),
            "edge_relations": dict(Counter(d.get("relation", "Unknown") for _, _, d in G.edges(data=True))),
            "node_type_config": NODE_TYPE_CONFIG,
            "edge_relation_config": EDGE_RELATION_CONFIG,
        }

    def get_view(self, specialty_id: str = "internal_medicine", tenant_id: str = "default_demo_hospital") -> Dict[str, Any]:
        return subgraph_queries.get_view(self.graph, specialty_id=specialty_id, tenant_id=tenant_id)

    def search_nodes(self, query: str = "", node_type: Optional[str] = None, limit: int = 20) -> List[Dict[str, Any]]:
        return subgraph_queries.search_nodes(self.graph, query=query, node_type=node_type, limit=limit)

    def get_node_details(self, node_id: str) -> Optional[Dict[str, Any]]:
        return subgraph_queries.get_node_details(self.graph, node_id=node_id)

    def get_subgraph(self, focus_node: Optional[str] = None, depth: int = 1, max_nodes: int = 40, node_types: Optional[List[str]] = None) -> Dict[str, Any]:
        return subgraph_queries.get_subgraph(self.graph, focus_node=focus_node, depth=depth, max_nodes=max_nodes, node_types=node_types)

    def get_patient_clinical_subgraph(
        self,
        symptoms: List[str],
        condition_icd: Optional[str] = "J18.9",
        active_meds: Optional[List[str]] = None,
        proposed_drug: Optional[str] = None,
        condition_icds: Optional[List[str]] = None,
        max_nodes: int = 50,
    ) -> Dict[str, Any]:
        return subgraph_queries.get_patient_clinical_subgraph(
            self.graph,
            symptoms=symptoms,
            condition_icd=condition_icd,
            active_meds=active_meds,
            proposed_drug=proposed_drug,
            condition_icds=condition_icds,
            max_nodes=max_nodes,
        )

    def get_anomaly_pruned_facts(
        self,
        *,
        condition_icds: Optional[List[str]] = None,
        symptoms: Optional[List[str]] = None,
        active_meds: Optional[List[str]] = None,
        proposed_drug: Optional[str] = None,
        allergies: Optional[List[str]] = None,
        nanda_codes: Optional[List[str]] = None,
        max_edges: int = 25,
    ) -> List[Dict[str, Any]]:
        return subgraph_queries.extract_pruned_graph_facts(
            self.graph,
            condition_icds=condition_icds,
            symptoms=symptoms,
            active_meds=active_meds,
            proposed_drug=proposed_drug,
            allergies=allergies,
            nanda_codes=nanda_codes,
            max_edges=max_edges,
        )

    def retrieve_drug_graph_facts(self, drug_keys: List[str], allergies: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        return pharmacy_queries.retrieve_drug_graph_facts(self.graph, drug_keys=drug_keys, allergies=allergies)

    def check_iv_incompatibility(self, drug_a: str, drug_b: str, age_days: Optional[int] = None) -> List[Dict[str, Any]]:
        return pharmacy_queries.check_iv_incompatibility(self.graph, drug_a=drug_a, drug_b=drug_b, age_days=age_days)

    def get_lactation_safety(self, drug: str) -> Optional[Dict[str, Any]]:
        return pharmacy_queries.get_lactation_safety(self.graph, drug=drug)

    def check_byt_5948_contraindication(self, drug_a: str, drug_b: str) -> Optional[Dict[str, Any]]:
        return pharmacy_queries.check_byt_5948_contraindication(self.graph, drug_a=drug_a, drug_b=drug_b)

    def get_byt_5948_contraindications(self, drug: str) -> List[Dict[str, Any]]:
        return pharmacy_queries.get_byt_5948_contraindications(self.graph, drug=drug)

    def get_hub_and_cluster_for_condition(self, icd_code: str) -> Dict[str, Any]:
        return clinical_queries.get_hub_and_cluster_for_condition(self.graph, icd_code=icd_code)

    def get_nanda_care_plan(self, nanda_id_or_code: str) -> Optional[Dict[str, Any]]:
        return clinical_queries.get_nanda_care_plan(self.graph, nanda_id_or_code=nanda_id_or_code)

    def get_cls_triggers(self, finding_code: str = "") -> List[Dict[str, Any]]:
        return clinical_queries.get_cls_triggers(self.graph, finding_code=finding_code)

    def get_conflict_resolutions(self, specialty_id: str = "") -> List[Dict[str, Any]]:
        return clinical_queries.get_conflict_resolutions(self.graph, specialty_id=specialty_id)

    def get_imaging_finding(self, code: str) -> Optional[Dict[str, Any]]:
        return clinical_queries.get_imaging_finding(self.graph, code=code)

    def resolve_syndrome_clusters(self, symptoms: List[str], icd10_hint: Optional[str] = None) -> List[Dict[str, Any]]:
        return clinical_queries.resolve_syndrome_clusters(self.graph, symptoms=symptoms, icd10_hint=icd10_hint)

    def get_guideline_source_for_icd(self, icd10: str) -> str:
        return clinical_queries.get_guideline_source_for_icd(self.graph, icd10=icd10)

    def get_tier_c_chapter_fallback(self, icd10: str) -> Dict[str, Any]:
        return clinical_queries.get_tier_c_chapter_fallback(self.graph, icd10=icd10)

    def get_nursing_pathway(self, icd10: str) -> Dict[str, Any]:
        return clinical_queries.get_nursing_pathway(self.graph, icd10=icd10)


# Singleton instance
kg_service = ClinicalKnowledgeGraphService()
