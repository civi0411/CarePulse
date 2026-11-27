"""Bước 1 (Bronze): tải mọi nguồn tri thức mở.

Chạy:  python -m core.clinical_domains.pharmacy.rag.ingest.fetch                 (tất cả)
       python -m core.clinical_domains.pharmacy.rag.ingest.fetch openfda ncbi    (chỉ một số nguồn: openfda, ncbi, docs, renal, ddinter, bhyt, qd5948)
"""
from __future__ import annotations

import sys

from core.clinical_domains.pharmacy.rag import bhyt, contraindicated, interactions, renal
from . import fetch_docs, fetch_ncbi, fetch_openfda

STEPS = {
    "openfda": fetch_openfda.main,   # nhãn thuốc FDA, link DailyMed
    "ncbi": fetch_ncbi.main,         # LiverTox, LactMed
    "docs": fetch_docs.main,         # hướng dẫn Bộ Y tế
    "renal": renal.main,             # bảng tra liều theo Clcr, tách từ Phụ lục 1 QĐ 2147
    "ddinter": interactions.main,    # bảng tra tương tác, không vào vector
    "bhyt": bhyt.main,               # danh mục BHYT từ bản chuyển chữ đặt sẵn (không tải tự động)
    "qd5948": contraindicated.main,  # tương tác chống chỉ định QĐ 5948, từ bản Word đặt sẵn
}


def main() -> None:
    chosen = [a for a in sys.argv[1:] if a in STEPS] or list(STEPS)
    for name in chosen:
        print(f"== {name}")
        STEPS[name]()


if __name__ == "__main__":
    main()
