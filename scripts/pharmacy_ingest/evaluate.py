"""Đo Recall@k trên bộ câu hỏi mẫu (evals/pharmacist/golden_set.jsonl).

Chạy:  python -m core.clinical_domains.pharmacy.rag.ingest.evaluate            (BGE-M3 + rerank)
       python -m core.clinical_domains.pharmacy.rag.ingest.evaluate --fake     (embedding giả)

Mỗi dòng của golden_set.jsonl có một hoặc vài trường điều kiện:
  {"question": "...", "drug": "warfarin", "section_types": ["interaction"]}
  {"question": "...", "source_id": "S-BYT-2147-2026"}
Một câu được tính là "trúng" khi trong top k có ít nhất một đoạn thoả mọi điều kiện của câu đó.
Đây là thước đo thô. Khi có câu hỏi thật của dược sĩ, thay bằng đoạn nguồn đúng do dược sĩ chỉ ra.
"""
from __future__ import annotations

import json
import sys

from core.clinical_domains.pharmacy.rag import config, store
from scripts.pharmacy_ingest.ingest_embedder import BgeM3Embedder, FakeEmbedder
from core.clinical_domains.pharmacy.rag.retrieve import Reranker, retrieve_for_order


def is_hit(item: dict, hits: list[dict]) -> bool:
    def ok(h: dict) -> bool:
        return (("drug" not in item or h["drug"] == item["drug"])
                and ("section_types" not in item or h["section_type"] in item["section_types"])
                and ("source_id" not in item or h["source_id"] == item["source_id"]))
    return any(ok(h) for h in hits)


def run(client, embedder, reranker, items: list[dict], name: str, k: int) -> tuple[float, list[str]]:
    misses = []
    for item in items:
        _, hits = retrieve_for_order(client, embedder, "", item["question"], reranker, name=name)
        hits = hits[:k]   # cùng đường truy xuất với chatbot
        if not is_hit(item, hits):
            misses.append(item["question"])
    return 1 - len(misses) / len(items), misses


def main() -> None:
    fake = "--fake" in sys.argv
    embedder = FakeEmbedder() if fake else BgeM3Embedder(config.EMBEDDING_MODEL)
    reranker = None if fake else Reranker()
    name = config.COLLECTION + ("_fake" if fake else "")
    path = config.GOLDEN_SET
    items = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    recall, misses = run(store.get_client(), embedder, reranker, items, name, config.TOP_K)
    print(f"Recall@{config.TOP_K}: {recall:.0%} ({len(items) - len(misses)}/{len(items)} câu)")
    for m in misses:
        print(f"  trượt: {m}")


if __name__ == "__main__":
    main()
