"""Bảng tra liều kháng sinh theo độ thanh thải creatinin (Phụ lục 1, QĐ 2147/QĐ-BYT 2026).

Chạy:  python -m core.clinical_domains.pharmacy.rag.renal     (đọc PDF trong data/bronze/docs/, ghi data/lookup/renal_dosing.json)

Đây là luật cố định: chọn cột theo giá trị Clcr ghi trong y lệnh, không dùng LLM.
Bảng tách tự động từ PDF theo toạ độ ô, CẦN DƯỢC SĨ RÀ trước khi dùng.
Bảng tính theo Clcr (ml/phút). eGFR không thay thế Clcr: khi y lệnh chỉ có eGFR, giao diện chỉ ra cột gần nhất
kèm cảnh báo, dược sĩ tự tính Clcr.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import config
from .drugs import detect

DOC = next(d for d in config.DOCUMENTS if d["source_id"] == "S-BYT-2147-2026")
OUT = config.LOOKUP / "renal_dosing.json"
COLUMNS = ["tt", "name", "route", "usual", "clcr_50_90", "clcr_10_50", "clcr_lt10"]
BANDS = {"clcr_50_90": ">50-90", "clcr_10_50": "10-50", "clcr_lt10": "<10"}


def _words(page) -> list[tuple[float, float, float, float, str]]:
    """Từ trên các dòng nằm ngang, kèm toạ độ. Bỏ dòng chạy chéo (dấu chữ ký số)."""
    out = []
    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            if abs(line["dir"][1]) > 0.01:
                continue
            for span in line["spans"]:
                cur: list[dict] = []
                for ch in span["chars"] + [{"c": " "}]:
                    if ch["c"].isspace():
                        if cur:
                            out.append((cur[0]["bbox"][0], min(c["bbox"][1] for c in cur),
                                        cur[-1]["bbox"][2], max(c["bbox"][3] for c in cur),
                                        "".join(c["c"] for c in cur)))
                        cur = []
                    else:
                        cur.append(ch)
    return out


def _hsegs(page) -> list[tuple[float, float, float]]:
    """Đoạn kẻ ngang của bảng: (y, x0, x1)."""
    segs = set()
    for dr in page.get_drawings():
        for it in dr["items"]:
            if it[0] == "l" and abs(it[1].y - it[2].y) < 1 and abs(it[2].x - it[1].x) > 20:
                segs.add((round(it[1].y, 1), round(min(it[1].x, it[2].x)), round(max(it[1].x, it[2].x))))
            elif it[0] == "re" and it[1].height < 2 and it[1].width > 20:
                segs.add((round(it[1].y0, 1), round(it[1].x0), round(it[1].x1)))
    return sorted(segs)


def _vsegs(page) -> list[tuple[float, float, float]]:
    """Đoạn kẻ dọc của bảng: (x, y0, y1)."""
    segs = set()
    for dr in page.get_drawings():
        for it in dr["items"]:
            if it[0] == "l" and abs(it[1].x - it[2].x) < 1 and abs(it[2].y - it[1].y) > 5:
                segs.add((round(it[1].x), min(it[1].y, it[2].y), max(it[1].y, it[2].y)))
            elif it[0] == "re" and it[1].width < 2 and it[1].height > 5:
                segs.add((round(it[1].x0), it[1].y0, it[1].y1))
    return sorted(segs)


def _has_vline(vsegs, x: float, y0: float, y1: float) -> bool:
    mid = (y0 + y1) / 2
    return any(abs(vx - x) <= 2 and a <= mid <= b for vx, a, b in vsegs)


def _cell(words, x0, x1, y0, y1) -> str:
    inside = [w for w in words if x0 <= (w[0] + w[2]) / 2 < x1 and y0 <= (w[1] + w[3]) / 2 < y1]
    inside.sort(key=lambda w: (round(w[1] / 4), w[0]))   # theo dòng rồi theo cột
    return " ".join(w[4] for w in inside).replace(" ,", ",")


def parse_page(page, state: dict) -> list[dict]:
    segs = _hsegs(page)
    starts = sorted({x0 for _, x0, _ in segs})
    if len(starts) < 7:
        return []
    xs = starts[:7] + [max(x1 for _, _, x1 in segs) + 1]     # 7 cột: TT, tên, đường dùng, liều, 3 mức Clcr
    words = _words(page)
    vsegs = _vsegs(page)
    row_ys = sorted({y for y, x0, _ in segs if x0 == xs[0]})          # đường kẻ cắt qua cột TT
    sub_ys = sorted({y for y, x0, _ in segs if x0 == xs[2]})          # đường kẻ cột đường dùng (dòng con)
    rows = []
    for a, b in zip(sub_ys, sub_ys[1:]):
        cells = {c: _cell(words, xs[i], xs[i + 1], a, b) for i, c in enumerate(COLUMNS) if i >= 2}
        # Ô gộp qua nhiều cột Clcr (vd "Không cần hiệu chỉnh liều"): không có đường kẻ dọc giữa hai cột
        groups = [[0]]
        for i in (1, 2):
            if _has_vline(vsegs, xs[4 + i], a, b):
                groups.append([i])
            else:
                groups[-1].append(i)
        for g in groups:
            if len(g) > 1:
                merged = _cell(words, xs[4 + g[0]], xs[5 + g[-1]], a, b)
                for i in g:
                    cells[list(BANDS)[i]] = merged
        top = max((y for y in row_ys if y <= a + 0.5), default=a)
        bottom = min((y for y in row_ys if y >= b - 0.5), default=b)
        tt = _cell(words, xs[0], xs[1], top, bottom)
        name = _cell(words, xs[1], xs[2], top, bottom)
        if "Đường" in cells["route"] or "Clcr" in cells["usual"] or ">50-90" in cells["clcr_50_90"]:
            continue   # dòng tiêu đề bảng
        if not cells["route"] and not cells["usual"]:
            if rows or state.get("last"):
                last = rows[-1] if rows else state["last"]
                for c in BANDS:   # phần đuôi của dòng bị ngắt trang: nối vào dòng trước
                    if cells[c] and cells[c] not in last[c]:
                        last[c] = f"{last[c]} {cells[c]}".strip()
            continue   # dòng tên nhóm thuốc ("β- lactam") không cần giữ
        if tt.isdigit():
            state["tt"], state["name"] = tt, name
        elif not tt and not name:
            tt, name = state.get("tt", ""), state.get("name", "")   # dòng bị ngắt sang trang sau
        rows.append({"tt": tt, "name": name, **cells, "page": page.number + 1})
    if rows:
        state["last"] = rows[-1]
    return rows


def build(pdf: Path | None = None) -> dict:
    import pymupdf

    pdf = pdf or config.BRONZE / "docs" / DOC["file"]
    doc = pymupdf.open(pdf)
    pages = [i for i in range(doc.page_count) if re.search(r"^PHỤ LỤC 1\.", doc[i].get_text(), re.M)
             and "…" not in doc[i].get_text()]
    if not pages:
        raise SystemExit("Không thấy Phụ lục 1 trong PDF")
    rows, state = [], {}
    for pno in range(pages[0], doc.page_count):
        if pno > pages[0] and re.search(r"^PHỤ LỤC 2\.", doc[pno].get_text(), re.M):
            break
        rows.extend(parse_page(doc[pno], state))
    for r in rows:
        r["drug_keys"] = detect(r["name"])
    meta_path = pdf.with_name(pdf.name + ".meta.json")
    retrieved = json.loads(meta_path.read_text(encoding="utf-8"))["retrieved_at"] if meta_path.exists() else None
    return {
        "source_id": DOC["source_id"], "doc_title": DOC["doc_title"], "section": "Phụ lục 1. Liều thường dùng "
        "và hiệu chỉnh liều kháng sinh ở người bệnh suy thận", "url": f"{DOC['url']}#page={pages[0] + 1}",
        "retrieved_at": retrieved, "license": DOC["license"],
        "note": "Tách tự động từ PDF theo toạ độ ô; cần dược sĩ rà. Cột tính theo Clcr (ml/phút).",
        "rows": rows,
    }


def load(path: Path = OUT) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


_CLCR = re.compile(r"\b(clcr|crcl|độ thanh thải creatinin|thanh thải creatinin|egfr|mlcl)\s*[:=]?\s*(\d{1,3}(?:[.,]\d+)?)",
                   re.I)


def kidney_value(text: str) -> tuple[str, float] | None:
    """Đọc chỉ số chức năng thận trong y lệnh. Trả về ("clcr" | "egfr", giá trị) hoặc None."""
    m = _CLCR.search(text)
    if not m:
        return None
    kind = "egfr" if "egfr" in m.group(1).lower() else "clcr"
    return kind, float(m.group(2).replace(",", "."))


_RENAL_TOPIC = re.compile(r"egfr|clcr|crcl|thanh thải|thận|\bliều\b|chỉnh liều|renal|dose", re.I)


def wants_renal(text: str) -> bool:
    """Chỉ tra bảng khi y lệnh hoặc câu hỏi nói tới chức năng thận hay liều."""
    return bool(_RENAL_TOPIC.search(text))


def band_for(value: float) -> str | None:
    if value > 90:
        return None   # bảng không có cột cho chức năng thận bình thường trên 90
    if value > 50:
        return "clcr_50_90"
    if value >= 10:
        return "clcr_10_50"
    return "clcr_lt10"


def lookup(drug_keys: list[str], text: str = "", table: dict | None = None) -> dict | None:
    """Các dòng của bảng cho những thuốc trong y lệnh, kèm cột ứng với giá trị thận (nếu có)."""
    table = table if table is not None else load()
    if not table:
        return None
    rows = [r for r in table["rows"] if set(r["drug_keys"]) & set(drug_keys)]
    if not rows:
        return None
    kv = kidney_value(text)
    band = band_for(kv[1]) if kv else None
    return {
        "source_id": table["source_id"], "doc_title": table["doc_title"], "section": table["section"],
        "url": table["url"], "retrieved_at": table["retrieved_at"], "license": table["license"],
        "note": table["note"], "kidney": {"kind": kv[0], "value": kv[1]} if kv else None,
        "band": band, "band_label": BANDS.get(band or ""), "rows": rows,
    }


def main() -> None:
    table = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(table, ensure_ascii=False, indent=1), encoding="utf-8")
    matched = sum(1 for r in table["rows"] if r["drug_keys"])
    print(f"Đã ghi {OUT}: {len(table['rows'])} dòng, {matched} dòng khớp thuốc trong drugs.py")


if __name__ == "__main__":
    main()
