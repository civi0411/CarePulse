"""CP03 Nursing Hybrid RAG & Care Note Drafting Subpackage.

Toan bo ma nguon truy xuat 3 tang (RapidFuzz50 -> BM25 + FAISS bge-m3 -> RRF40 -> 1->3->5->4->2)
va soan Phieu cham soc MS: 09/BV-01 duoc co lap trong namespace rieng cua Dieu duong
de tranh xung dot Git voi cac module Bac si, Duoc si va Ha tang dung chung.
"""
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
    """Lazy Singleton giup khoi dong FastAPI nhanh va chi nap chi muc khi duoc goi."""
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
