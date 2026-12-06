"""Lọc bản OCR (JSON của Datalab) của các hướng dẫn trong Danh_muc_huong_dan.json thành toàn văn sạch, cùng dạng QĐ 2760.

    python -m scripts.pharmacy_kg.clean_guidelines <thư mục OCR> [--chi qd1514_2020 ...] [--mo-ta-hinh scripts/pharmacy_kg/huong_dan_mo_ta_hinh.json]

Mỗi văn bản được tách thành bài theo danh mục (tên bài, trang in theo mục lục). Bài "khong_nap" (bị bãi bỏ hoặc đã có văn bản
mới hơn) không được ghi ra. Trong bài, tiêu đề thành mục; cấp mục theo kiểu đánh số (I., 1., 1.1., A., a), (1), không số)
vì cấp tiêu đề của OCR không đều. Bỏ phần không phải nội dung chuyên môn (quyết định, ban biên soạn, mục lục, chữ viết tắt,
tài liệu tham khảo, số trang, dòng địa chỉ web đầu trang), đoạn lặp trong cùng mục và đoạn trùng nguyên văn với văn bản
mới hơn. Sửa đổi của văn bản khác (QĐ 1353 sửa QĐ 5481) được thay vào đúng đoạn, kèm nguồn sửa đổi.

Kết quả: data/pharmacist/kg/datasets/huong_dan/HD_<mã>.json gồm van_ban, thong_ke, bai, muc, doan (mỗi bản ghi một dòng).
"""
import argparse
import difflib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

from scripts.pharmacy_kg.clean_ocr import FIGURE_TYPES, KINDS, continues, metadata, paragraphs, plain

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "data" / "pharmacist" / "kg" / "datasets" / "huong_dan"
CATALOG = OUTPUT / "Danh_muc_huong_dan.json"
SKIPPED_TYPES = {"PageHeader", "PageFooter", "TableOfContents"}
# Mục không phải nội dung chuyên môn: bỏ cả mục và các mục con không đánh số của nó.
NON_CLINICAL = re.compile(r"^(tai lieu tham khao|(bang )?danh muc( cac)? (tu|chu|ky hieu)|(cac )?(tu|chu) viet tat|bang (cac )?chu viet tat|"
                          r"muc luc|danh muc (cac )?(bang|hinh|so do|bieu do)|(danh sach )?ban (bien soan|tham dinh|thu ky)|loi (gioi thieu|noi dau)|"
                          r"chi dao bien soan|chu bien|dong chu bien|thu ky|tham gia bien soan|thanh vien|cac thuat ngu)")
APPENDIX = re.compile(r"^phu luc\b")
WEB = re.compile(r"^(https?://)?(www\.)?[\w.-]+\.(com|vn|org|net)/?\S*$", re.I)
AUDIENCES = (("so_sinh", r"sơ sinh"), ("pnct", r"phụ nữ có thai|thai kỳ|thai nghén|mang thai|PNCT"),
             ("thieu_nien", r"vị thành niên|thiếu niên"), ("tre_em", r"trẻ em|bệnh nhi|ở trẻ|TRẺ EM"),
             ("nguoi_lon", r"người lớn|người trưởng thành"))
AUDIENCE_NAMES = {"tre_em": "trẻ em", "so_sinh": "trẻ sơ sinh", "thieu_nien": "trẻ vị thành niên", "nguoi_lon": "người lớn",
                  "pnct": "phụ nữ có thai"}


def fold(text):
    """Chữ thường không dấu, chỉ chữ và số: so tên bài trong mục lục với tiêu đề trong thân văn bản."""
    text = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    text = "".join(char for char in text if unicodedata.category(char) != "Mn").lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text).split())


def bare(text):
    """Tên bài không kèm số bài, số chương, chữ "hướng dẫn chẩn đoán và điều trị"."""
    text = fold(text)
    text = re.sub(r"^(bai|chuong|phan)\s+[0-9ivx]+\s*", "", text)
    text = re.sub(r"^([0-9]+|[ivx]+)\s+", "", text)
    return re.sub(r"^huong dan (chan doan )?(va )?(dieu tri|xu tri)?\s*", "", text).strip()


