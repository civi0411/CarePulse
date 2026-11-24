"""Bảng tra danh mục thuốc BHYT: Phụ lục I, Thông tư 20/2022/TT-BYT (1.037 hoạt chất). THUỘC: module dược sĩ (core/clinical_domains/pharmacy).

Chạy:  python -m core.clinical_domains.pharmacy.rag.bhyt
Đọc bản chuyển chữ (JSON của Datalab) của văn bản gốc trong data/bronze/docs/, ghi data/lookup/bhyt_tt20_2022.json.

Mỗi hoạt chất: số thứ tự, tên, các đường dùng (kèm dấu "+" ở 4 cột hạng bệnh viện), nhóm tác dụng, trang bản gốc,
và CỜ có điều kiện thanh toán hay không. Không lưu, không trả câu điều kiện (CLAUDE.md: không trích nguyên văn
điều khoản pháp lý vào giao diện); dược sĩ đọc ở trang bản gốc.
Bảng chuyển chữ tự động từ bản quét: kiểm đủ số thứ tự 1 → 1.037 khi dựng, vẫn cần dược sĩ rà xác suất.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import lxml.html

from . import config
from .drugs import BY_KEY, detect

DOC = config.BHYT
SRC = config.BRONZE / "docs" / DOC["ocr_file"]
OUT = config.LOOKUP / "bhyt_tt20_2022.json"
CONDITIONS_PATH = config.LOOKUP / "bhyt_conditions.json"
EXPECTED = 1037
TIERS = ["Hạng đặc biệt, I", "Hạng II", "Hạng III, IV", "Trạm y tế xã"]
_GROUP = re.compile(r"^\d+(\.\d+)*\.?\s+\S")
_BHYT_TOPIC = re.compile(r"bhyt|bảo hiểm|thanh toán|danh mục", re.I)


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower()).replace("đ", "d")
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _names(name: str) -> list[str]:
    """Tên dùng để tìm trong câu hỏi: tên chính (bỏ dấu *, phần trong ngoặc) và tên trong ngoặc."""
    base = _clean(re.sub(r"\(.*?\)|\*", " ", name))
    alts = [a.strip() for p in re.findall(r"\(([^)]*)\)", name) for a in re.split(r",| hoặc ", p)]
    return [_fold(n) for n in [base, *alts] if len(n) >= 5]


def _drug_keys(name: str) -> list[str]:
    """Khoá hoạt chất trong drugs.py. Thuốc phối hợp chỉ khớp khi đủ số thành phần (tránh nhầm
    "Paracetamol + chlorpheniramin" thành paracetamol)."""
    parts = len(re.sub(r"\(.*?\)", "", name).split("+"))
    return [k for k in detect(name) if len(BY_KEY[k].parts) == parts]


def _add_route(entry: dict, route: str, tiers: list[str] | None, note: str) -> None:
    """tiers: 4 ô hạng bệnh viện; None khi bản chuyển chữ mất một cột (không biết cột nào)."""
    entry["tier_uncertain"] |= tiers is None
    entry["has_condition"] |= bool(note) and note != "+"
    if route and route not in [r["route"] for r in entry["routes"]]:
        entry["routes"].append({"route": route, "tiers": [c == "+" for c in tiers] if tiers is not None else None})


def build(path: Path = SRC) -> dict:
    """Đọc từng dòng theo đúng số ô của dòng đó (không trải ô gộp: ô gộp dọc của dòng trên có lúc tràn sai).

    7-8 ô có số thứ tự: hoạt chất mới. 7-8 ô không có số thứ tự hoặc 5-6 ô: thêm đường dùng cho hoạt chất ngay trên.
    Một ô chữ dạng "6.2.1. ...": tên nhóm tác dụng.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    entries: dict[int, dict] = {}
    group, last = "", None
    for page in data["children"]:
        for block in page.get("children") or []:
            if block.get("block_type") != "Table":
                continue
            table = lxml.html.fromstring(re.sub(r"<br\s*/?>", " ", block["html"]))
            for tr in table.iter("tr"):
                cells = [_clean(td.text_content()) for td in tr if td.tag in ("td", "th")]
                filled = [c for c in cells if c]
                if len(filled) == 1 and _GROUP.match(filled[0]) and not re.fullmatch(r"\d{1,4}", filled[0]):
                    group = filled[0]                 # dòng nhóm, vd "6.2.1. Thuốc nhóm beta-lactam"
                    continue
                if len(cells) in (7, 8) and re.fullmatch(r"\d{1,4}", cells[0]) and 1 <= int(cells[0]) <= EXPECTED:
                    stt = int(cells[0])
                    last = entries.setdefault(stt, {
                        "stt": stt, "name": cells[1], "group": group, "page": block.get("page", 0) + 1,
                        "routes": [], "has_condition": False, "tier_uncertain": False,
                    })
                    _add_route(last, cells[2], cells[3:7] if len(cells) == 8 else None, cells[-1])
                elif last is None:
                    continue
                elif len(cells) in (7, 8) and not cells[0] and not cells[1] and cells[2]:
                    _add_route(last, cells[2], cells[3:7] if len(cells) == 8 else None, cells[-1])
                elif len(cells) in (5, 6) and cells[0] and not re.fullmatch(r"[\d+]*", cells[0]):
                    _add_route(last, cells[0], cells[1:5] if len(cells) == 6 else None, cells[-1])
    rows = [entries[k] for k in sorted(entries)]
    for e in rows:
        e["drug_keys"] = _drug_keys(e["name"])
        e["search_names"] = _names(e["name"])
    meta = path.with_name(DOC["pdf_file"] + ".meta.json")
    return {
        "source_id": DOC["source_id"], "doc_title": DOC["doc_title"], "url": DOC["url"],
        "published_date": DOC["published_date"], "license": DOC["license"], "note": DOC["note"],
        "provenance": json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else {},
        "count": len(rows), "missing_stt": [n for n in range(1, EXPECTED + 1) if n not in entries],
        "tiers": TIERS, "rows": rows,
    }


