"""Bản nháp mô tả sơ đồ cho scripts/pharmacy_kg/clean_guidelines.py: lấy chữ tiếng Việt trong sơ đồ mà Datalab đã đọc (nhãn ô, mũi tên
của lưu đồ mermaid, bảng số liệu của biểu đồ), bỏ phần diễn giải tiếng Anh do máy tự sinh (hay dịch sai).

    python -m scripts.pharmacy_kg.draft_figure_text <thư mục OCR> [--ghi scripts/pharmacy_kg/huong_dan_mo_ta_hinh.json]

Chỉ thêm khóa chưa có: mô tả đã được người hoặc AI đọc ảnh viết lại (nguon_mo_ta khác MAY_DOC) không bị ghi đè.
Khóa là "<mã văn bản>|<mã khối Datalab>". Ảnh chụp, logo, con dấu (khối Picture) không mô tả: chú thích ảnh đã có trong văn bản.
"""
import argparse
import html
import json
import re
from pathlib import Path

from scripts.pharmacy_kg.clean_guidelines import CATALOG, fold, ocr_file
from scripts.pharmacy_kg.clean_ocr import MATH

MAY_DOC = "Chữ trong sơ đồ do máy OCR (Datalab) đọc, chưa đối chiếu ảnh gốc"
ENGLISH = re.compile(r"\b(the|and|of|with|is|are|this|that|flowchart|diagram|illustrates|shows|which|leads|arrow|box|from|into)\b", re.I)
VIETNAMESE = re.compile(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", re.I)
CAPTION = re.compile(r"^(Hình|Sơ đồ|Biểu đồ|Lưu đồ|Bảng)\s*[\dIVX]", re.I)


def english(text):
    """Câu diễn giải tiếng Anh: nhiều từ tiếng Anh thông dụng, ít chữ có dấu tiếng Việt."""
    return len(ENGLISH.findall(text)) >= 2 and len(VIETNAMESE.findall(text)) < len(text) / 25


TAGS = re.compile(r"</?(?:b|i|u|ul|ol|li|br|sup|sub|strong|em|p|span|div|math)(?:\s[^>]*)?/?>", re.I)


def label(text):
    """Nhãn một ô: bỏ thẻ định dạng (cả thẻ bị mã hóa hai lần), bỏ chú giải tiếng Anh trong ngoặc."""
    text = re.sub(r"<br\s*/?>|&lt;br\s*/?&gt;|\n", " ", text)
    text = html.unescape(TAGS.sub(" ", text))
    text = TAGS.sub(" ", text)
    for command, symbol in MATH.items():
        text = text.replace(command, symbol)
    text = re.sub(r"\s*\([A-Za-z][A-Za-z ,'/-]+\)", "", text)
    text = re.sub(r"^Path \d+:\s*", "", text.strip("\"' "))
    return " ".join(text.split())


def mermaid(code):
    """Lưu đồ mermaid → các dòng "ô → ô" (kèm điều kiện trên mũi tên)."""
    names, lines = {}, []
    node = r'([A-Za-z0-9_]+)\s*(?:\[\[?"?(.*?)"?\]?\]|\(\(?"?(.*?)"?\)?\)|\{"?(.*?)"?\})?'
    for raw in re.split(r"[;\n]", html.unescape(code)):
        raw = raw.strip()
        if not raw or raw.startswith(("graph", "flowchart", "style", "classDef", "class ", "linkStyle", "%%", "subgraph", "end")):
            continue
        parts = re.split(r"\s*(-->|---|==>|-\.->)\s*(?:\|([^|]*)\|)?\s*", raw)
        found = []
        for index in range(0, len(parts), 3):
            match = re.match(node, parts[index].strip())
            if not match:
                continue
            key, text = match.group(1), next((value for value in match.groups()[1:] if value), None)
            if text:
                names[key] = label(text)
            # Điều kiện ghi trên mũi tên đi ra từ ô này ("A -->|Có| B").
            found.append((key, label(parts[index + 2]) if index + 2 < len(parts) and parts[index + 2] else ""))
        for (start, condition), (end, _) in zip(found, found[1:]):
            lines.append((start, end, condition))
    text = []
    for start, end, condition in lines:
        if start not in names or end not in names:
            continue  # ô không có chữ (mã ô của máy đọc như "H", "J") không mang thông tin
        a, b = names[start], names[end]
        text.append(f"{a} → " + (f"[{condition}] " if condition else "") + b)
    lonely = [name for key, name in names.items() if not any(key in (s, e) for s, e, _ in lines)]
    return text + lonely


def describe(markup):
    parts = []
    for code in re.findall(r'<pre class="mermaid">(.*?)</pre>', markup, re.S):
        parts += mermaid(code)
    body = re.sub(r'<pre class="mermaid">.*?</pre>|<div class="img-alt">.*?</div>|<p class="img-desc">.*?</p>|<img[^>]*>', " ", markup, flags=re.S)
    for table in re.findall(r"<table.*?</table>", body, re.S):
        for row in re.findall(r"<tr[^>]*>(.*?)</tr>", table, re.S):
            cells = [label(cell) for cell in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)]
            if any(cells):
                parts.append(" | ".join(cells))
    body = re.sub(r"<table.*?</table>", " ", body, flags=re.S)
    for piece in re.findall(r"<(?:p|li)[^>]*>(.*?)</(?:p|li)>", body, re.S):
        text = label(re.sub(r"<math[^>]*>(.*?)</math>", r"\1", piece, flags=re.S))
        if text and not english(text):
            parts.append(text)
    unique = list(dict.fromkeys(part for part in parts if len(part) > 1))
    return "\n".join(unique)