ROMAN_VALUES = {"i": 1, "v": 5, "x": 10, "l": 50}


def marker(text):
    """Số bài/chương ghi ở đầu tên ("Bài 12.", "CHƯƠNG IV", "15."): (loại, số) hoặc None."""
    found = re.match(r"^(bai|chuong|phan|phu luc)\s+([0-9]+|[ivxl]+)(?![a-z])|^([0-9]+)\s", fold(text))
    if not found:
        return None
    value = found.group(2) or found.group(3)
    if not value.isdigit():
        numbers = [ROMAN_VALUES[char] for char in value]
        value = sum(-n if index + 1 < len(numbers) and n < numbers[index + 1] else n for index, n in enumerate(numbers))
    return found.group(1) or "so", int(value)


def similarity(title, heading):
    """Độ giống của tên bài với tiêu đề; cùng loại số mà khác số (Chương 2 với Chương 4) là không khớp."""
    a, b = bare(title), bare(heading)
    if not a or not b:
        return 0.0
    first, second = marker(title), marker(heading)
    if first and second and first[0] == second[0] and first[1] != second[1]:
        return 0.0
    bonus = 0.25 if first and second and first == second else 0.0
    if len(a) >= 6 and len(b) >= 6 and (a in b or b in a):
        return min(1.0, (0.95 if min(len(a), len(b)) / max(len(a), len(b)) > 0.4 else 0.7) + bonus)
    return min(1.0, difflib.SequenceMatcher(None, a, b).ratio() + bonus)


def style(title):
    """Kiểu đánh số của tiêu đề, để xếp cấp mục: mục cùng kiểu là anh em, kiểu mới là mục con."""
    if APPENDIX.match(fold(title)):
        return "PL"
    for name, pattern in (("R", r"^[IVXL]+\s*[.):]\s"), ("A", r"^[A-H]\s*[.):]\s"), ("a", r"^[a-zđ]\s*[.):]\s"), ("P", r"^\(\d+\)"),
                          ("B", r"^[-+•▪*]\s")):
        if re.match(pattern, title):
            return name
    found = re.match(r"^(\d+(?:\.\d+)*)\.?\s", title)
    return f"N{found.group(1).count('.') + 1}" if found else "U"


def audience(title):
    return next((key for key, pattern in AUDIENCES if re.search(pattern, title, re.I)), None)


def ocr_file(folder, prefix):
    found = [path for path in sorted(Path(folder).glob(f"datalab-convert-{prefix}*.json")) if "(1)" not in path.name]
    if len(found) != 1:
        raise SystemExit(f"Không tìm thấy đúng một file OCR cho {prefix}: {[path.name for path in found]}")
    return found[0]


def flatten(document):
    """Khối theo thứ tự đọc, kèm trang PDF (đánh từ 1) và trang in của trang đó (số ở đầu hoặc cuối trang)."""
    blocks, printed = [], {}
    for offset, page in enumerate(document["children"]):
        for block in page.get("children") or []:
            if block["block_type"] in ("PageHeader", "PageFooter"):
                text = plain(block["html"], Counter())
                if re.fullmatch(r"\d{1,4}", text):
                    printed.setdefault(offset + 1, int(text))
            blocks.append((offset + 1, block))
    return blocks, printed


def pdf_page_of(number, printed, pages):
    """Trang PDF của một số trang in: khớp trực tiếp, không thì suy từ độ lệch của trang có số gần nhất."""
    exact = [pdf for pdf, value in printed.items() if value == number]
    if exact:
        return min(exact)
    if not printed:
        return number
    nearest = min(printed, key=lambda pdf: abs(printed[pdf] - number))
    return max(1, min(pages, nearest + number - printed[nearest]))


