"""Bước 2 (Gold): cắt hướng dẫn điều trị (PDF Bộ Y tế) và chương LiverTox, LactMed (BITS XML).

Được gọi từ chunking.build_all(). Cách cắt giống nhãn thuốc: mục cha -> tiểu mục -> theo câu.
PDF: tiêu đề nhận theo đánh số ("CHƯƠNG 3.", "3.2.", "3.2.1.", "A.", "II."), mỗi chunk nhớ số trang
để link mở đúng trang (#page=N). Bỏ trang bìa quyết định, mục lục, tài liệu tham khảo,
và dòng dấu chữ ký số (có tên người ký).
"""
from __future__ import annotations

import json
import re
from typing import Iterator

from lxml import etree

from core.clinical_domains.pharmacy.rag import config
from .chunking import clean, make_chunk_id, split_by_size
from core.clinical_domains.pharmacy.rag.drugs import detect

# ---------- PDF hướng dẫn điều trị ----------

_HEADING = re.compile(
    r"^(?P<num>CHƯƠNG\s+\d+\.?|PHỤ LỤC\s+\d+\.?|TÀI LIỆU THAM KHẢO"
    r"|\d{1,2}(?:\.\d{1,2}){1,3}\.(?=\s)|[A-H]\.(?=\s+\S\S)"
    r"|(?:I|II|III|IV|V|VI|VII|VIII|IX|X)\.(?=\s))\s*(?P<title>.*)$")
_TOC = re.compile(r"(…|\.{5,})")
_STAMP = re.compile(r"_\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2}")   # dấu chữ ký số: tài khoản_tên_ngày giờ
_PAGE_NO = re.compile(r"^\d{1,3}$")
_LEGACY = str.maketrans({"ƣ": "ư", "Ƣ": "Ư"})                   # phông cũ của một số PDF tiếng Việt


def _level(num: str) -> int:
    if num.startswith(("CHƯƠNG", "PHỤ LỤC", "TÀI LIỆU")) or re.match(r"[A-H]\.$", num):
        return 1
    if re.match(r"[IVX]+\.$", num):
        return 2
    return 1 + num.count(".")   # "1.1." -> 3, "1.3.1." -> 4


def _short(title: str, n: int = 90) -> str:
    title = title.strip(" :")
    return title if len(title) <= n else title[:n].rsplit(" ", 1)[0] + "…"


def _is_upper(s: str) -> bool:
    return s == s.upper() and any(c.isalpha() for c in s)


def pdf_sections(path, skip_pages: int = 0) -> list[dict]:
    import pymupdf  # import muộn: chỉ cần khi cắt PDF

    doc = pymupdf.open(path)
    return sections_from_pages([p.get_text() for p in doc], skip_pages)


def sections_from_pages(pages: list[str], skip_pages: int = 0) -> list[dict]:
    """Trả về [{heading, page, text}] theo thứ tự. Bỏ phần trước tiêu đề đầu tiên và mục tài liệu tham khảo.

    "heading" gồm tiêu đề mục cha và mục hiện tại. "text" bắt đầu bằng dòng tiêu đề vì nhiều văn bản
    viết câu nối liền sau số mục ("1.1. Thành viên chính: Lãnh đạo bệnh viện ...").
    """
    sections: list[dict] = []
    stack: list[tuple[int, dict]] = []
    cur: dict | None = None
    skipping = False
    for pno in range(skip_pages, len(pages)):
        lines = pages[pno].translate(_LEGACY).splitlines()
        if sum(1 for ln in lines if _TOC.search(ln)) >= 3:   # trang mục lục, kể cả dòng bị xuống dòng
            continue
        for raw in lines:
            line = raw.strip()
            if not line or _PAGE_NO.match(line) or _TOC.search(line) or _STAMP.search(line):
                continue
            m = _HEADING.match(line)
            if m and re.fullmatch(r"[A-H]\.", m.group("num")) and not m.group("title")[:2].isupper():
                m = None   # "C. pneumoniae" không phải tiêu đề; "C. YÊU CẦU" mới là tiêu đề
            if m:
                num = " ".join(m.group("num").split())
                level = _level(num)
                skipping = num.startswith("TÀI LIỆU") or (skipping and level > 1)
                while stack and stack[-1][0] >= level:
                    stack.pop()
                cur = {"num": num, "title": m.group("title").strip(), "page": pno + 1, "body": [],
                       "parent": stack[-1][1] if stack else None, "skip": skipping}
                stack.append((level, cur))
                sections.append(cur)
            elif cur is None or cur["skip"]:
                continue
            elif not cur["body"] and _is_upper(cur["title"]) and _is_upper(line):
                cur["title"] += " " + line      # tiêu đề viết hoa bị xuống dòng
            else:
                cur["body"].append(line)

    out = []
    for s in sections:
        if s["skip"] or len(" ".join(s["body"]).split()) < 5:
            continue
        name = _short(f"{s['num']} {s['title']}")
        parent = s["parent"]
        heading = f"{_short(parent['num'] + ' ' + parent['title'])} – {name}" if parent else name
        out.append({"heading": heading, "page": s["page"],
                    "text": clean(" ".join([s["title"], *s["body"]]))})
    return out


