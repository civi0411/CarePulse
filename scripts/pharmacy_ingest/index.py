"""Bước 3: embed các chunk trong data/gold/chunks.jsonl và nạp vào Qdrant.

Chạy:  python -m core.clinical_domains.pharmacy.rag.ingest.index           (dùng BGE-M3)
       python -m core.clinical_domains.pharmacy.rag.ingest.index --fake    (embedding giả, chỉ để thử đường ống)

Nạp tăng dần theo chunk_id (băm nội dung + bản chunking + bản model):
  - chunk đã có trong collection thì không embed lại;
  - điểm trong collection không còn trong chunks.jsonl (tài liệu bị gỡ, cắt lại) thì bị xoá.
"""
from __future__ import annotations

import json
import sys

from core.clinical_domains.pharmacy.rag import config, store
from scripts.pharmacy_ingest.ingest_embedder import BgeM3Embedder, FakeEmbedder


def load_chunks() -> list[dict]:
    path = config.GOLD / "chunks.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def main() -> None:
    fake = "--fake" in sys.argv
    name = config.COLLECTION + ("_fake" if fake else "")
    chunks = load_chunks()
    client = store.get_client()
    have = store.existing_ids(client, name)
    wanted = {c["chunk_id"] for c in chunks}
    stale = sorted(have - wanted)
    store.delete_ids(client, stale, name)
    new = [c for c in chunks if c["chunk_id"] not in have]
    if new:
        embedder = FakeEmbedder() if fake else BgeM3Embedder(config.EMBEDDING_MODEL)  # nạp model chỉ khi cần
        store.upsert_chunks(client, embedder, new, name=name)
    total = client.count(name).count if client.collection_exists(name) else 0
    print(f"Collection '{name}': thêm {len(new)}, xoá {len(stale)}, giữ {len(chunks) - len(new)}. "
          f"Tổng số điểm: {total}")


if __name__ == "__main__":
    main()