def caption_near(blocks, index):
    """Chú thích "Hình/Sơ đồ n…" ngay trước hoặc sau khối hình (cùng trang)."""
    for offset in (1, -1, 2, -2):
        if 0 <= index + offset < len(blocks):
            page, block = blocks[index + offset]
            text = " ".join(re.sub(r"<[^>]+>", " ", block["html"]).split())
            if page == blocks[index][0] and block["block_type"] in ("Caption", "Text", "SectionHeader") and CAPTION.match(text) and len(text) < 200:
                return html.unescape(text)
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--ghi", type=Path, default=Path(__file__).with_name("huong_dan_mo_ta_hinh.json"))
    args = parser.parse_args()
    existing = json.loads(args.ghi.read_text(encoding="utf-8")) if args.ghi.exists() else {}
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    added, empty = 0, 0
    for entry in catalog["van_ban"]:
        document = json.loads(ocr_file(args.folder, entry["file_ocr"]).read_text(encoding="utf-8"))
        blocks = [(offset + 1, block) for offset, page in enumerate(document["children"]) for block in page.get("children") or []]
        for index, (page, block) in enumerate(blocks):
            if block["block_type"] != "Figure":
                continue
            key = f"{entry['ma']}|{block['id']}"
            if key in existing:
                continue
            text = describe(block["html"])
            if len(fold(text).split()) < 3:
                empty += 1
                continue
            existing[key] = {"tieu_de": caption_near(blocks, index) or f"Sơ đồ trang PDF {page}", "mo_ta": text, "nguon_mo_ta": MAY_DOC, "trang_pdf": page}
            added += 1
    existing.setdefault("_ghi_chu", "Mô tả sơ đồ cho scripts/pharmacy_kg/clean_guidelines.py, khóa \"<mã văn bản>|<mã khối Datalab>\". "
                        f"nguon_mo_ta \"{MAY_DOC}\" là bản nháp tự động; mô tả đã đọc ảnh thì ghi nguồn khác và không bị ghi đè.")
    ordered = {"_ghi_chu": existing.pop("_ghi_chu"), **dict(sorted(existing.items()))}
    args.ghi.write_text(json.dumps(ordered, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Thêm {added} bản nháp, {empty} sơ đồ không đọc được chữ; tổng {len(ordered) - 1} mô tả.")


if __name__ == "__main__":
    main()
