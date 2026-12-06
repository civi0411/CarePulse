"""Qdrant: tạo collection, nạp chunk, tìm kiếm hybrid.

Một collection, hai vector đặt tên: "dense" và "sparse".
Collection này chỉ chứa tri thức mở. Không bao giờ ghi dữ liệu người bệnh vào đây.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
from pathlib import Path
import re
from types import SimpleNamespace
from typing import Protocol

from qdrant_client import QdrantClient, models

logger = logging.getLogger(__name__)

from . import config

Sparse = tuple[list[int], list[float]]


class Embedder(Protocol):
    dim: int

    def encode(self, texts: list[str]) -> tuple[list[list[float]], list[Sparse]]: ...


class FakeEmbedder:
    """Embedding băm từ cho kiểm thử đơn vị (0 network, 0 GPU)."""

    dim = 64

    def encode(self, texts: list[str]) -> tuple[list[list[float]], list[Sparse]]:
        dense, sparse = [], []
        for t in texts:
            vec = [0.0] * self.dim
            counts: dict[int, float] = {}
            for w in re.findall(r"[a-z0-9]+", t.lower()):
                h = int(hashlib.md5(w.encode()).hexdigest()[:8], 16)
                vec[h % self.dim] += 1.0
                counts[h % 100_000] = counts.get(h % 100_000, 0.0) + 1.0
            norm = math.sqrt(sum(x * x for x in vec)) or 1.0
            dense.append([x / norm for x in vec])
            sparse.append((list(counts), list(counts.values())))
        return dense, sparse

# Các trường payload được lập chỉ mục để lọc. Tạo trước khi nạp dữ liệu.
INDEXED_FIELDS = ["drug", "drugs_mentioned", "section_type", "doc_type", "source_id", "status", "lang"]
# Trường không lưu vào payload (chỉ dùng lúc embed)
SKIP_FIELDS = {"embed_text"}


class GoldJsonlClient:
    """Client dự phòng đọc trực tiếp data/pharmacist/gold/chunks.jsonl khi máy trạm không có GPU/FlagEmbedding."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (config.GOLD / "chunks.jsonl")
        if not self.path.exists():
            raise FileNotFoundError(f"Chưa có dữ liệu {self.path}")
        self._chunks_cache: list[dict] | None = None

    @property
    def _chunks(self) -> list[dict]:
        if self._chunks_cache is None:
            self._chunks_cache = [
                json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()
            ]
        return self._chunks_cache

    def count(self, collection_name: str = "") -> SimpleNamespace:
        try:
            from core.domain.ports import resolve_port
            n = resolve_port("vector_store").count(domain="pharmacy")
            if n:
                return SimpleNamespace(count=n)
        except Exception as exc:
            logger.debug("UnifiedQdrantStore count fallback to JSONL: %s", exc)
        return SimpleNamespace(count=len(self._chunks))

    def search_chunks(
        self,
        query: str,
        drugs: list[str] | None = None,
        doc_types: list[str] | None = None,
        limit: int = config.CANDIDATES,
    ) -> list[dict]:
        try:
            from core.domain.ports import resolve_port
            hits = resolve_port("vector_store").search_chunks(
                query=query,
                domain="pharmacy",
                drugs=drugs,
                doc_types=doc_types,
                limit=limit,
            )
            if hits:
                return [{k: v for k, v in h.items() if k not in SKIP_FIELDS} for h in hits]
        except Exception as e:
            logger.debug("Failed searching chunks in UnifiedQdrantStore from GoldJsonlClient: %s", e)

        tokens = set(re.findall(r"\w+", query.lower()))
        drug_set = set(drugs or [])
        type_set = set(doc_types or [])
        scored: list[dict] = []
        for c in self._chunks:
            if c.get("status") != "current":
                continue
            if type_set and c.get("doc_type") not in type_set:
                continue
            if drug_set:
                mentioned = set(c.get("drugs_mentioned") or [])
                if c.get("drug") not in drug_set and not (mentioned & drug_set):
                    continue
            sec = str(c.get("section_title", "")).lower()
            hay_tokens = set(re.findall(r"\w+", f"{sec} {c.get('text', '')}".lower()))
            sec_tokens = set(re.findall(r"\w+", sec))
            overlap = len(tokens & hay_tokens) + 2.0 * len(tokens & sec_tokens)
            score = overlap / max(len(tokens), 1)
            payload = {k: v for k, v in c.items() if k not in SKIP_FIELDS}
            scored.append({**payload, "score": round(score, 4)})
        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:limit]