def best_heading(chapter, blocks, after, low, high):
    """(điểm, chỉ số khối, số khối của tiêu đề) giống tên bài nhất trong khoảng trang PDF [low, high]."""
    best = (0.0, None, 1)
    for index in range(after + 1, len(blocks)):
        page, block = blocks[index]
        if page > high:
            break
        if page < low or block["block_type"] not in ("SectionHeader", "Text"):
            continue
        text = plain(block["html"], Counter())
        if block["block_type"] == "Text" and len(text) > 160:
            continue
        candidates = [(text, 1)]
        if index + 1 < len(blocks) and blocks[index + 1][1]["block_type"] == "SectionHeader":
            candidates.append((text + " " + plain(blocks[index + 1][1]["html"], Counter()), 2))
        for candidate, size in candidates:
            score = similarity(chapter["tieu_de"], candidate) - (0.05 if block["block_type"] == "Text" else 0)
            if score > best[0] + 0.02:
                best = (score, index, size)
    return best


def locate(chapters, blocks, printed, pages):
    """Chỉ số khối bắt đầu của từng bài: tiêu đề giống tên bài nhất quanh trang mục lục ghi (mục lục có khi lệch vài trang,
    nên không khớp thì dò rộng hơn về sau), đi lần lượt về sau."""
    starts, after = [], -1
    for chapter in chapters:
        target = chapter["trang"] if chapter["kieu_trang"] == "pdf" else pdf_page_of(chapter["trang"], printed, pages)
        best = best_heading(chapter, blocks, after, target - 2, target + 3)
        if best[0] < 0.75:
            wider = best_heading(chapter, blocks, after, target - 3, target + 12)
            best = wider if wider[0] > best[0] + 0.1 else best
        if best[1] is None or best[0] < 0.55:
            # Không khớp tên: lấy tiêu đề đầu tiên ở trang mục lục ghi, đánh dấu để kiểm tra.
            index = next((i for i in range(after + 1, len(blocks)) if blocks[i][0] >= target and blocks[i][1]["block_type"] == "SectionHeader"), None)
            starts.append((index, 1, "theo_trang", best[0]))
        else:
            starts.append((best[1], best[2], "theo_ten", round(best[0], 2)))
        after = starts[-1][0] if starts[-1][0] is not None else after
    return starts


