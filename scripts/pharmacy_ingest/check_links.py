"""Kiểm mọi link nguồn trong chunks.jsonl còn mở được.

Chạy:  python -m core.clinical_domains.pharmacy.rag.ingest.check_links
"""
from __future__ import annotations

import json

import requests

from core.clinical_domains.pharmacy.rag import config


def main() -> None:
    path = config.GOLD / "chunks.jsonl"
    # Bỏ phần "#page=N": cùng một file PDF chỉ kiểm một lần
    urls = sorted({json.loads(l)["url"].split("#")[0] for l in path.read_text(encoding="utf-8").splitlines() if l})
    bad = 0
    for url in urls:
        try:
            code = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"}).status_code
        except requests.RequestException as e:
            code = f"lỗi: {e.__class__.__name__}"
        ok = code == 200
        bad += not ok
        print(f"{'OK ' if ok else 'HỎNG'} {code} {url}")
    print(f"{len(urls) - bad}/{len(urls)} link mở được")


if __name__ == "__main__":
    main()
