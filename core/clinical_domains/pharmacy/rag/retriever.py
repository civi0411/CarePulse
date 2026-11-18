"""Truy xuất tri thức kèm mã nguồn. THUỘC: module dược sĩ (core/clinical_domains/pharmacy).

HỢP ĐỒNG mà cả ba vai dựa vào:
    retrieve(query, role, top_k) -> list[SourceChunk]
- Mỗi đoạn trả về PHẢI mang `source_id` có trong knowledge/pharmacist/chatbox/sources.yaml.
- Chỉ truy xuất nguồn có access = "open" hoặc "licensed" (đã được phép).
  Nguồn "reference-only" (UpToDate, eviQ) KHÔNG được nạp, không bao giờ xuất hiện ở đây.
- Không tìm thấy căn cứ thì trả danh sách rỗng, nơi gọi phải nói "không đủ nguồn",
  không được đoán.

`verify_sources(source_ids)` kiểm mọi mã nguồn AI sinh ra có tồn tại trong danh mục.
Dòng nào trỏ tới nguồn không có thì bị loại hoặc gắn nhãn "chưa có nguồn".

Cài đặt: hybrid dense + sparse (BGE-M3) trên Qdrant, rerank bằng bge-reranker-v2-m3 (xem retrieve.py).
"""
from __future__ import annotations

import fnmatch
from functools import lru_cache
from typing import Literal

import yaml
from pydantic import BaseModel

from . import config
from .engine import get_engine
from .retrieve import retrieve as _retrieve


RoleId = Literal["doctor", "pharmacist", "nurse"]


class SourceChunk(BaseModel):
    source_id: str
    locator: str      # mục/trang trong tài liệu
    text: str
    title: str = ""
    url: str = ""


@lru_cache(maxsize=1)
def _catalog() -> list[dict]:
    path = config.SOURCES
    return yaml.safe_load(path.read_text(encoding="utf-8"))["sources"]


def _entry(source_id: str) -> dict | None:
    """Mục trong danh mục; id có thể là mẫu như S-FDA-*."""
    return next((s for s in _catalog() if fnmatch.fnmatchcase(source_id, s["id"])), None)


def retrieve(query: str, role: RoleId | None = None, top_k: int = 5) -> list[SourceChunk]:
    """`query` phải đã qua shared/privacy/redact nếu có văn bản người dùng. `role` chưa dùng để lọc."""
    eng = get_engine()
    with eng.lock:
        hits = _retrieve(eng.client, eng.embedder, query, eng.reranker, top_k=top_k, name=eng.collection)
    out = []
    for h in hits:
        entry = _entry(h["source_id"])
        if entry is None or entry["access"] not in ("open", "licensed"):
            continue   # không trả nguồn ngoài danh mục hoặc reference-only
        page = f", trang {h['page']}" if h.get("page") else ""
        out.append(SourceChunk(source_id=h["source_id"], locator=f"{h['section_title']}{page}", text=h["text"],
                               title=h["doc_title"], url=h["url"]))
    return out


def verify_sources(source_ids: list[str]) -> list[str]:
    """Trả về các mã KHÔNG hợp lệ (rỗng nghĩa là tất cả đều ổn)."""
    return [s for s in source_ids if _entry(s) is None]