def load(path: Path = OUT) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def load_conditions(path: Path = CONDITIONS_PATH) -> dict | None:
    """Tải bảng chi tiết 210 điều kiện thanh toán BHYT từ Văn bản hợp nhất 15/VBHN-BYT."""
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def wants_bhyt(text: str) -> bool:
    """Chỉ tra khi y lệnh hoặc câu hỏi nói tới BHYT, thanh toán, danh mục."""
    return bool(_BHYT_TOPIC.search(text))


def lookup(
    drug_keys: list[str],
    text: str = "",
    table: dict | None = None,
    conditions_table: dict | None = None,
) -> dict | None:
    """Dòng danh mục cho các hoạt chất nhận diện được, cộng các tên hoạt chất khác xuất hiện trong câu hỏi.

    not_found: hoạt chất trong drugs.py không khớp dòng nào (đối chiếu theo tên, cần dược sĩ xác nhận).
    """
    table = table if table is not None else load()
    if not table:
        return None
    if conditions_table is None and table is not None and table.get("source_id") != "test":
        conditions_table = load_conditions()

    folded = _fold(text)
    rows, seen = [], set()
    for r in table["rows"]:
        by_key = set(r["drug_keys"]) & set(drug_keys)
        by_name = any(re.search(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])", folded) for n in r["search_names"])
        if (by_key or by_name) and r["stt"] not in seen:
            seen.add(r["stt"])
            rows.append(r)
    matched = {k for r in rows for k in r["drug_keys"]}
    not_found = [k for k in drug_keys if k not in matched]
    if not rows and not not_found:
        return None

    mapped_rows = []
    has_any_conditions = False
    for r in rows[:12]:
        item = {k: r[k] for k in ("stt", "name", "group", "page", "routes", "has_condition", "tier_uncertain")}
        if conditions_table and isinstance(conditions_table.get("rows"), dict):
            stt_key = str(r["stt"])
            c_entry = conditions_table["rows"].get(stt_key)
            if c_entry and "routes" in c_entry:
                c_texts = [rt["condition"] for rt in c_entry["routes"] if rt.get("condition")]
                if c_texts:
                    item["conditions_text"] = "; ".join(c_texts)
                    has_any_conditions = True
        mapped_rows.append(item)

    out = {
        "source_id": table["source_id"], "doc_title": table["doc_title"], "url": table["url"],
        "pdf_url": DOC["pdf_url"],   # tải PDF gốc; "url" là trang giới thiệu văn bản
        "view_url": config.view_url(DOC["pdf_file"]),   # bản lưu mở được tới trang (thêm #page=N); None nếu chưa có tệp
        "license": table["license"], "note": table["note"], "tiers": table["tiers"],
        "rows": mapped_rows,
        "not_found": [{"key": k, "vi": BY_KEY[k].vi if k in BY_KEY else k} for k in not_found],
    }
    if has_any_conditions and conditions_table:
        out["conditions_source_id"] = conditions_table.get("source_id", "S-VBHN15-BYT")
    return out


def main() -> None:
    if not SRC.exists():
        print(f"[bỏ qua] chưa có {SRC.name} trong {SRC.parent} (bản chuyển chữ của văn bản gốc)")
        return
    table = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(table, ensure_ascii=False, indent=1), encoding="utf-8")
    uncertain = sum(r["tier_uncertain"] for r in table["rows"])
    cond = sum(r["has_condition"] for r in table["rows"])
    print(f"Đã ghi {OUT}: {table['count']}/{EXPECTED} hoạt chất, thiếu số thứ tự: {table['missing_stt'] or 'không'}; "
          f"{cond} có điều kiện thanh toán; {uncertain} dòng cần đối chiếu cột hạng bệnh viện")


if __name__ == "__main__":
    main()
