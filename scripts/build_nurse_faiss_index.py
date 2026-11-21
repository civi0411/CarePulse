"""Xay dung hai chi muc RAG cho module Dieu duong (CP03): BM25 + embedding FAISS.

Doc duy nhat tu: knowledge/nurse/cp03_database/m*/03_embedding/*.jsonl
Ghi chi muc vao (da duoc bo qua trong .gitignore):
    data/nurse/bm25_index/bm25.json       token BM25 + (id, text_hash) tung chunk
    data/nurse/faiss_index/               IndexFlatIP + metadata + manifest (ghi model embedding)
Model embedding mac dinh trung voi model luc truy van (NurseEmbedder); lech model thi retriever bao loi.

Cach chay:
    uv run python scripts/build_nurse_faiss_index.py
    uv run python scripts/build_nurse_faiss_index.py --rebuild --batch-size 32
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.clinical_domains.nursing.rag.bm25_index import BM25Index
from core.clinical_domains.nursing.rag.embedder import DEFAULT_MODEL_NAME, NurseEmbedder
from core.clinical_domains.nursing.rag.faiss_store import FaissVectorStore
from core.clinical_domains.nursing.rag.hybrid_retriever import (
    DEFAULT_NURSE_BM25_DIR,
    DEFAULT_NURSE_INDEX_DIR,
    RetrievalConfig,
)
from core.clinical_domains.nursing.rag.repository import CP03KnowledgeRepository


def main() -> int:
    parser = argparse.ArgumentParser(description="Build BM25 + FAISS index cho CP03 Nursing.")
    parser.add_argument("--index-dir", type=Path, default=DEFAULT_NURSE_INDEX_DIR)
    parser.add_argument("--bm25-dir", type=Path, default=DEFAULT_NURSE_BM25_DIR)
    parser.add_argument("--model", type=str, default=DEFAULT_MODEL_NAME)
    parser.add_argument("--device", type=str, default="auto", help="auto | cuda | cpu")
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--rebuild", action="store_true", help="Xay lai toan bo chi muc FAISS tu dau")
    args = parser.parse_args()

    t0 = time.perf_counter()
    repo = CP03KnowledgeRepository()
    chunks = repo.chunks
    if not chunks:
        print("Khong tim thay chunk nao trong kho CP03.")
        return 1
    print(f"Da nap {len(chunks)} chunks tu {repo.db_root}")

    cfg = RetrievalConfig()
    bm25_path = BM25Index.build(chunks, k1=cfg.bm25_k1, b=cfg.bm25_b, qt_titles=repo.qt_titles).save(args.bm25_dir)
    print(f"BM25 -> {bm25_path}")

    embedder = NurseEmbedder(model_name=args.model, device=args.device, batch_size=args.batch_size)
    manifest = FaissVectorStore(args.index_dir).build_or_update(
        chunks,
        embedder=embedder,
        model_name=args.model,
        force=args.rebuild,
        show_progress=True,
    )
    print(f"Hoan tat trong {time.perf_counter() - t0:.2f}s -> {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
