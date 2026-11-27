"""Kiểm thử UnifiedQdrantStore + HybridRRFStrategy không phụ thuộc FAISS."""
from core.clinical_domains.nursing.rag.hybrid_retriever import HybridRRFStrategy, RetrievalConfig
from core.clinical_domains.nursing.rag.repository import CP03KnowledgeRepository
from core.infrastructure.vector.qdrant_store import get_unified_vector_store


def test_cp03_inmemory_bm25_dense_rrf_no_faiss() -> None:
    repo = CP03KnowledgeRepository()
    strategy = HybridRRFStrategy(repo, config=RetrievalConfig(rrf_top_k=5))
    res = strategy.retrieve("khó thở, ho khạc đờm, SpO2 89", top_k=5)
    assert res["mode"] == "hybrid_bm25_dense_rrf"
    assert len(res["ranked"]) == 5
    assert res["order_pattern"] == [1, 3, 5, 4, 2]
    assert all(r["semantic_rank"] is not None for r in res["ranked"])


def test_unified_qdrant_store_nursing_domain_search() -> None:
    store = get_unified_vector_store()
    hits = store.search_chunks(query="chăm sóc khó thở đặt ống nội khí quản", domain="nursing", limit=3)
    assert isinstance(hits, list)
