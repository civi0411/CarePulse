"""Hybrid RAG CP03 (xem hybrid_retriever) va soan Phieu cham soc MS: 09/BV-01 cho module Dieu duong."""
from __future__ import annotations

from core.clinical_domains.nursing.rag.bm25_index import BM25Index
from core.clinical_domains.nursing.rag.care_note_service import (
    NursingCareService,
    classify_intervention_authority,
)
from core.clinical_domains.nursing.rag.context_order import (
    TOP5_PERMUTATION,
    reorder_lost_in_middle,
)
from core.clinical_domains.nursing.rag.embedder import BgeM3Embedder, NurseEmbedder
from core.clinical_domains.nursing.rag.faiss_store import FaissVectorStore
from core.clinical_domains.nursing.rag.hybrid_retriever import (
    BaseNursingRetriever,
    HybridRRFStrategy,
    NursingCarePlanRetriever,
    RetrievalConfig,
    RetrievedChunk,
)
from core.clinical_domains.nursing.rag.llm_adapter import (
    NursingLLMConfig,
    NursingLLMGateway,
    NursingLLMResponse,
)
from core.clinical_domains.nursing.rag.prompt_builder import NursingPromptBuilder
from core.clinical_domains.nursing.rag.repository import (
    CP03KnowledgeRepository,
    validate_json_schema,
)

_default_service: NursingCareService | None = None


def get_nursing_care_service() -> NursingCareService:
    """Singleton nap luoi: chi muc nap o lan goi dau (thieu -> RuntimeError), model embedding o truy van dau."""
    global _default_service
    if _default_service is None:
        _default_service = NursingCareService()
    return _default_service


__all__ = [
    "BM25Index",
    "BaseNursingRetriever",
    "BgeM3Embedder",
    "NurseEmbedder",
    "CP03KnowledgeRepository",
    "FaissVectorStore",
    "HybridRRFStrategy",
    "NursingCarePlanRetriever",
    "NursingCareService",
    "NursingLLMConfig",
    "NursingLLMGateway",
    "NursingLLMResponse",
    "NursingPromptBuilder",
    "RetrievalConfig",
    "RetrievedChunk",
    "TOP5_PERMUTATION",
    "classify_intervention_authority",
    "get_nursing_care_service",
    "reorder_lost_in_middle",
    "validate_json_schema",
]
