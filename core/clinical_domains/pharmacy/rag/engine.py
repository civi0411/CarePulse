"""Model embedding, reranker và kết nối Qdrant dùng chung trong tiến trình (nạp một lần).

THUỘC: module dược sĩ (core/clinical_domains/pharmacy). GPU 4 GB chỉ đủ cho một bộ BGE-M3 + reranker, nên mọi nơi lấy qua get_engine().
RAG_FAKE=1: embedding giả, không reranker (kiểm thử, không cần model).
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field

from ..common import env
from . import bhyt, config, contraindicated, renal, store


@dataclass
class Engine:
    embedder: store.Embedder
    reranker: object | None
    client: object
    collection: str
    renal_table: dict | None
    bhyt_table: dict | None = None
    contra_table: dict | None = None
    lock: threading.Lock = field(default_factory=threading.Lock)


_engine: Engine | None = None
_init_lock = threading.Lock()


def get_engine() -> Engine:
    global _engine
    with _init_lock:
        if _engine is None:
            fake = env.get("RAG_FAKE") == "1"
            client = store.get_client() if fake else store.GoldJsonlClient()
            _engine = Engine(
                store.FakeEmbedder(),
                None,
                client,
                config.COLLECTION + ("_fake" if fake else ""),
                renal.load(),
                bhyt.load(),
                contraindicated.load(),
            )
        return _engine


def set_engine(engine: Engine | None) -> None:
    """Thay engine (kiểm thử)."""
    global _engine
    _engine = engine
