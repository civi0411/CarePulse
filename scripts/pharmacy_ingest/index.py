"""Nạp đồng bộ các chunk Dược chuẩn hóa vào UnifiedQdrantStore (384-d MiniLM ONNX + Sparse BM25)."""
from __future__ import annotations

from core.infrastructure.vector.qdrant_store import get_unified_vector_store


def main() -> None:
    store = get_unified_vector_store()
    count = store.ingest_pharmacy_gold_chunks()
    print(f"Đã đồng bộ {count} điểm Dược vào '{store.collection_name}' (tổng toàn viện: {store.count()}).")


if __name__ == "__main__":
    main()
