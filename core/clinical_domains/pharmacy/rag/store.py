"""Qdrant: tạo collection, nạp chunk, tìm kiếm hybrid.

Một collection, hai vector đặt tên: "dense" và "sparse".
Collection này chỉ chứa tri thức mở. Không bao giờ ghi dữ liệu người bệnh vào đây.
"""
from __future__ import annotations

from qdrant_client import QdrantClient, models

from . import config
from .embedder import Embedder

# Các trường payload được lập chỉ mục để lọc. Tạo trước khi nạp dữ liệu.
INDEXED_FIELDS = ["drug", "drugs_mentioned", "section_type", "doc_type", "source_id", "status", "lang"]
# Trường không lưu vào payload (chỉ dùng lúc embed)
SKIP_FIELDS = {"embed_text"}


def get_client() -> QdrantClient:
    if config.QDRANT_URL:
        return QdrantClient(url=config.QDRANT_URL)
    return QdrantClient(path=config.QDRANT_PATH)  # chế độ file cục bộ, không cần Docker


def ensure_collection(client: QdrantClient, dim: int, name: str = config.COLLECTION) -> None:
    if client.collection_exists(name):
        return
    client.create_collection(
        collection_name=name,
        vectors_config={"dense": models.VectorParams(size=dim, distance=models.Distance.COSINE)},
        sparse_vectors_config={"sparse": models.SparseVectorParams()},
    )
    for field in INDEXED_FIELDS:
        client.create_payload_index(name, field_name=field,
                                    field_schema=models.PayloadSchemaType.KEYWORD)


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