def chunks_from_pdf(doc: dict, meta: dict) -> Iterator[dict]:
    """Mục bảng ghi trong doc["table_sections"] được thay bằng từng dòng của bảng tra đã tách, nếu có."""
    path = config.BRONZE / "docs" / doc["file"]
    tables = {prefix: _table_rows(kind) for prefix, kind in doc.get("table_sections", {}).items()}
    for sec in pdf_sections(path, doc.get("skip_pages", 0)):
        if any(sec["heading"].startswith(p) and rows for p, rows in tables.items()):
            continue
        parent_id = f"{doc['source_id']}:p{sec['page']}:{sec['heading'][:60]}"
        for piece in split_by_size(sec["text"], config.CHUNK_MAX_WORDS, config.CHUNK_OVERLAP_WORDS):
            yield _doc_chunk(doc, meta, parent_id, sec["heading"], piece, page=sec["page"])
    for rows in tables.values():
        for heading, text, page, drug_keys in rows:
            c = _doc_chunk(doc, meta, f"{doc['source_id']}:{heading[:60]}", heading, text, page=page)
            c["drugs_mentioned"] = drug_keys
            c["section_type"] = "dosing"
            yield c


def _table_rows(kind: str) -> list[tuple[str, str, int, list[str]]]:
    """Dòng của bảng tra đã tách, dạng (tiêu đề, văn bản, trang, thuốc). Rỗng nếu chưa dựng bảng."""
    from core.clinical_domains.pharmacy.rag import renal  # import muộn: chỉ cần khi có bảng

    table = renal.load() if kind == "renal" else None
    if not table:
        return []
    out = []
    for r in table["rows"]:
        cells = {k: r[k] or "(ô trống trong bảng)" for k in ("usual", "clcr_50_90", "clcr_10_50", "clcr_lt10")}
        text = (f"{r['name']} ({r['route']}): liều thường dùng {cells['usual']}. Liều theo độ thanh thải creatinin "
                f"(Clcr): >50-90 ml/phút: {cells['clcr_50_90']}; 10-50 ml/phút: {cells['clcr_10_50']}; "
                f"<10 ml/phút: {cells['clcr_lt10']}.")
        out.append((f"{table['section']} – {r['name']} ({r['route']})", text, r["page"], r["drug_keys"]))
    return out


def _doc_chunk(doc: dict, meta: dict, parent_id: str, heading: str, piece: str, page: int | None) -> dict:
    short = doc["doc_title"].split(" (")[0]
    return {
        "chunk_id": make_chunk_id(f"{parent_id}|{piece}"),
        "parent_id": parent_id,
        "text": piece,
        "embed_text": f"{short} | {heading} | {piece}",
        "source_id": doc["source_id"],
        "doc_title": doc["doc_title"],
        "section_title": heading,
        "section_type": "guideline",
        "drug": None,
        "drugs_mentioned": detect(piece),
        "disease": doc.get("disease"),
        "doc_type": "guideline",
        "lang": doc["lang"],
        "url": f"{doc['url']}#page={page}" if page else doc["url"],
        "url_anchor": heading,
        "page": page,
        "publisher": doc["publisher"],
        "published_date": doc["published_date"],
        "retrieved_at": meta.get("retrieved_at"),
        "license": doc["license"],
        "access": "open",
        "status": "current",
        "embedding_model": config.EMBEDDING_MODEL,
        "chunk_version": config.CHUNK_VERSION,
    }


