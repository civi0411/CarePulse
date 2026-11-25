"""Test double dùng chung."""
import hashlib
import importlib
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

# Phải đặt trước mọi import `core.clinical_domains.nursing`: singleton `ward` dựng lúc import và xóa task trong kho mặc định.
from core.infrastructure.repositories import ward_state_store

ward_state_store._DEFAULT_DB_PATH = Path(tempfile.mkdtemp(prefix="carepulse-test-ward-")) / "ward_state.db"

import core.clinical_domains.nursing.rag as nursing_rag
from core.clinical_domains.nursing.assistant import careplan
from core.clinical_domains.nursing.rag import (
    BM25Index, CP03KnowledgeRepository, FaissVectorStore, HybridRRFStrategy, NursingCareService, NursingLLMConfig,
    NursingLLMGateway, RetrievalConfig,
)
from core.clinical_domains.nursing.rag.text_utils import tokenize_vi
from core.infrastructure.routing import (
    ClassifierUnavailable, Prediction, TaskClassifier, TaskRouter, load_routing_config,
)


# ------------------------------------------------------------------ tầng tích hợp: RAG điều dưỡng kín
class HashingEmbedder:
    """Vector túi từ băm (blake2b, ổn định giữa các tiến trình), chuẩn hóa L2. Không mang ngữ nghĩa."""

    model_name = "test/hashing-bow-256"
    dim = 256

    def encode(self, texts, show_progress=False):
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, text in enumerate(texts):
            for tok in tokenize_vi(text):
                out[i, int.from_bytes(hashlib.blake2b(tok.encode("utf-8"), digest_size=4).digest(), "big") % self.dim] += 1.0
        norms = np.linalg.norm(out, axis=1, keepdims=True)
        return out / np.where(norms == 0, 1.0, norms)

    def encode_query(self, query):
        return self.encode([query])[0]


@pytest.fixture(scope="session")
def hermetic_nurse_index(tmp_path_factory):
    """BM25 + FAISS dựng một lần mỗi phiên test vào thư mục tạm, phủ đủ kho CP03 (retriever bắt buộc phủ đủ)."""
    repo = CP03KnowledgeRepository()
    root = tmp_path_factory.mktemp("nurse_index")
    cfg = RetrievalConfig()
    BM25Index.build(repo.chunks, k1=cfg.bm25_k1, b=cfg.bm25_b, qt_titles=repo.qt_titles).save(root / "bm25_index")
    embedder = HashingEmbedder()
    FaissVectorStore(root / "faiss_index").build_or_update(repo.chunks, embedder=embedder, model_name=embedder.model_name)
    retriever = HybridRRFStrategy(repo, index_dir=root / "faiss_index", bm25_dir=root / "bm25_index", embedder=embedder)
    return SimpleNamespace(repo=repo, retriever=retriever)


@pytest.fixture
def hermetic_nurse_rag(hermetic_nurse_index, monkeypatch):
    """NursingCareService trên chỉ mục kín, cài vào singleton get_nursing_care_service(); LLM tắt.

    MIN_SEMANTIC_SCORE hiệu chỉnh cho model thật, vô nghĩa với vector băm → đặt 0.
    """
    service = NursingCareService(repo=hermetic_nurse_index.repo, retriever=hermetic_nurse_index.retriever,
                                 llm_gateway=NursingLLMGateway(NursingLLMConfig()))
    monkeypatch.setattr(nursing_rag, "_default_service", service)
    monkeypatch.setattr(careplan, "MIN_SEMANTIC_SCORE", 0.0)
    return SimpleNamespace(service=service, **vars(hermetic_nurse_index))


class MappingClassifier(TaskClassifier):
    """Trả chức năng đã định sẵn cho từng câu (đã lọc định danh); câu lạ → không khả dụng."""

    def __init__(self, mapping: dict[str, str]):
        self.mapping = mapping
        self.seen: list[str] = []

    def predict(self, text, tasks):
        self.seen.append(text)
        if text not in self.mapping:
            raise ClassifierUnavailable("unmapped")
        chosen = self.mapping[text]
        return Prediction(task_id=chosen, confidence=1.0,
                          probabilities={t.id: float(t.id == chosen) for t in tasks}, clear_request=1.0)


@pytest.fixture(scope="session", autouse=True)
def isolate_test_event_store(tmp_path_factory):
    """Isolate event store to a temporary database during pytest run to avoid polluting thin_ai_state.db."""
    from core.infrastructure.events.store import event_store
    test_db = tmp_path_factory.mktemp("events") / "test_events.db"
    event_store.db_path = str(test_db)
    event_store._memory_store = []
    event_store._init_db()


@pytest.fixture
def route_chat(monkeypatch):
    """Gắn bộ phân loại giả vào trợ lý của API /api/v1/nurse/chat; trả về bộ phân loại để kiểm tra câu đã gửi."""
    nurse_router = importlib.import_module("backend.app.presentation.api_v1.routers.nurse_router")

    def install(mapping: dict[str, str]) -> MappingClassifier:
        classifier = MappingClassifier(mapping)
        monkeypatch.setattr(nurse_router.assistant, "router", TaskRouter(load_routing_config(), classifier))
        return classifier

    return install
