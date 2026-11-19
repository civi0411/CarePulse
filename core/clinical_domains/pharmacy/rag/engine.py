"""Model embedding, reranker và kết nối Qdrant dùng chung trong tiến trình (nạp một lần).

THUỘC: module dược sĩ (core/clinical_domains/pharmacy). GPU 4 GB chỉ đủ cho một bộ BGE-M3 + reranker, nên mọi nơi lấy qua get_engine().
RAG_FAKE=1: embedding giả, không reranker (kiểm thử, không cần model).
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field

from ..common import env
from . import bhyt, config, contraindicated, renal, store
from .embedder import BgeM3Embedder, Embedder, FakeEmbedder


@dataclass
class Engine:
    embedder: Embedder
    reranker: object | None
    client: object
    collection: str
    renal_table: dict | None
    bhyt_table: dict | None = None
    contra_table: dict | None = None   # QĐ 5948, tương tác chống chỉ định
    lock: threading.Lock = field(default_factory=threading.Lock)   # model GPU dùng chung, xử lý lần lượt


_engine: Engine | None = None
_init_lock = threading.Lock()


def get_engine() -> Engine:
    global _engine
    with _init_lock:
        if _engine is None:
            fake = env.get("RAG_FAKE") == "1"
            if fake:
                embedder, reranker, client = FakeEmbedder(), None, store.get_client()
            else:
                try:
                    from .retrieve import Reranker
                    embedder, reranker = BgeM3Embedder(config.EMBEDDING_MODEL), Reranker()
                    client = store.get_client()
                except ModuleNotFoundError:
                    # Máy trạm dev không cài FlagEmbedding (GPU): tự động dùng GoldJsonlClient (3.126 chunks)
                    embedder, reranker, client = FakeEmbedder(), None, store.GoldJsonlClient()
            _engine = Engine(embedder, reranker, client,
                             config.COLLECTION + ("_fake" if fake else ""), renal.load(), bhyt.load(),
                             contraindicated.load())
        return _engine


def set_engine(engine: Engine | None) -> None:
    """Thay engine (kiểm thử)."""
    global _engine
    _engine = engine
