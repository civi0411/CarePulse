"""Các hàm truy vấn chuyên biệt cho ClinicalKnowledgeGraphService."""
from core.infrastructure.kg.queries.config import EDGE_RELATION_CONFIG, NODE_TYPE_CONFIG
from core.infrastructure.kg.queries import clinical_queries, pharmacy_queries, subgraph_queries

__all__ = [
    "EDGE_RELATION_CONFIG",
    "NODE_TYPE_CONFIG",
    "clinical_queries",
    "pharmacy_queries",
    "subgraph_queries",
]

