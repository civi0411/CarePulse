"""Lọc bản OCR (định dạng JSON của Datalab) của một hướng dẫn chuyên môn thành dữ liệu sạch có số trang.

    python -m scripts.pharmacy_kg.clean_ocr <đầu ra.json> <bản OCR.json>[@trang PDF đầu tiên] [...] [--so-trang-goc N] [--mo-ta-hinh hinh.json]

Bỏ phần không phải nội dung chuyên môn: căn cứ, nơi nhận, chữ ký, trang bìa, ban biên soạn, mục lục, số trang.
Giữ thông tin văn bản (số hiệu, ngày, văn bản bị thay thế, hiệu lực) và mọi mục từ "I." trở đi.

Kết quả là hai danh sách phẳng để dựng đồ thị tri thức: "muc" (mã "m012", mục cha, cấp, đối tượng: tre_em, thieu_nien,
nguoi_lon, pnct, so_sinh hoặc null là chung) và "doan" (mã "m012.3", mục, loại: van_ban, danh_sach, bang, chu_thich,
hinh; số trang in, số trang PDF). Dữ kiện trong đồ thị trỏ về mã đoạn thay vì chép lại đoạn văn. Đoạn bị cắt ở cuối
trang được nối lại. Hình trong phần nội dung được thay bằng mô tả chữ lấy từ
--mo-ta-hinh (khóa là mã khối của Datalab); mô tả hình do OCR tự sinh không được dùng vì hay sai.
Nhiều bản OCR của cùng một văn bản (ví dụ trang 1-10 và 11-104) ghép được bằng "@" để ghi số trang PDF bắt đầu.
"""
import argparse
import html
import json
import re
import string
from collections import Counter
from pathlib import Path

FIGURE_TYPES = {"Picture", "Figure"}
SKIPPED_TYPES = {"PageHeader", "PageFooter", "TableOfContents"}
KINDS = {"ListGroup": "danh_sach", "Table": "bang", "Caption": "chu_thich", "Footnote": "chu_thich"}
MATH = {r"\leq": "≤", r"\le": "≤", r"\geq": "≥", r"\ge": "≥", r"\times": "×", r"\pm": "±", r"\%": "%", r"\circ": "°", r"\mu": "µ",
        r"\rightarrow": "→", r"\sim": "~"}
SUPERSCRIPTS = str.maketrans(string.digits, "⁰¹²³⁴⁵⁶⁷⁸⁹")
SUBSCRIPTS = str.maketrans(string.digits, "₀₁₂₃₄₅₆₇₈₉")
# Lỗi OCR lặp lại ở chữ in hoa có dấu.
FIXES = {"SÓT XUẤT HUYẾT": "SỐT XUẤT HUYẾT", "SÔT XUẤT HUYẾT": "SỐT XUẤT HUYẾT", "SÓT XUÁT HUYẾT": "SỐT XUẤT HUYẾT",
         "LƯU ĐỔ": "LƯU ĐỒ", "HỎI SỨC": "HỒI SỨC", "TUYỂN CƠ SỞ": "TUYẾN CƠ SỞ",
         # Phát hiện khi đối chiếu với ảnh trang gốc (tests/clinical/pharmacy/fixtures/kg/qd2760_doi_chieu_ban_goc.json).
         "làm đẩy mao mạch": "làm đầy mao mạch"}
BODY_START = re.compile(r"^I\.\s")
# Cấp tiêu đề của OCR không đều giữa các trang: phụ lục luôn là cấp cao nhất, mục La Mã là cấp 1, còn lại từ cấp 2.
APPENDIX = re.compile(r"^PH[ỤU] L[ỤU]C\s*\d")
ROMAN = re.compile(r"^[IVX]+\.\s")
LETTER = re.compile(r"^([A-H])\.\s")
ISSUED_WITH = re.compile(r"\(?Ban hành kèm theo [^)]*\)?\.?")
NUMBER = re.compile(r"^([A-H]\.?)?((?:\d+\.)*\d+)\.?\s")
# Đối tượng của mục, lấy từ tiêu đề mục hoặc mục cha gần nhất; None là áp dụng chung.
AUDIENCES = (("thieu_nien", r"13\s*-\s*16 tuổi|thiếu niên"), ("so_sinh", r"trẻ sinh từ mẹ"), ("pnct", r"phụ nữ có thai|PNCT"),
             ("tre_em", r"trẻ em|bệnh nhi|<\s*16 tuổi"), ("nguoi_lon", r"người lớn|≥\s*16 tuổi"))


