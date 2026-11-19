"""Xay dung chi muc FAISS (IndexFlatIP + BAAI/bge-m3) cho module Dieu duong (CP03).

Doc duy nhat tu: knowledge/nurse/cp03_database/m*/03_embedding/*.jsonl
Ghi chi muc vao: data/nurse/faiss_index/ (da duoc bo qua trong .gitignore)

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

from core.clinical_domains.nursing.rag.embedder import BgeM3Embedder
from core.clinical_domains.nursing.rag.faiss_store import FaissVectorStore
from core.clinical_domains.nursing.rag.hybrid_retriever import DEFAULT_NURSE_INDEX_DIR
from core.clinical_domains.nursing.rag.repository import CP03KnowledgeRepository


def main() -> int:
    parser = argparse.ArgumentParser(description="Build FAISS + BAAI/bge-m3 index cho CP03 Nursing.")
    parser.add_argument("--index-dir", type=Path, default=DEFAULT_NURSE_INDEX_DIR)
    parser.add_argument("--model", type=str, default="BAAI/bge-m3")
    parser.add_argument("--device", type=str, default="auto", help="auto | cuda | cpu")
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--rebuild", action="store_true", help="Xay lai toan bo chi muc tu dau")
    parser.add_argument("--skip-ocr", action="store_true", help="Bo qua chunk nhap_ocr_chua_kiem")
    args = parser.parse_args()

    t0 = time.perf_counter()
    repo = CP03KnowledgeRepository()
    chunks = [
        c for c in repo.chunks
        if not (args.skip_ocr and c.get("trang_thai") == "nhap_ocr_chua_kiem")
    ]
    if not chunks:
        print("Khong tim thay chunk nao trong knowledge/nurse/cp03_database/.")
        return 1

    print(f"Da nap {len(chunks)} chunks tu {repo.db_root}")
    embedder = BgeM3Embedder(
        model_name=args.model,
        device=args.device,
        batch_size=args.batch_size,
    )
    store = FaissVectorStore(args.index_dir)
    manifest = store.build_or_update(
        chunks,
        embedder=embedder,
        model_name=args.model,
        force=args.rebuild,
        show_progress=True,
    )
    elapsed = time.perf_counter() - t0
    print(f"Hoan tat trong {elapsed:.2f}s -> {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