def clean_document(entry, folder, figures):
    path = ocr_file(folder, entry["file_ocr"])
    document = json.loads(path.read_text(encoding="utf-8"))
    blocks, printed = flatten(document)
    pages = len(document["children"])
    chapters = entry["bai"]
    starts = locate(chapters, blocks, printed, pages)
    prefix = entry["ma"]
    fixes, dropped = Counter(), Counter()
    sections, found, header, chapter_rows = [], [], [], []
    seen_in_section = set()
    amendments = list(entry.get("sua_doi", []))

    begin = {start[0]: order for order, start in enumerate(starts) if start[0] is not None}
    state = {"chapter": None, "stack": [], "root": None, "skip": False}

    def open_section(title, parent, level, page, inherited):
        section = {"id": f"m{len(sections) + 1:04d}", "cha": parent, "cap": level, "tieu_de": title,
                   "trang_in": printed.get(page), "trang_pdf": page, "doi_tuong": audience(title) or inherited,
                   "so_doan": 0, "bai": state["chapter"]["ma"]}
        sections.append(section)
        return section

    def add(item, page):
        section = sections[-1]
        previous = found[-1] if found and found[-1]["muc"] == section["id"] else None
        key = (section["id"], item["noi_dung"])
        if item["loai"] != "hinh" and key in seen_in_section:
            dropped["đoạn lặp trong cùng mục"] += 1
            return
        seen_in_section.add(key)
        if item["loai"] != "hinh" and continues(previous, item["noi_dung"], page):
            previous["noi_dung"] += " " + item["noi_dung"]
            previous["trang_pdf_cuoi"] = page
            fixes["đoạn bị cắt qua trang đã nối"] += 1
            return
        for change in amendments:
            if item["noi_dung"].startswith(change["tim"]):
                item = {**item, "noi_dung": change["thay"], "sua_doi": change["nguon"], "ban_goc": item["noi_dung"]}
                change["da_ap_dung"] = True
        section["so_doan"] += 1
        found.append({"id": f"{section['id']}.{section['so_doan']}", "muc": section["id"], **item, "trang_pdf_cuoi": page})

    skip_blocks, replaced_until = 0, None
    for index, (page, block) in enumerate(blocks):
        kind = block["block_type"]
        if replaced_until:
            # Sơ đồ bị OCR cắt thành chữ vụn: các khối đã được thay bằng mô tả hình.
            dropped["khối sơ đồ thay bằng mô tả"] += 1
            replaced_until = None if block["id"] == replaced_until else replaced_until
            continue
        if index in begin:
            order = begin[index]
            chapter = chapters[order]
            state.update(chapter=chapter, stack=[], skip=False)
            row = {key: chapter.get(key) for key in ("ma", "tieu_de", "chuong", "icd10", "doi_tuong", "trang_thai", "ghi_chu", "xem")}
            row.update(trang_in=printed.get(page), trang_pdf=page, khop=starts[order][2], muc=None)
            chapter_rows.append({key: value for key, value in row.items() if value is not None or key in ("muc",)})
            skip_blocks = starts[order][1]
            if chapter["trang_thai"] == "khong_nap":
                state["root"] = None
                dropped["bài không nạp (khối)"] += 1
                continue
            inherited = chapter.get("doi_tuong") or entry.get("doi_tuong")
            root = open_section(chapter["tieu_de"], None, 1, page, inherited)
            root["doi_tuong"] = inherited or audience(chapter["tieu_de"])
            state["root"] = root
            chapter_rows[-1]["muc"] = root["id"]
            skip_blocks -= 1
            continue
        if skip_blocks > 0:
            skip_blocks -= 1
            continue
        if state["chapter"] is None:
            header.append(block)
            dropped["phần đầu văn bản"] += 1
            continue
        if state["root"] is None:
            dropped["bài không nạp (khối)"] += 1
            continue
        if kind in SKIPPED_TYPES:
            dropped["mục lục" if kind == "TableOfContents" else "số trang, đầu trang"] += 1
            continue
        described = figures.get(f"{prefix}|{block['id']}")
        if described and described.get("thay_den"):
            add({"loai": "hinh", "trang_in": printed.get(page), "trang_pdf": page, "tieu_de": described["tieu_de"], "noi_dung": described["mo_ta"],
                 "nguon_mo_ta": described["nguon_mo_ta"], "khoi_ocr": block["id"]}, page)
            dropped["khối sơ đồ thay bằng mô tả"] += 1
            replaced_until = described["thay_den"] if described["thay_den"] != block["id"] else None
            continue
        if kind == "SectionHeader":
            title = re.sub(r"\s*\(Ban hành kèm theo [^)]*\)?$", "", plain(block["html"], fixes))
            if not title or WEB.match(title):
                dropped["số trang, đầu trang"] += 1
                continue
            shape = style(title)
            if NON_CLINICAL.match(fold(title)):
                state["skip"] = True
                dropped["mục không phải chuyên môn"] += 1
                continue
            if state["skip"] and shape in ("U", "B"):
                dropped["mục không phải chuyên môn"] += 1
                continue
            state["skip"] = False
            stack = state["stack"]
            shapes = [item[0] for item in stack]
            if shape in shapes:
                del stack[shapes.index(shape):]
            parent = stack[-1][1] if stack else state["root"]
            inherited = parent["doi_tuong"]
            section = open_section(title, parent["id"], len(stack) + 2, page, inherited)
            stack.append((shape, section))
            continue
        if state["skip"]:
            dropped["mục không phải chuyên môn"] += 1
            continue
        if kind in FIGURE_TYPES:
            if not described:
                dropped["hình chưa có mô tả" if kind == "Figure" else "ảnh, logo, con dấu"] += 1
                continue
            add({"loai": "hinh", "trang_in": printed.get(page), "trang_pdf": page, "tieu_de": described["tieu_de"],
                 "noi_dung": described["mo_ta"], **({"luu_y": described["luu_y"]} if described.get("luu_y") else {}),
                 "nguon_mo_ta": described["nguon_mo_ta"], "khoi_ocr": block["id"]}, page)
            continue
        for text in paragraphs(block, fixes):
            if not text or WEB.match(text) or re.fullmatch(r"\d{1,4}", text):
                dropped["số trang, đầu trang"] += 1
                continue
            if re.fullmatch(r"\(?Ban hành kèm theo [^)]*\)?\.?", text):
                dropped["ghi chú ban hành kèm theo"] += 1
                continue
            add({"loai": KINDS.get(kind, "van_ban"), "trang_in": printed.get(page), "trang_pdf": page, "noi_dung": text}, page)
    for item in found:
        if item["trang_pdf_cuoi"] == item["trang_pdf"]:
            del item["trang_pdf_cuoi"]
    extracted = metadata(header, fixes)
    if entry.get("file_quyet_dinh"):
        decision = json.loads(ocr_file(folder, entry["file_quyet_dinh"]).read_text(encoding="utf-8"))
        extracted = {key: value or extracted.get(key) for key, value in metadata([b for p in decision["children"] for b in p.get("children") or []], fixes).items()}
    missing = [change["tim"] for change in amendments if not change.get("da_ap_dung")]
    if missing:
        raise SystemExit(f"{prefix}: không tìm thấy đoạn cần sửa đổi: {missing}")
    info = {"so_hieu": entry["so_hieu"], "ngay_ban_hanh": entry["ngay_ban_hanh"], "ten": entry["ten"], "chuyen_khoa": entry["chuyen_khoa"],
            "thay_the": extracted.get("thay_the"), "hieu_luc": extracted.get("hieu_luc"),
            "sua_doi_boi": [change["nguon"] for change in entry.get("sua_doi", [])]}
    return {
        "van_ban": info,
        "nguon_ocr": [path.name],
        "thong_ke": {"so_trang_goc": pages, "so_bai": len(chapters), "so_bai_nap": sum(row["trang_thai"] != "khong_nap" for row in chapter_rows),
                     "so_muc": len(sections), "so_doan": len(found), "so_hinh_da_mo_ta": sum(item["loai"] == "hinh" for item in found),
                     "bai_khop_theo_trang": [row["ma"] for row in chapter_rows if row["khop"] == "theo_trang"],
                     "bai_khong_tim_thay": [chapter["ma"] for chapter, start in zip(chapters, starts) if start[0] is None],
                     "da_bo": dict(dropped), "sua_loi_ocr": {key: value for key, value in fixes.items() if value}},
        "bai": chapter_rows, "muc": sections, "doan": found,
    }


