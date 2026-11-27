"""Bước 2 (Gold): cắt nhãn thuốc thành chunk, mỗi chunk mang đủ metadata nguồn.

Chạy:  python -m core.clinical_domains.pharmacy.rag.ingest.chunking
Đọc data/bronze/openfda_*.json, ghi data/gold/chunks.jsonl.

Cách cắt:
  1. Mỗi mục của nhãn (liều, chống chỉ định, tương tác...) là một "mục cha".
  2. Mục cha chia theo tiểu mục đánh số ("2.1 ...", "8.6 Renal Impairment").
  3. Tiểu mục dài thì chia tiếp theo câu, có chồng lấn.
Link và metadata nằm trong payload. Văn bản đem embed chỉ gồm
"tên thuốc + tên mục + nội dung", không chứa URL.
"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from typing import Iterator

from core.clinical_domains.pharmacy.rag import config, fda_tables

# Tiểu mục kiểu "2.1 Adult Dosage" hoặc "8.6 Renal Impairment"
SUBSECTION = re.compile(r"(?=(?<![\d.])\d{1,2}\.\d{1,2}\s+[A-Z][A-Za-z])")
SENTENCE_END = re.compile(r"(?<=[.!?;])\s+")


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


_CONNECTORS = {"and", "or", "of", "in", "with", "for", "the", "to", "on", "by", "a", "an"}


def subsection_title(part: str) -> str:
    """Lấy tiêu đề tiểu mục ở đầu đoạn, ví dụ "8.6 Renal Impairment".

    Nhãn openFDA là văn bản phẳng, tiêu đề dính liền câu đầu. Quy tắc: tiêu đề gồm
    các từ viết hoa liền nhau; từ viết hoa đứng ngay trước một từ thường là đầu câu.
    """
    words = part.split()
    if not words or not re.fullmatch(r"\d{1,2}\.\d{1,2}", words[0]):
        return ""
    title = [words[0]]
    for i in range(1, min(len(words), 10)):
        w = words[i]
        nxt = words[i + 1] if i + 1 < len(words) else ""
        if w.lower() in _CONNECTORS and len(title) > 1:
            title.append(w)
        elif w[:1].isupper() and (not nxt or nxt[:1].isupper() or nxt.lower() in _CONNECTORS
                                  or not nxt[:1].isalpha()):
            title.append(w.rstrip(":"))
        else:
            break
    while len(title) > 1 and title[-1].lower() in _CONNECTORS:
        title.pop()
    return " ".join(title) if len(title) > 1 else ""


def split_subsections(text: str) -> list[tuple[str, str]]:
    """Trả về [(tiêu đề tiểu mục, nội dung)]. Không có tiểu mục thì trả một phần."""
    parts = [p.strip() for p in SUBSECTION.split(text) if p.strip()]
    return [(subsection_title(p), p) for p in parts] or [("", text)]


def sentences(text: str, max_words: int) -> list[str]:
    """Tách câu. Mảnh sau dấu chấm mà bắt đầu bằng chữ thường ("S. pneumoniae") thì nối lại.

    Câu dài hơn max_words (thường là bảng trong PDF, không có dấu câu) bị cắt theo số từ.
    """
    out: list[str] = []
    for part in SENTENCE_END.split(text):
        if out and part[:1].islower():
            out[-1] += " " + part
        else:
            out.append(part)
    result: list[str] = []
    for s in out:
        words = s.split()
        for i in range(0, len(words), max_words):
            result.append(" ".join(words[i:i + max_words]))
    return [s for s in result if s]


def split_by_size(text: str, max_words: int, overlap: int) -> list[str]:
    """Chia theo câu để không cắt ngang câu, có chồng lấn giữa hai chunk liền nhau."""
    chunks: list[str] = []
    cur: list[str] = []
    n = 0
    for s in sentences(text, max_words - overlap):
        w = len(s.split())
        if cur and n + w > max_words:
            chunks.append(" ".join(cur))
            tail: list[str] = []
            k = 0
            for prev in reversed(cur):  # giữ lại vài câu cuối làm phần chồng lấn
                words = prev.split()
                if k + len(words) > 2 * overlap:  # câu quá dài: chỉ lấy phần đuôi
                    words = words[-(overlap - k):] if k < overlap else []
                if words:
                    tail.insert(0, " ".join(words))
                    k += len(words)
                if k >= overlap:
                    break
            cur, n = tail, k
        cur.append(s)
        n += w
    if cur:
        chunks.append(" ".join(cur))
    return chunks


def make_chunk_id(text: str) -> str:
    """Khoá chunk = băm(nội dung + bản chunking + bản model embedding).

    Nội dung không đổi thì id không đổi, nạp lại không tạo bản trùng.
    Đổi model hoặc cách cắt thì id đổi, buộc phải embed lại.
    """
    raw = f"{text}|{config.CHUNK_VERSION}|{config.EMBEDDING_MODEL}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return str(uuid.UUID(digest[:32]))


def chunks_from_label(record: dict) -> Iterator[dict]:
    label = record["label"]
    drug = record["drug"]
    fda = label.get("openfda", {})
    brand = (fda.get("brand_name") or [""])[0]
    doc_title = f"{drug.title()} ({brand}) – Prescribing information" if brand else f"{drug.title()} – Prescribing information"
    eff = label.get("effective_time", "")
    published = f"{eff[:4]}-{eff[4:6]}-{eff[6:8]}" if len(eff) >= 8 else None

    def chunk(piece: str, heading: str, parent_id: str, section_type: str) -> dict:
        return {
            "chunk_id": make_chunk_id(f"{parent_id}|{piece}"),
            "parent_id": parent_id,
            "text": piece,
            # Văn bản đem embed: thêm tên thuốc và tên mục để chunk giữ ngữ cảnh
            "embed_text": f"{drug} | {heading} | {piece}",
            "source_id": f"S-FDA-{drug.upper()}",
            "doc_title": doc_title,
            "section_title": heading,
            "section_type": section_type,
            "drug": drug,
            "drugs_mentioned": [drug],
            "disease": None,
            "doc_type": "label",
            "lang": "en",
            "url": record["url"],
            "url_anchor": heading,
            "page": None,
            "publisher": "FDA / NLM DailyMed",
            "published_date": published,
            "retrieved_at": record["retrieved_at"],
            "license": "public domain (CC0, openFDA)",
            "access": "open",
            "status": "current",
            "embedding_model": config.EMBEDDING_MODEL,
            "chunk_version": config.CHUNK_VERSION,
        }

    for field, section_type in config.LABEL_SECTIONS.items():
        if field not in label:
            continue
        section_text = clean(" ".join(label[field]))
        if not section_text:
            continue
        section_title = field.replace("_", " ").title()
        parent_id = f"openfda:{label['set_id']}:{field}"
        # Bảng: gỡ chữ phẳng (bị trộn cột) khỏi văn bản mục, nạp riêng bản có cấu trúc theo dòng
        tables = label.get(f"{field}_table", []) if field in fda_tables.TABLE_FIELDS else []
        for html in tables:
            section_text, _ = fda_tables.strip_table_text(section_text, html)
        for sub_title, sub_text in split_subsections(section_text):
            for piece in split_by_size(sub_text, config.CHUNK_MAX_WORDS, config.CHUNK_OVERLAP_WORDS):
                heading = f"{section_title} – {sub_title}" if sub_title else section_title
                yield chunk(piece, heading, parent_id, section_type)
        for html in tables:
            table = fda_tables.parse_table(html)
            if not table["lines"]:
                continue
            heading = f"{section_title} – {table['title'][:100] or 'Bảng'}"
            for piece in _group_lines(table["lines"], config.CHUNK_MAX_WORDS - 40):
                yield chunk(f"{table['title']}\n{piece}".strip(), heading, parent_id, section_type)


def _group_lines(lines: list[str], max_words: int) -> list[str]:
    """Gộp các dòng bảng thành đoạn không quá max_words từ, không cắt ngang một dòng."""
    out: list[str] = []
    cur: list[str] = []
    n = 0
    for line in lines:
        w = len(line.split())
        if cur and n + w > max_words:
            out.append("\n".join(cur))
            cur, n = [], 0
        cur.append(" ".join(line.split()[:max_words]))
        n += min(w, max_words)
    if cur:
        out.append("\n".join(cur))
    return out


def build_all() -> list[dict]:
    from .chunk_docs import build_docs  # import muộn: chunk_docs dùng hàm của file này

    def all_chunks() -> Iterator[dict]:
        for path in sorted(config.BRONZE.glob("openfda_*.json")):
            yield from chunks_from_label(json.loads(path.read_text(encoding="utf-8")))
        yield from build_docs()

    seen: set[str] = set()
    chunks: list[dict] = []
    for c in all_chunks():
        if len(c["text"].split()) < 8:  # chỉ có tiêu đề mục, không có nội dung
            continue
        if c["chunk_id"] not in seen:  # khử trùng lặp
            seen.add(c["chunk_id"])
            chunks.append(c)
    return chunks


def main() -> None:
    chunks = build_all()
    config.GOLD.mkdir(parents=True, exist_ok=True)
    out = config.GOLD / "chunks.jsonl"
    with out.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    by_type: dict[str, int] = {}
    for c in chunks:
        by_type[c["doc_type"]] = by_type.get(c["doc_type"], 0) + 1
    sizes = sorted(len(c["text"].split()) for c in chunks)
    print(f"Đã ghi {len(chunks)} chunk -> {out}")
    print(f"  theo loại: {by_type}")
    if sizes:
        print(f"  số từ mỗi chunk: trung vị {sizes[len(sizes) // 2]}, lớn nhất {sizes[-1]}")
    by_source: dict[str, int] = {}
    for c in chunks:
        if c["doc_type"] == "guideline":
            by_source[c["source_id"]] = by_source.get(c["source_id"], 0) + 1
    for s, n in by_source.items():
        print(f"  {s}: {n}")


if __name__ == "__main__":
    main()
