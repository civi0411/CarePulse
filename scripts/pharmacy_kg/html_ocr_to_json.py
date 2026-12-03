"""Chuyển bản HTML của Datalab (không có số trang) sang JSON cùng dạng bản JSON của Datalab, để scripts/pharmacy_kg/clean_ocr.py lọc được.

    python -m scripts.pharmacy_kg.html_ocr_to_json <bản HTML> <PDF gốc> <đầu ra.json>

Cần PyMuPDF (pip install pymupdf) để đọc lớp chữ của PDF. HTML của Datalab là dãy phần tử phẳng (h1-h6, p, ul, ol,
table, img kèm div mô tả); mỗi phần tử thành một khối: tiêu đề → SectionHeader, đoạn → Text (hoặc Caption nếu là
"Hình/Bảng/Sơ đồ n…"), danh sách → ListGroup, bảng → Table (bảng ngay sau tiêu đề "MỤC LỤC" → TableOfContents),
ảnh → Figure (sơ đồ, biểu đồ) hoặc Picture (ảnh, logo, con dấu), ảnh giữ trong "images" như bản của Datalab.

Số trang: chữ của từng khối (bỏ dấu câu, khoảng trắng, công thức) được dò lần lượt trong lớp chữ của PDF, con trỏ chỉ
tiến về sau; khối không dò được (ảnh, bảng công thức) lấy trang của khối liền trước. Số trang in là dòng số đầu trang PDF.
"""
import argparse
import base64
import json
import re
import sys
import unicodedata
from pathlib import Path

FIGURE_ALT = re.compile(r"^(Flowchart|Diagram|Chart|Bar chart|Line chart|Pie chart|Graph|Table|Infographic|Schematic|Timeline|Scatter)", re.I)
CAPTION = re.compile(r"^(Hình|Bảng|Sơ đồ|Biểu đồ)\s*\d")
PROBE = 24


def key(text):
    """Chỉ giữ chữ và số, chữ thường: so được chữ HTML với lớp chữ PDF dù khác dấu câu, gạch đầu dòng, xuống dòng."""
    return "".join(char for char in unicodedata.normalize("NFC", text).lower() if char.isalnum())


def plain(markup):
    markup = re.sub(r"<math[^>]*>.*?</math>", " ", markup, flags=re.S)
    markup = re.sub(r'<div class="img-description".*', " ", markup, flags=re.S)
    return " ".join(re.sub(r"<[^>]+>", " ", markup).replace("&nbsp;", " ").split())


def elements(html):
    """Phần tử cấp cao nhất: dòng bắt đầu bằng đúng hai dấu cách rồi "<"; ảnh gộp với khối mô tả ngay sau nó."""
    parts = re.split(r"\n(?=  <\w)", "\n" + html)
    found = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if part.startswith('<div class="img-description"') and found and found[-1].startswith("<img"):
            found[-1] += "\n" + part
        else:
            found.append(part)
    return found


def block_type(element, in_toc):
    tag = re.match(r"<(\w+)", element).group(1)
    if re.fullmatch(r"h[1-6]", tag):
        return "SectionHeader"
    if tag in ("ul", "ol"):
        return "ListGroup"
    if tag == "table":
        return "TableOfContents" if in_toc else "Table"
    if tag == "img":
        alt = re.search(r'alt="([^"]*)"', element)
        return "Figure" if alt and FIGURE_ALT.match(alt.group(1)) else "Picture"
    text = plain(element)
    return "Caption" if CAPTION.match(text) and len(text) < 250 else "Text"


def page_texts(pdf):
    import pymupdf
    document = pymupdf.open(pdf)
    return [document[index].get_text() for index in range(document.page_count)]


def printed_number(text):
    first = next((line.strip() for line in text.splitlines() if line.strip()), "")
    return first if first.isdigit() else None


def convert(html_path, pdf_path):
    pages = page_texts(pdf_path)
    keys = [key(text) for text in pages]
    starts, whole = [], ""
    for value in keys:
        starts.append(len(whole))
        whole += value

    def page_at(position):
        low, high = 0, len(starts) - 1
        while low < high:
            middle = (low + high + 1) // 2
            low, high = (middle, high) if starts[middle] <= position else (low, middle - 1)
        return low

    blocks, cursor, current, in_toc, missed = [], 0, 0, False, 0
    for element in elements(Path(html_path).read_text(encoding="utf-8")):
        kind = block_type(element, in_toc)
        if kind == "SectionHeader":
            in_toc = plain(element).upper() in ("MỤC LỤC", "MỤC LỤC:")
        text = key(plain(element))
        found = -1
        if len(text) >= 8:
            # Dò đầu khối, rồi đoạn giữa (đầu khối có thể là ký hiệu PDF không có), trong khoảng 4 trang kể từ con trỏ.
            limit = starts[min(current + 4, len(starts) - 1)] + len(keys[min(current + 4, len(keys) - 1)])
            for offset in (0, len(text) // 2):
                probe = text[offset:offset + PROBE]
                if len(probe) < 8:
                    continue
                at = whole.find(probe, cursor, limit)
                if at >= 0:
                    found = max(at - offset, cursor)
                    break
        if found >= 0:
            current = page_at(found)
            cursor = found + min(len(text), PROBE)
        elif len(text) >= 8:
            missed += 1
        images = {}
        if kind in ("Figure", "Picture"):
            source = re.search(r'src="data:image/(\w+);base64,([^"]+)"', element)
            if source:
                images[f"{len(blocks):04d}_img.{source.group(1).replace('jpeg', 'jpg')}"] = source.group(2)
            element = re.sub(r'\s*src="data:[^"]+"', "", element)
        blocks.append({"block_type": kind, "html": element, "page": current, "images": images})
    children = []
    for index, text in enumerate(pages):
        own = [block for block in blocks if block["page"] == index]
        number = printed_number(text)
        header = [{"block_type": "PageHeader", "html": f"<p>{number}</p>", "page": index, "images": {}}] if number else []
        for order, block in enumerate(header + own):
            block["id"] = f"/page/{index}/{'Diagram' if block['block_type'] == 'Figure' else block['block_type']}/{order}"
        children.append({"id": f"/page/{index}/Page/{index}", "block_type": "Page", "page": index, "children": header + own})
    note = (f"Tạo từ {Path(html_path).name} bằng scripts/pharmacy_kg/html_ocr_to_json.py; số trang gán bằng cách dò chữ trong lớp chữ của "
            f"{Path(pdf_path).name}. {missed} khối không dò được lấy trang của khối liền trước.")
    return {"children": children, "metadata": {"ghi_chu": note, "so_khoi": len(blocks), "khoi_khong_do_duoc": missed}}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("html", type=Path)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = convert(args.html, args.pdf)
    args.output.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    pages = result["children"]
    print(json.dumps({**result["metadata"], "so_trang": len(pages),
                      "trang_khong_co_khoi": [page["page"] + 1 for page in pages if len(page["children"]) <= 1][:30]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.exit(main())