# ---------- LiverTox, LactMed (NCBI Bookshelf, BITS XML) ----------

_SKIP_SEC = re.compile(r"reference|bibliograph|substance identification|chemical and product|"
                       r"product information|other reference|case report|structure|^disclaimer", re.I)


def _strip(el) -> None:
    """Bỏ một phần tử XML nhưng giữ phần chữ đứng sau nó (tail)."""
    parent = el.getparent()
    if parent is None:
        return
    tail = el.tail or ""
    prev = el.getprevious()
    if prev is not None:
        prev.tail = (prev.tail or "") + tail
    else:
        parent.text = (parent.text or "") + tail
    parent.remove(el)


def ncbi_sections(xml: str) -> list[tuple[str, str]]:
    root = etree.fromstring(xml.encode("utf-8"))
    for tag in ("table-wrap", "fig", "ref-list", "xref", "label"):
        for el in list(root.iter(tag)):
            _strip(el)
    body = root.find(".//book-part/body")
    if body is None:
        return []
    secs = body.findall("sec")
    if not secs:
        return [("Overview", clean(" ".join(body.itertext())))]
    out = []
    for sec in secs:
        title = clean(sec.findtext("title") or "")
        if _SKIP_SEC.search(title):
            continue
        # LiverTox, LactMed: mục cấp 1 ("OVERVIEW", "Drug Levels and Effects") chỉ là vỏ, nội dung ở mục con
        parts = [s for s in sec.findall("sec")] or [sec]
        for part in parts:
            sub_title = clean(part.findtext("title") or "") or title
            if _SKIP_SEC.search(sub_title):
                continue
            head = part.find("title")
            if head is not None:
                _strip(head)
            text = clean(" ".join(part.itertext()))
            if len(text.split()) > 5:
                out.append((sub_title or "Overview", text))
    return out


def chunks_from_ncbi(record: dict) -> Iterator[dict]:
    info = config.NCBI_BOOKS[record["book"]]
    drug = record["drug"]
    doc_title = f"{info['title']} – {record['title']}"
    for title, text in ncbi_sections(record["xml"]):
        parent_id = f"{record['book']}:{drug}:{title}"
        for piece in split_by_size(text, config.CHUNK_MAX_WORDS, config.CHUNK_OVERLAP_WORDS):
            yield {
                "chunk_id": make_chunk_id(f"{parent_id}|{piece}"),
                "parent_id": parent_id,
                "text": piece,
                "embed_text": f"{drug} | {info['title']} – {title} | {piece}",
                "source_id": f"S-{record['book'].upper()}-{drug.upper()}",
                "doc_title": doc_title,
                "section_title": title,
                "section_type": info["section_type"],
                "drug": drug,
                "drugs_mentioned": [drug],
                "disease": None,
                "doc_type": "monograph",
                "lang": "en",
                "url": record["url"],
                "url_anchor": title,
                "page": None,
                "publisher": info["publisher"],
                "published_date": record.get("updated") or None,
                "retrieved_at": record["retrieved_at"],
                "license": record["license"],
                "access": "open",
                "status": "current",
                "embedding_model": config.EMBEDDING_MODEL,
                "chunk_version": config.CHUNK_VERSION,
            }


def build_docs() -> Iterator[dict]:
    for doc in config.DOCUMENTS:
        path = config.BRONZE / "docs" / doc["file"]
        if not path.exists():
            print(f"[thiếu] {doc['source_id']}: chưa tải {path.name}")
            continue
        meta_path = path.with_name(path.name + ".meta.json")
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        if doc["format"] == "pdf":
            yield from chunks_from_pdf(doc, meta)
    for book in config.NCBI_BOOKS:
        for path in sorted(config.BRONZE.glob(f"{book}_*.json")):
            yield from chunks_from_ncbi(json.loads(path.read_text(encoding="utf-8")))
