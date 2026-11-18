"""Bảng trong nhãn thuốc openFDA (trường *_table, HTML theo chuẩn SPL) thành văn bản có cấu trúc.

Văn bản phẳng của nhãn trộn các cột của bảng vào nhau ("750 mg every 24 hours 750 mg every 48 hours ..."),
khiến LLM dễ đọc nhầm cột. Ở đây mỗi dòng bảng được ghi thành "tên cột: giá trị; ...",
và phần chữ phẳng của bảng được gỡ khỏi văn bản mục để LLM chỉ thấy bản có cấu trúc.
"""
from __future__ import annotations

import re

import lxml.html

# Các mục nhãn được tách bảng. Bảng phản ứng có hại, dược động học, nghiên cứu lâm sàng dài và ít dùng khi soát y lệnh.
TABLE_FIELDS = {"dosage_and_administration", "drug_interactions", "use_in_specific_populations",
                "dosage_forms_and_strengths", "boxed_warning", "contraindications", "warnings_and_cautions",
                "warnings", "precautions", "overdosage"}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _is_bold(cell) -> bool:
    if cell.tag == "th":
        return True
    text = _norm(cell.text_content())
    bold = _norm(" ".join(e.text_content() for e in cell.iter("content")
                          if "bold" in (e.get("stylecode") or e.get("styleCode") or "").lower()))
    return bool(text) and bold == text


def grid(table) -> list[list[tuple[str, bool]]]:
    """Lưới ô (chữ, có phải tiêu đề) đã trải ô gộp (rowspan, colspan). Bỏ tfoot. Dùng chung cho bảng HTML khác."""
    grid: list[list[tuple[str, bool]]] = []
    carry: dict[int, tuple[int, str, bool]] = {}      # cột -> (số dòng còn gộp, chữ, tiêu đề)
    trs = [tr for tr in table.iter("tr") if not any(a.tag == "tfoot" for a in tr.iterancestors())]
    for tr in trs:
        row: list[tuple[str, bool]] = []
        col = 0

        def fill_carry():
            nonlocal col
            while col in carry:
                n, text, head = carry[col]
                row.append((text, head))
                carry[col] = (n - 1, text, head)
                if n - 1 == 0:
                    del carry[col]
                col += 1

        in_head = any(a.tag == "thead" for a in tr.iterancestors())
        for cell in tr:
            if cell.tag not in ("td", "th"):
                continue
            fill_carry()
            text = _norm(cell.text_content())
            head = in_head or _is_bold(cell)
            span = int(cell.get("colspan") or 1)
            down = int(cell.get("rowspan") or 1)
            for _ in range(max(span, 1)):
                row.append((text, head))
                if down > 1:
                    carry[col] = (down - 1, text, head)
                col += 1
        fill_carry()
        if any(t for t, _ in row):
            grid.append(row)
    return grid


def parse_table(html: str) -> dict:
    """Trả về {"title", "lines", "notes"}. Mỗi dòng dữ liệu là một chuỗi "cột: giá trị; ...". """
    table = lxml.html.fromstring(html)
    caption = _norm(" ".join(c.text_content() for c in table.iter("caption")))
    notes = [_norm(tf.text_content()) for tf in table.iter("tfoot")]
    rows = grid(table)
    width = max((len(r) for r in rows), default=0)
    headers: list[str] = []
    group = ""
    lines: list[str] = []
    title = caption
    for i, row in enumerate(rows):
        row = row + [("", False)] * (width - len(row))
        texts = [t for t, _ in row]
        distinct = {t for t in texts if t}
        if len(distinct) == 1 and width > 1:            # dòng gộp hết các cột: tên nhóm hoặc tên bảng
            label = distinct.pop()
            if not title and not lines and not headers:
                title = label
            else:
                group = label
            continue
        if all(h for t, h in row if t):                  # dòng tiêu đề cột (có thể nhiều tầng)
            if headers and not lines and len(headers) == width:
                headers = [f"{a} – {b}" if a and b and a != b else (a or b) for a, b in zip(headers, texts)]
            else:
                headers = texts
            continue
        pairs, seen = [], set()
        for h, t in zip(headers or [""] * width, texts):
            if not t or (h, t) in seen or t == h:
                continue
            seen.add((h, t))
            pairs.append(f"{h}: {t}" if h else t)
        if pairs:
            lines.append((f"[{group}] " if group else "") + "; ".join(pairs))
    return {"title": title, "lines": lines, "notes": [n for n in notes if n]}


def strip_table_text(section_text: str, html: str) -> tuple[str, bool]:
    """Gỡ phần chữ phẳng của bảng khỏi văn bản mục. Định vị bằng 8 từ đầu và 8 từ cuối của bảng (bỏ tfoot)."""
    table = lxml.html.fromstring(html)
    for tf in list(table.iter("tfoot")):
        tf.getparent().remove(tf)
    # Ghép theo ô, mỗi ô cách nhau một dấu cách (text_content() dính chữ các ô viết liền nhau)
    words = " ".join(_norm(c.text_content()) for c in table.iter("caption", "td", "th")).split()
    if len(words) < 16:
        return section_text, False
    head, tail = " ".join(words[:8]), " ".join(words[-8:])
    start = section_text.find(head)
    if start < 0:
        return section_text, False
    end = section_text.find(tail, start)
    if end < 0:
        return section_text, False
    end += len(tail)
    span_words = len(section_text[start:end].split())
    if not 0.7 * len(words) <= span_words <= 1.5 * len(words):   # khớp nhầm chỗ khác: không gỡ
        return section_text, False
    return _norm(section_text[:start] + " " + section_text[end:]), True
