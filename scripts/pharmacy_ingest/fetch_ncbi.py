"""Bước 1 (Bronze): LiverTox và LactMed từ bản tải nguyên khối của NCBI Bookshelf.

Chạy:  python -m core.clinical_domains.pharmacy.rag.ingest.fetch_ncbi
Đọc luồng gói .tar.gz (khoảng 200 MB mỗi sách), không lưu gói. Chỉ giữ chương (BITS XML)
của các thuốc trong drugs.py, ghi data/bronze/{livertox|lactmed}_{thuốc}.json.
"""
from __future__ import annotations

import json
import re
import tarfile
from datetime import date

import requests
from lxml import etree

from core.clinical_domains.pharmacy.rag import config
from core.clinical_domains.pharmacy.rag.drugs import DRUGS


def norm_title(text: str) -> str:
    text = re.sub(r"[‐-―\-/,]", " ", text.lower())
    text = re.sub(r"\b(and|acid)\b", " ", text)
    return " ".join(text.split())


def wanted_titles() -> dict[str, str]:
    """Tên chương đã chuẩn hoá -> khoá thuốc. Thuốc phối hợp tìm theo tên ghép trước."""
    out: dict[str, str] = {}
    for d in DRUGS:
        names = list(d.titles) + ([d.parts[0]] if len(d.parts) == 1 else [" ".join(d.parts)])
        for n in names:
            out.setdefault(norm_title(n), d.key)
    return out


def chapter_meta(xml: bytes) -> dict:
    root = etree.fromstring(xml)
    title = root.findtext(".//book-part-meta/title-group/title") or ""
    nbk = root.xpath("string(.//book-part-meta/book-part-id[@book-part-id-type='accession'])") or ""
    perm = root.find(".//book-meta/permissions")
    if perm is None:
        perm = root.find(".//book-part-meta/permissions")
    license_text = " ".join(" ".join(perm.itertext()).split()) if perm is not None else ""
    updated = root.xpath("string(.//book-part-meta/pub-history/date[@date-type='updated']/@iso-8601-date)") \
        or root.xpath("string(.//book-part-meta/pub-date[@date-type='updated']/@iso-8601-date)") or ""
    return {"title": " ".join(title.split()), "nbk": nbk.strip(), "license_text": license_text,
            "updated": updated, "part_id": root.get("id", "")}


def fetch_book(book: str) -> list[str]:
    info = config.NCBI_BOOKS[book]
    targets = wanted_titles()
    found: dict[str, dict] = {}
    with requests.get(info["archive"], stream=True, timeout=120) as resp:
        resp.raise_for_status()
        resp.raw.decode_content = False
        with tarfile.open(fileobj=resp.raw, mode="r|gz") as tf:
            for member in tf:
                if not (member.isfile() and member.name.endswith(".nxml")):
                    continue
                data = tf.extractfile(member).read()
                meta = chapter_meta(data)
                key = targets.get(norm_title(meta["title"]))
                if key and key not in found:
                    found[key] = {"meta": meta, "xml": data.decode("utf-8")}
    for key, item in found.items():
        meta = item["meta"]
        url = (f"https://www.ncbi.nlm.nih.gov/books/{meta['nbk']}/" if meta["nbk"]
               else f"https://www.ncbi.nlm.nih.gov/books/n/{book}/{meta['part_id']}/")
        record = {
            "book": book, "drug": key, "title": meta["title"], "url": url,
            "updated": meta["updated"], "retrieved_at": date.today().isoformat(),
            "license": meta["license_text"] or info["license"], "xml": item["xml"],
        }
        out = config.BRONZE / f"{book}_{key}.json"
        out.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
    missing = [d.key for d in DRUGS if d.key not in found]
    print(f"[{book}] {len(found)} chương. Không có chương riêng: {', '.join(missing) or 'không'}")
    if found:
        sample = next(iter(found.values()))["meta"]
        print(f"  giấy phép trong tệp: {sample['license_text'][:200] or '(không ghi)'}")
    return list(found)


def main() -> None:
    config.BRONZE.mkdir(parents=True, exist_ok=True)
    for book in config.NCBI_BOOKS:
        fetch_book(book)


if __name__ == "__main__":
    main()
