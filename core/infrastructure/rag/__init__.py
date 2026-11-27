"""
Unified RAG Infrastructure Package.
"""
from core.infrastructure.rag.retrieval_fabric import (
    CanonicalRetrievedChunk,
    UnifiedRetrievalFabric,
    unified_retrieval_fabric,
)
from core.infrastructure.rag.filter_engine import (
    ClinicalFilterSpec,
    FilterRelaxationLevel,
    FilterExecutionTrace,
    ClinicalRetrievalFilterEngine,
    clinical_filter_engine,
)
from core.infrastructure.rag.sanitizer import PreEmbeddingSanitizer

_COMPOSITE_RETRIEVER = None


def get_composite_hybrid_retriever():
    """Khởi tạo singleton `CompositeHybridRetriever` hợp nhất `kg_service` (KG) + `UnifiedQdrantStore` (TEXT)."""
    global _COMPOSITE_RETRIEVER
    if _COMPOSITE_RETRIEVER is None:
        from core.domain.ports import GraphGuidedHybridRetriever
        from core.infrastructure.kg.service import kg_service
        from core.infrastructure.vector.qdrant_store import get_unified_vector_store

        _COMPOSITE_RETRIEVER = GraphGuidedHybridRetriever(
            retrievers=[kg_service, get_unified_vector_store()]
        )
    return _COMPOSITE_RETRIEVER


__all__ = [
    "CanonicalRetrievedChunk",
    "UnifiedRetrievalFabric",
    "unified_retrieval_fabric",
    "ClinicalFilterSpec",
    "FilterRelaxationLevel",
    "FilterExecutionTrace",
    "ClinicalRetrievalFilterEngine",
    "clinical_filter_engine",
    "PreEmbeddingSanitizer",
    "get_composite_hybrid_retriever",
]