def get_client() -> QdrantClient:
    """Ủy quyền về UnifiedQdrantStore duy nhất (không tạo QdrantClient riêng)."""
    from core.domain.ports import resolve_port

    vstore = resolve_port("vector_store")
    client = getattr(vstore, "_client", None)
    if client is None:
        raise RuntimeError("UnifiedQdrantStore._client chưa khả dụng (DEGRADED)")
    return client


def ensure_collection(client: QdrantClient, dim: int, name: str = config.COLLECTION) -> None:
    if client.collection_exists(name):
        return
    client.create_collection(
        collection_name=name,
        vectors_config={"dense": models.VectorParams(size=dim, distance=models.Distance.COSINE)},
        sparse_vectors_config={"sparse": models.SparseVectorParams()},
    )
    if config.QDRANT_URL:
        for field in INDEXED_FIELDS:
            client.create_payload_index(
                name,
                field_name=field,
                field_schema=models.PayloadSchemaType.KEYWORD,
            )


def upsert_chunks(client: QdrantClient, embedder: Embedder, chunks: list[dict],
                  name: str = config.COLLECTION, batch: int = 16) -> int:
    """Nạp theo chunk_id: chạy lại không tạo bản trùng."""
    ensure_collection(client, embedder.dim, name)
    for i in range(0, len(chunks), batch):
        part = chunks[i:i + batch]
        dense, sparse = embedder.encode([c["embed_text"] for c in part])
        points = [
            models.PointStruct(
                id=c["chunk_id"],
                vector={"dense": d,
                        "sparse": models.SparseVector(indices=s[0], values=s[1])},
                payload={k: v for k, v in c.items() if k not in SKIP_FIELDS},
            )
            for c, d, s in zip(part, dense, sparse)
        ]
        client.upsert(collection_name=name, points=points)
    return len(chunks)


def existing_ids(client: QdrantClient, name: str = config.COLLECTION) -> set[str]:
    """Mọi id điểm đang có trong collection."""
    if not client.collection_exists(name):
        return set()
    ids: set[str] = set()
    offset = None
    while True:
        points, offset = client.scroll(name, limit=1000, offset=offset, with_payload=False, with_vectors=False)
        ids.update(str(p.id) for p in points)
        if offset is None:
            return ids


def delete_ids(client: QdrantClient, ids: list[str], name: str = config.COLLECTION) -> None:
    if ids:
        client.delete(name, points_selector=models.PointIdsList(points=ids))


def delete_source(client: QdrantClient, source_id: str, name: str = config.COLLECTION) -> None:
    """Xoá mọi chunk của một nguồn. Dùng khi tài liệu bị gỡ hoặc bị thay thế."""
    client.delete(name, points_selector=models.FilterSelector(filter=models.Filter(
        must=[models.FieldCondition(key="source_id", match=models.MatchValue(value=source_id))])))


def hybrid_search(client: QdrantClient, embedder: Embedder, query: str,
                  drugs: list[str] | None = None, doc_types: list[str] | None = None,
                  limit: int = config.CANDIDATES, name: str = config.COLLECTION) -> list[dict]:
    """Tìm dense và sparse song song, gộp bằng RRF. Chỉ lấy tài liệu còn hiệu lực.

    drugs: chỉ lấy đoạn thuộc các thuốc này (nhãn, chuyên khảo) hoặc đoạn hướng dẫn có nhắc tới chúng.
    Ghi chú: giáo trình cho thấy trộn tuyến tính có thể tốt hơn RRF.
    Bắt đầu bằng RRF vì Qdrant có sẵn, đo trên bộ câu hỏi mẫu rồi mới đổi.
    """
    if hasattr(client, "search_chunks"):
        return client.search_chunks(query, drugs=drugs, doc_types=doc_types, limit=limit)
    dense, sparse = embedder.encode([query])
    must: list = [models.FieldCondition(key="status", match=models.MatchValue(value="current"))]
    if doc_types:
        must.append(models.FieldCondition(key="doc_type", match=models.MatchAny(any=doc_types)))
    should = None
    if drugs:
        should = [models.FieldCondition(key="drug", match=models.MatchAny(any=drugs)),
                  models.FieldCondition(key="drugs_mentioned", match=models.MatchAny(any=drugs))]
    flt = models.Filter(must=must, should=should)
    res = client.query_points(
        collection_name=name,
        prefetch=[
            models.Prefetch(query=dense[0], using="dense", limit=limit, filter=flt),
            models.Prefetch(query=models.SparseVector(indices=sparse[0][0], values=sparse[0][1]),
                            using="sparse", limit=limit, filter=flt),
        ],
        query=models.FusionQuery(fusion=models.Fusion.RRF),
        limit=limit,
        with_payload=True,
    )
    return [{**p.payload, "score": p.score} for p in res.points]