def fraction(part):
    """Một phân số LaTeX thành "tử/mẫu", tử hoặc mẫu có phép tính thì đặt trong ngoặc."""
    wrap = lambda value: value.strip() if re.fullmatch(r"[\w.,%° ]*\w[\w.,%°]*", value.strip()) and " " not in value.strip() else f"({value.strip()})"
    return f"{wrap(part.group(1))}/{wrap(part.group(2))}"


def math_text(found):
    text = found.group(1)
    for command, symbol in MATH.items():
        text = text.replace(command, symbol)
    # Phân số: bỏ ngoặc của chỉ số trên, chỉ số dưới và \text{} trước, rồi đổi \frac{a}{b} từ trong ra ngoài.
    text = re.sub(r"\\text\{([^{}]*)\}", r"\1", text)
    text = re.sub(r"_\{([^{}]*[^\d{}][^{}]*)\}", r"_\1", text)
    count = 1
    while count:
        text, count = re.subn(r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", fraction, text)
    text = re.sub(r"\^\{?(\d+)\}?", lambda part: part.group(1).translate(SUPERSCRIPTS), text)
    text = re.sub(r"_\{?(\d+)\}?", lambda part: part.group(1).translate(SUBSCRIPTS), text)
    # Dấu mũ trước ký hiệu không phải số ("38,5^°C", "400U/L^*") là cách OCR viết, bản in không có.
    text = re.sub(r"\^\{?([°*])\}?", r"\1", text)
    text = re.sub(r"\^\{?([-+])\}?", lambda part: {"-": "⁻", "+": "⁺"}[part.group(1)], text)
    return re.sub(r"\\text\{([^}]*)\}|[{}]", lambda part: part.group(1) or "", text)


def plain(markup, fixes):
    text = re.sub(r"<math[^>]*>(.*?)</math>", math_text, markup, flags=re.S)
    text = re.sub(r"<sup>(\d+)</sup>", lambda part: part.group(1).translate(SUPERSCRIPTS), text)
    text = re.sub(r"<br\s*/?>", " ", text)
    text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())
    text = re.sub(r"\s+([.,;:)])", r"\1", text).replace("( ", "(")
    # Phân số OCR ghi dạng LaTeX: "\frac13" → "1/3", "\frac{1}{2}" → "1/2" (đối chiếu PDF gốc: "ấn sâu 1/3 bề dày lồng ngực").
    text, count = re.subn(r"\\frac\s*(?:\{\s*(\d+)\s*\}\s*\{\s*(\d+)\s*\}|(\d)(\d))", lambda part: "/".join(filter(None, part.groups())), text)
    fixes["phân số dạng LaTeX"] += count
    for wrong, right in FIXES.items():
        if wrong in text:
            fixes[wrong] += text.count(wrong)
            text = text.replace(wrong, right)
    # "PHỤ LỤC 7ĐIỀU TRỊ" → "PHỤ LỤC 7 ĐIỀU TRỊ"
    text, count = re.subn(r"^(PH[ỤU] L[ỤU]C \d+(?:\.\d+)?)(?=[A-ZĐÀ-Ỹ])", r"\1 ", text)
    fixes["thiếu dấu cách sau số phụ lục"] += count
    return text


def paragraphs(block, fixes):
    """Đoạn văn của một khối: mỗi mục danh sách, mỗi hàng bảng là một đoạn."""
    kind, markup = block["block_type"], block["html"]
    if kind == "ListGroup":
        return [plain(item, fixes) for item in re.findall(r"<li[^>]*>(.*?)</li>", markup, re.S)]
    if kind == "Table":
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", markup, re.S)
        return [" | ".join(plain(cell, fixes) for cell in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)) for row in rows]
    return [plain(markup, fixes)]


def metadata(blocks, fixes):
    text = " ".join(plain(block["html"], fixes) for block in blocks)
    number = re.search(r"Số:\s*(\d+)\s*/\s*(QĐ-[A-ZĐ]+)", text)
    date = re.search(r"ngày (\d{1,2}) tháng (\d{1,2}) năm (\d{4})", text)
    title = re.search(r"Về việc ban hành (.+?)(?= BỘ TRƯỞNG| Căn cứ)", text)
    # "thay thế Quyết định số …" hoặc "thay thế Hướng dẫn … ban hành kèm theo Quyết định số …".
    # Không vượt qua dấu chấm câu, để không bắt nhầm số của chính văn bản ở câu sau; ngày viết "29/7/2019" hoặc "17 tháng 04 năm 2020".
    replaces = re.search(r"thay thế\s(?:[^.;]*?\s)?Quyết định số\s*(\d+\s*/\s*[A-ZĐ-]+)\s+ngày\s+(\d{1,2}(?:\s*/\s*\d{1,2}\s*/\s*\d{4}| tháng \d{1,2} năm \d{4}))", text)
    effective = re.search(r"có hiệu lực ([^.]+)\.", text)
    return {
        "so_hieu": f"{number.group(1)}/{number.group(2)}" if number else None,
        "ngay_ban_hanh": f"{int(date.group(1)):02d}/{int(date.group(2)):02d}/{date.group(3)}" if date else None,
        "ten": title.group(1).strip() if title else None,
        "thay_the": f"Quyết định {replaces.group(1)} ngày {replaces.group(2)}" if replaces else None,
        "hieu_luc": effective.group(1).strip() if effective else None,
    }


