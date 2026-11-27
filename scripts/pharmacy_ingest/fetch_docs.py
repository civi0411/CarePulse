"""Bước 1 (Bronze): hướng dẫn điều trị và văn bản chuyên môn trong config.DOCUMENTS.

Chạy:  python -m core.clinical_domains.pharmacy.rag.ingest.fetch_docs
Tải file gốc về data/bronze/docs/, ghi kèm file .meta.json (ngày tải, link, cỡ file).
"""
from __future__ import annotations

import hashlib
import json
from datetime import date

import requests

from core.clinical_domains.pharmacy.rag import config

DOCS = config.BRONZE / "docs"
_HEADERS = {"User-Agent": "Mozilla/5.0 (rag_test; open knowledge for a VinUni x Vinmec student project)"}


def fetch_doc(doc: dict) -> None:
    resp = requests.get(doc["url"], headers=_HEADERS, timeout=300)
    resp.raise_for_status()
    out = DOCS / doc["file"]
    out.write_bytes(resp.content)
    meta = {"source_id": doc["source_id"], "url": doc["url"], "retrieved_at": date.today().isoformat(),
            "bytes": len(resp.content), "sha256": hashlib.sha256(resp.content).hexdigest()}
    (DOCS / (doc["file"] + ".meta.json")).write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(f"[xong] {doc['source_id']}: {len(resp.content) // 1024} KB -> {out.name}")


def main() -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    for doc in config.DOCUMENTS:
        try:
            fetch_doc(doc)
        except requests.RequestException as e:
            print(f"[lỗi] {doc['source_id']}: {e.__class__.__name__}: {e}")


if __name__ == "__main__":
    main()