def drop_duplicates(results, catalog):
    """Đoạn dài trùng nguyên văn giữa hai văn bản: giữ ở văn bản ban hành sau, bỏ ở văn bản cũ và ghi nơi còn giữ."""
    issued = {entry["ma"]: tuple(reversed([int(part) for part in entry["ngay_ban_hanh"].split("/")])) for entry in catalog["van_ban"]}
    owner = {}
    for code in sorted(results, key=lambda code: issued[code], reverse=True):
        kept = []
        for item in results[code]["doan"]:
            key = fold(item["noi_dung"])
            if item["loai"] != "hinh" and len(key.split()) >= 20 and key in owner and owner[key][0] != code:
                results[code]["thong_ke"]["da_bo"]["đoạn trùng văn bản mới hơn"] = results[code]["thong_ke"]["da_bo"].get("đoạn trùng văn bản mới hơn", 0) + 1
                continue
            owner.setdefault(key, (code, item["id"]))
            kept.append(item)
        results[code]["doan"] = kept
        results[code]["thong_ke"]["so_doan"] = len(kept)
        counts = Counter(item["muc"] for item in kept)
        for section in results[code]["muc"]:
            section["so_doan"] = counts[section["id"]]


def reanchor(code, result):
    """Mã đoạn đánh theo vị trí nên đổi khi toàn văn được tạo lại: gắn lại "doan" của Du_kien_<mã>.json theo câu trích.

    Câu trích có ở đúng một đoạn thì đổi mã; không thấy hoặc thấy ở nhiều đoạn thì giữ nguyên và báo (dựng đồ thị sẽ báo lỗi
    câu trích cho tới khi sửa tay). Trả (số mã đã đổi, danh sách câu không gắn được)."""
    path = OUTPUT / f"Du_kien_{code}.json"
    if not path.exists():
        return 0, []
    text = path.read_text(encoding="utf-8")
    facts = json.loads(text)
    squash = lambda value: " ".join(value.split())
    current = {item["id"]: squash(item["noi_dung"]) for item in result["doan"]}
    mapping, lost = {}, []
    for item in facts["du_kien"]:
        quote = squash(item["trich"])
        if quote in current.get(item["doan"], ""):
            mapping.setdefault(item["doan"], item["doan"])
            continue
        found = [key for key, value in current.items() if quote in value]
        if len(found) == 1 and mapping.get(item["doan"], found[0]) == found[0]:
            mapping[item["doan"]] = found[0]
        else:
            lost.append(f"{item['doan']}: {item['trich'][:60]}")
    moved = {old: new for old, new in mapping.items() if old != new}
    if moved:
        # Thay mọi mã cũ cùng lúc để mã mới trùng một mã cũ khác không bị đổi lần hai.
        text = re.sub(r'"doan": "([^"]+)"', lambda part: f'"doan": "{moved.get(part.group(1), part.group(1))}"', text)
        path.write_text(text, encoding="utf-8")
    return len(moved), lost


