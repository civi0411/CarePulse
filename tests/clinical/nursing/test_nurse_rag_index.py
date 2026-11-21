"""Chỉ mục RAG điều dưỡng (BM25 + FAISS trong data/nurse/): thiếu, lỗi thời hoặc lệch model → RuntimeError, không chạy dự phòng."""
import json

import numpy as np
import pytest

from core.clinical_domains.nursing.rag.bm25_index import BM25Index
from core.clinical_domains.nursing.rag.faiss_store import FaissVectorStore
from core.clinical_domains.nursing.rag.hybrid_retriever import HybridRRFStrategy, RetrievalConfig
from core.clinical_domains.nursing.rag.repository import CP03KnowledgeRepository


class FakeEmbedder:
    """Vector giả cố định theo nội dung (kiểm thử cơ chế chỉ mục, không đo chất lượng)."""
    model_name = "test/fake-embedder"

    def encode(self, texts, show_progress=False):
        return np.stack([np.random.default_rng(abs(hash(t)) % 2**32).standard_normal(16) for t in texts]).astype(np.float32)

    def encode_query(self, query):
        return self.encode([query])[0]


@pytest.fixture(scope="module")
def repo():
    return CP03KnowledgeRepository()


@pytest.fixture(scope="module")
def indexes(repo, tmp_path_factory):
    root = tmp_path_factory.mktemp("nurse")
    cfg = RetrievalConfig()
    BM25Index.build(repo.chunks, k1=cfg.bm25_k1, b=cfg.bm25_b, qt_titles=repo.qt_titles).save(root / "bm25")
    FaissVectorStore(root / "faiss").build_or_update(repo.chunks, embedder=FakeEmbedder(), model_name=FakeEmbedder.model_name)
    return root


def test_missing_bm25_raises(repo, tmp_path):
    with pytest.raises(RuntimeError, match="Thiếu chỉ mục BM25"):
        HybridRRFStrategy(repo, index_dir=tmp_path / "faiss", bm25_dir=tmp_path / "bm25", embedder=FakeEmbedder())


def test_missing_faiss_raises(repo, indexes, tmp_path):
    with pytest.raises(RuntimeError, match="Thiếu chỉ mục embedding FAISS"):
        HybridRRFStrategy(repo, index_dir=tmp_path / "none", bm25_dir=indexes / "bm25", embedder=FakeEmbedder())


def test_stale_bm25_raises(repo, indexes, tmp_path):
    data = json.loads((indexes / "bm25" / "bm25.json").read_text(encoding="utf-8"))
    data["text_hashes"][0] = "doi-noi-dung"
    (tmp_path / "bm25.json").write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(RuntimeError, match="lỗi thời"):
        HybridRRFStrategy(repo, index_dir=indexes / "faiss", bm25_dir=tmp_path, embedder=FakeEmbedder())


def test_embedding_model_mismatch_raises(repo, indexes):
    class Other(FakeEmbedder):
        model_name = "doanbao/bge-m3-medical-vn-lora-v2"

    with pytest.raises(RuntimeError, match="dựng bằng model"):
        HybridRRFStrategy(repo, index_dir=indexes / "faiss", bm25_dir=indexes / "bm25", embedder=Other())


def test_ready_indexes_always_use_semantic_rank(repo, indexes):
    s = HybridRRFStrategy(repo, index_dir=indexes / "faiss", bm25_dir=indexes / "bm25", embedder=FakeEmbedder())
    res = s.retrieve("khó thở, ho khạc đờm, SpO2 89", top_k=5)
    assert res["mode"] == "hybrid_faiss_bm25_rrf" and res["ranked"]
    assert all(r["semantic_rank"] is not None for r in res["ranked"])