def audience(title):
    return next((key for key, pattern in AUDIENCES if re.search(pattern, title, re.I)), None)


def numbering(title):
    """Số mục chuẩn hóa: "C1.1." và "C.1.1." đều thành "C.1.1"; "3. Can thiệp" thành ".3"."""
    found = NUMBER.match(title)
    return f"{(found.group(1) or '').rstrip('.')}.{found.group(2)}" if found else None


def sibling_level(title, stack):
    """Cấp của mục anh em liền trước (C.2.5.1 trước C.2.5.2, 2. trước 3.) khi mục đó còn mở; OCR gán cấp tiêu đề không đều."""
    token = numbering(title)
    if not token:
        return None
    head, _, last = token.rpartition(".")
    if int(last) < 2:
        return None
    wanted = f"{head}.{int(last) - 1}"
    return next((level for level, other, _ in reversed(stack) if numbering(other) == wanted), None)


def promoted(text, stack):
    """Tiêu đề mục chữ cái bị OCR đọc thành đoạn văn ("C. Điều trị SXHD nặng: người bệnh phải…"): chỉ nhận khi đó là
    chữ cái kế tiếp của mục chữ cái đang mở. Trả (tiêu đề, cấp, phần còn lại) hoặc None."""
    found = re.match(r"^([A-H])\.\s+([^:]{5,80}):\s*(.+)$", text)
    letters = [(level, LETTER.match(title).group(1)) for level, title, _ in stack if LETTER.match(title)]
    if found and letters and ord(found.group(1)) == ord(letters[-1][1]) + 1:
        return f"{found.group(1)}. {found.group(2)}", letters[-1][0], found.group(3)
    return None


def continues(previous, text, page):
    """Đoạn bị cắt ở cuối trang: đoạn trước chưa hết câu, đoạn sau bắt đầu bằng chữ thường hoặc số."""
    return bool(previous and previous["loai"] in ("van_ban", "danh_sach") and previous["trang_pdf_cuoi"] < page
                and not re.search(r"[.:;!?…)\]\"”]$", previous["noi_dung"]) and (text[:1].islower() or text[:1].isdigit()))