def write(path, result):
    """JSON mỗi bản ghi một dòng: đọc được, so khác biệt được, nhỏ hơn thụt lề đầy đủ."""
    lines = ["{"]
    for key in ("van_ban", "nguon_ocr", "thong_ke"):
        lines.append(f' "{key}": {json.dumps(result[key], ensure_ascii=False)},')
    for key in ("bai", "muc", "doan"):
        rows = result[key]
        lines.append(f' "{key}": [')
        lines += ["  " + json.dumps(row, ensure_ascii=False) + ("," if order < len(rows) - 1 else "") for order, row in enumerate(rows)]
        lines.append(" ]" + ("," if key != "doan" else ""))
    lines.append("}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, help="thư mục chứa các file datalab-convert-*.json")
    parser.add_argument("--chi", nargs="*", help="chỉ lọc các văn bản có mã này")
    parser.add_argument("--mo-ta-hinh", type=Path, default=Path(__file__).with_name("huong_dan_mo_ta_hinh.json"))
    args = parser.parse_args()
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    figures = json.loads(args.mo_ta_hinh.read_text(encoding="utf-8")) if args.mo_ta_hinh.exists() else {}
    figures = {key: value for key, value in figures.items() if not key.startswith("_")}
    entries = [entry for entry in catalog["van_ban"] if not args.chi or entry["ma"] in args.chi]
    results = {entry["ma"]: clean_document(entry, args.folder, figures) for entry in entries}
    if not args.chi:
        drop_duplicates(results, catalog)
    for code, result in results.items():
        write(OUTPUT / f"HD_{code}.json", result)
        moved, lost = reanchor(code, result)
        if moved or lost:
            print(f"{code}: gắn lại {moved} mã đoạn của dữ kiện" + (f"; KHÔNG GẮN ĐƯỢC: {lost}" if lost else ""))
        stats = result["thong_ke"]
        print(f"{code}: {stats['so_bai_nap']}/{stats['so_bai']} bài, {stats['so_muc']} mục, {stats['so_doan']} đoạn, {stats['so_hinh_da_mo_ta']} hình"
              + (f" | khớp theo trang: {stats['bai_khop_theo_trang']}" if stats["bai_khop_theo_trang"] else "")
              + (f" | KHÔNG THẤY: {stats['bai_khong_tim_thay']}" if stats["bai_khong_tim_thay"] else ""))


if __name__ == "__main__":
    main()