def clean(sources, total_pages=None, figures=None):
    figures = figures or {}
    fixes, dropped, pages_done = Counter(), Counter(), []
    sections, found, stack, header, in_body = [], [], [], [], False

    def open_section(title, level, printed, pdf_page):
        nonlocal stack
        stack = [item for item in stack if item[0] < level]
        parent = stack[-1][2] if stack else None
        inherited = sections[int(parent[1:]) - 1]["doi_tuong"] if parent else None
        section = {"id": f"m{len(sections) + 1:03d}", "cha": parent, "cap": len(stack) + 1, "tieu_de": title,
                   "trang_in": printed, "trang_pdf": pdf_page, "doi_tuong": audience(title) or inherited, "so_doan": 0}
        sections.append(section)
        stack.append((level, title, section["id"]))

    def add(item, pdf_page):
        section = sections[-1]
        previous = found[-1] if found and found[-1]["muc"] == section["id"] else None
        if item["loai"] != "hinh" and continues(previous, item["noi_dung"], pdf_page):
            previous["noi_dung"] += " " + item["noi_dung"]
            previous["trang_pdf_cuoi"] = pdf_page
            fixes["đoạn bị cắt qua trang đã nối"] += 1
            return
        section["so_doan"] += 1
        found.append({"id": f"{section['id']}.{section['so_doan']}", "muc": section["id"], **item, "trang_pdf_cuoi": pdf_page})

    for path, first_page in sources:
        document = json.loads(Path(path).read_text(encoding="utf-8"))
        for offset, page in enumerate(document["children"]):
            pdf_page = first_page + offset
            pages_done.append(pdf_page)
            blocks = page.get("children") or []
            printed = next((int(text) for block in blocks if block["block_type"] == "PageHeader"
                            for text in [plain(block["html"], fixes)] if text.isdigit()), None)
            where = {"trang_in": printed, "trang_pdf": pdf_page}
            for block in blocks:
                kind = block["block_type"]
                if kind in SKIPPED_TYPES:
                    dropped["mục lục" if kind == "TableOfContents" else "số trang"] += 1
                    continue
                if kind in FIGURE_TYPES:
                    described = figures.get(block["id"])
                    if not in_body or not described or not sections:
                        dropped["hình ngoài nội dung" if not in_body else "hình chưa có mô tả"] += 1
                        continue
                    add({"loai": "hinh", **where, "tieu_de": described["tieu_de"], "noi_dung": described["mo_ta"],
                         **({"luu_y": described["luu_y"]} if described.get("luu_y") else {}),
                         "nguon_mo_ta": "Mô tả do AI đọc từ ảnh sơ đồ, cần đối chiếu bản gốc", "khoi_ocr": block["id"]}, pdf_page)
                    continue
                if kind == "SectionHeader":
                    # Tên phụ lục kèm "(Ban hành kèm theo Quyết định số …)" lặp ở mọi phụ lục, không phải nội dung.
                    title = re.sub(r"\s*\(Ban hành kèm theo [^)]*\)?$", "", plain(block["html"], fixes))
                    in_body = in_body or bool(BODY_START.match(title))
                    if not in_body:
                        header.append(block)
                        dropped["phần đầu văn bản"] += 1
                        continue
                    tag = re.search(r"<h(\d)", block["html"])
                    level = 0 if APPENDIX.match(title) else 1 if ROMAN.match(title) else sibling_level(title, stack)
                    if level is None:
                        level = max(2, int(tag.group(1)) if tag else 6)
                    open_section(title, level, printed, pdf_page)
                    continue
                if not in_body:
                    header.append(block)
                    dropped["phần đầu văn bản"] += 1
                    continue
                if not sections:
                    continue
                for text in paragraphs(block, fixes):
                    if not text:
                        continue
                    if ISSUED_WITH.fullmatch(text):
                        dropped["ghi chú ban hành kèm theo"] += 1
                        continue
                    heading = promoted(text, stack) if kind == "Text" else None
                    if heading:
                        fixes["tiêu đề mục bị đọc thành đoạn văn"] += 1
                        open_section(heading[0], heading[1], printed, pdf_page)
                        text = heading[2]
                    add({"loai": KINDS.get(kind, "van_ban"), **where, "noi_dung": text}, pdf_page)
    missing = sorted(set(range(1, total_pages + 1)) - set(pages_done)) if total_pages else []
    for item in found:
        if item["trang_pdf_cuoi"] == item["trang_pdf"]:
            del item["trang_pdf_cuoi"]
    return {
        "van_ban": metadata(header, fixes),
        "nguon_ocr": [Path(path).name for path, _ in sources],
        "thong_ke": {
            "so_trang_goc": total_pages, "so_trang_da_ocr": len(pages_done), "trang_pdf_chua_ocr": ranges(missing),
            "so_muc": len(sections), "so_doan": len(found),
            "so_hinh_da_mo_ta": sum(item["loai"] == "hinh" for item in found),
            "da_bo": dict(dropped), "sua_loi_ocr": {key: value for key, value in fixes.items() if value},
        },
        # Danh sách phẳng để dựng đồ thị: mỗi mục là một nút (cạnh tới mục "cha"), mỗi đoạn là một nút (cạnh tới "muc").
        "muc": sections,
        "doan": found,
    }


def ranges(numbers):
    """[11, 12, 13, 20] → "11-13, 20"."""
    groups = []
    for number in numbers:
        if groups and number == groups[-1][1] + 1:
            groups[-1][1] = number
        else:
            groups.append([number, number])
    return ", ".join(f"{low}-{high}" if low != high else str(low) for low, high in groups)


def source(text):
    path, _, start = text.partition("@")
    return path, int(start) if start else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output", type=Path)
    parser.add_argument("sources", nargs="+", type=source)
    parser.add_argument("--so-trang-goc", type=int, help="tổng số trang của văn bản gốc, để biết trang nào chưa OCR")
    parser.add_argument("--mo-ta-hinh", type=Path, help="JSON {mã khối Datalab: {tieu_de, mo_ta, luu_y}} mô tả các hình")
    args = parser.parse_args()
    figures = json.loads(args.mo_ta_hinh.read_text(encoding="utf-8")) if args.mo_ta_hinh else {}
    result = clean(args.sources, args.so_trang_goc, {key: value for key, value in figures.items() if not key.startswith("_")})
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"van_ban": result["van_ban"], **result["thong_ke"]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
