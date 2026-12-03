"""Đọc và chuẩn hóa tên trong bốn danh mục đã làm sạch; đồ thị tri thức dựng từ đây nằm ở kg.py.

Tên hoạt chất được so bằng tập "khóa" chuẩn hóa: bỏ dấu, đổi vài từ tiếng Anh sang cách viết Việt Nam,
bỏ đuôi "e" và phụ âm đôi của tên INN, bỏ phần tên muối (Atropin sulfat → atropin). Hai tên chỉ khớp khi
có chung một khóa; không dùng so khớp một phần.
"""
import json
import re
from dataclasses import dataclass, replace
from functools import lru_cache

from core.clinical_domains.pharmacy.knowledge_graph.base import RESOURCES_ROOT, normalize

DATASETS = RESOURCES_ROOT / "datasets"
ENGLISH = {
    "potassium": "kali", "sodium": "natri", "calcium": "calci", "magnesium": "magnesi", "chloride": "clorid",
    "sulfate": "sulfat", "sulphate": "sulfat", "phosphate": "phosphat", "carbonate": "carbonat", "citrate": "citrat",
    "gluconate": "gluconat", "acetate": "acetat", "hydrochloride": "hydroclorid", "bicarbonate": "bicarbonat",
}
SALTS = {
    "sulfat", "hydroclorid", "dihydroclorid", "clorid", "natri", "kali", "calci", "magnesi", "maleat", "citrat", "acetat",
    "phosphat", "tartrat", "besilat", "besylat", "mesilat", "mesylat", "succinat", "fumarat", "bromid", "hydrobromid",
    "butylbromid", "gluconat", "lactat", "carbonat", "bicarbonat", "nitrat", "propionat", "dipropionat", "valerat",
    "monohydrat", "trihydrat", "khan",
}
FACILITIES = {
    "hang_dac_biet_va_hang_I": "bệnh viện hạng đặc biệt và hạng I",
    "hang_II": "bệnh viện hạng II",
    "hang_III_va_hang_IV": "bệnh viện hạng III, IV",
    "tram_y_te_xa": "phòng khám đa khoa, trạm y tế xã",
}
# Đường dùng trong y lệnh → cột "đường dùng, dạng dùng" của TT 20/2022.
ROUTE_TOKENS = {
    "tinh mach": {"tiem", "tiem truyen"}, "duoi da": {"tiem"}, "tiem bap": {"tiem"}, "trong da": {"tiem"},
    "truyen": {"tiem truyen", "tiem"}, "tiem": {"tiem"}, "duong mieng": {"uong"}, "uong": {"uong"},
    "nho mat": {"nho mat"}, "dat am dao": {"dat am dao"}, "dat hau mon": {"dat hau mon", "dat"},
    "ngoai da": {"dung ngoai"}, "boi/thoa": {"dung ngoai"}, "boi": {"dung ngoai"}, "xit mui": {"xit mui"},
}


def plain(text):
    return normalize(re.sub(r"\(\*\)|\*", " ", str(text))).strip(" .,;")


@lru_cache(maxsize=8192)
def keys(text):
    """Khóa so khớp của một tên hoạt chất (một thành phần, không có dấu +)."""
    words = [ENGLISH.get(word, word) for word in plain(text).split()]
    # Bỏ phần tên muối, trừ khi phần còn lại chỉ là một ion (natri clorid, kali clorid giữ nguyên).
    base = list(words)
    while len(base) > 1 and base[-1] in SALTS and not (len(base) == 2 and base[0] in SALTS):
        base.pop()
    # Tiền tố hóa học "N-", "L-": TT 20/2022 ghi "N-acetylcystein" cho dạng uống, "Acetylcystein" cho dạng tiêm.
    bare = [re.sub(r"^[nl]-", "", word) for word in base]
    found = set()
    for value in (words, base, bare):
        joined = " ".join(value)
        trimmed = " ".join(word[:-1] if len(word) >= 6 and word.endswith("e") else word for word in value)
        found |= {joined, trimmed, re.sub(r"([a-z])\1", r"\1", trimmed)}
    return frozenset(item for item in found if item)


def load(name):
    return json.loads((DATASETS / name).read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def synonyms():
    groups = [keys(item["ten_trong_danh_muc"]) | keys(item["ten_khac"]) for item in load("Danh_muc_CTT.json")["ten_khac_hoat_chat"]]
    return [group for group in groups if group]


def identity(names):
    """Tập khóa của một thuốc gồm mọi tên hoạt chất của nó, mở rộng theo tên khác trong QĐ 5948."""
    found = set()
    for name in names:
        for part in re.split(r"\s*\+\s*", name or ""):
            inner = re.findall(r"\(([^()]*)\)", part)
            for value in [re.sub(r"\([^()]*\)", " ", part), *inner]:
                found |= keys(value)
    for group in synonyms():
        if found & group:
            found |= group
    return frozenset(found)


# ---------- Tương tác (QĐ 5948) ----------

@dataclass(frozen=True)
class Side:
    """Một vế tương tác: thuốc phải chứa mọi thành phần trong parts; route là điều kiện đường dùng/dạng dùng.

    origin là cụm chữ gốc trong văn bản sinh ra vế này (dùng để biết hoạt chất có được in đậm không).
    """
    text: str
    parts: tuple
    route: str = ""
    origin: str = ""


def route_fit(note, routes):
    """True: đúng đường dùng; False: chắc chắn khác; None: chưa xác định được (thiếu đường dùng hoặc có điều kiện dạng bào chế)."""
    text = normalize(note)
    oral = any(route in ("duong mieng", "uong") for route in routes)
    intravenous = any("tinh mach" in route or route == "truyen" for route in routes)
    if not routes:
        return None
    # So nguyên từ: "duong" (đường) cũng chứa chuỗi "uong".
    if re.search(r"\buong\b", text):
        fit = oral
    elif "tinh mach" in text:
        fit = intravenous
    else:
        return None
    if not fit:
        return False
    return None if re.search(r"\bdang\b|giai phong|\bvien\b", text) else True


def parse_side(text):
    text = " ".join(text.split()).strip(" .,;")
    note = re.search(r"\(([^()]*)\)\s*$", text)
    base, route, culprit = text, "", None
    if note:
        inner, base = note.group(1).strip(), text[:note.start()].strip()
        parts = re.split(r"\s*/\s*", base.partition("+/-")[0])
        if re.search(r"đường|dạng|sử dụng", inner, re.IGNORECASE):
            route = inner
        elif "/" in base and any(keys(inner) & keys(part) for part in parts):
            # "Lopinavir/ritonavir (ritonavir)": chỉ thành phần trong ngoặc gây tương tác.
            culprit = inner
    components = [culprit] if culprit else [part for part in re.split(r"\s*/\s*", base.partition("+/-")[0]) if part.strip()]
    return Side(text, tuple(components), route)


GROUP_WORDS = re.compile(r"thuốc|dẫn chất|kháng sinh|alcaloid|IMAO|SSRI|dung dịch", re.IGNORECASE)
FOOTNOTES = {
    1: r"NSAID|chống viêm không có cấu trúc steroid", 2: r"ức chế enzym chuyển", 3: r"đối kháng thụ thể AT1",
    5: r"tránh thai", 6: r"prote[t]?ase điều trị HIV", 7: r"cản quang iod",
}


@lru_cache(maxsize=1)
def footnote_members():
    notes = {item["so"]: item["noi_dung"] for item in load("Danh_muc_CTT.json")["chu_thich_bang_3_2"]}
    return {number: [member.strip() for member in notes[number].split(":", 1)[1].split(",")] for number in FOOTNOTES}


def member_tokens(text):
    """(cụm gốc, tên đã bỏ nhãn, có nằm trong danh sách) cho mỗi mục liệt kê trong mô tả nhóm.

    Danh sách là phần trong ngoặc hoặc sau dấu hai chấm; phần còn lại là nhãn nhóm hoặc tên tách bằng dấu phẩy.
    """
    chunks = [(chunk, True) for chunk in re.findall(r"\(([^()]*)\)", text)]
    chunks += [(segment.split(".")[0], True) for segment in text.split(":")[1:]]
    chunks.append((re.sub(r"\([^()]*\)", " ", text.split(":")[0]), False))
    for chunk, listed in chunks:
        for raw in chunk.split(","):
            words = raw.split()
            # "sumatriptan Opioid" → "sumatriptan": tên thành viên viết thường, nhãn nhóm viết hoa.
            cut = next((index for index, word in enumerate(words) if index and word[0].isupper()), len(words))
            yield raw.strip(), " ".join(words[:cut]).strip(" .;…"), listed


def parse_group(text):
    """Một vế ở Bảng 3.2: danh sách vế con, khớp khi bất kỳ vế con nào khớp."""
    text = " ".join(text.split())
    if not GROUP_WORDS.search(text):
        return [replace(parse_side(part), origin=part.strip()) for part in text.split(",") if part.strip()]
    outside = re.sub(r"\([^()]*\)", " ", text)
    route = next(iter(re.findall(r"sử dụng đường (?:uống|tĩnh mạch)", outside)), "")
    tokens = list(member_tokens(text))
    listed = any(inside and name[:1].islower() for _, name, inside in tokens)
    sides, expanded = [], {}
    for raw, name, inside in tokens:
        notes = [number for number, pattern in FOOTNOTES.items() if re.search(pattern, raw, re.IGNORECASE)]
        if notes:
            # Nhãn nhóm chỉ mở rộng theo chú thích khi văn bản không tự liệt kê thành viên.
            if inside or not listed:
                expanded.update({number: raw for number in notes})
        elif name[:1].islower() and not GROUP_WORDS.search(name):
            sides.append(replace(parse_side(name), origin=raw))
    sides += [replace(parse_side(member), origin=origin) for number, origin in sorted(expanded.items()) for member in footnote_members()[number]]
    return [replace(side, route=side.route or route) for side in sides]


def bold_segments(text):
    return [normalize(segment) for segment in re.findall(r"\*\*(.+?)\*\*", text or "", re.DOTALL)]


@dataclass(frozen=True)
class Rule:
    table: str
    stt: int
    left: tuple
    right: tuple
    row: dict
    page: int


@lru_cache(maxsize=1)
def interaction_rules():
    data = load("Danh_muc_CTT.json")
    rows = data["danh_muc"]
    rules = [Rule("3.1", row["stt"], (parse_side(row["thuoc_1"]),), (parse_side(row["thuoc_2"]),), row, row["trang"]) for row in rows if row["bang"] == "3.1"]
    qt = next(row for row in rows if row["bang"] == "3.2" and row["stt"] == 13)
    rules += [Rule("3.2", row["stt"], tuple(parse_group(row["thuoc_1"])), tuple(parse_group(row["thuoc_2"])), row, row["trang"]) for row in rows if row["bang"] == "3.2" and row is not qt]
    # Chú thích 4 của Bảng 3.2: mỗi thuốc ở cột 1 chống chỉ định với từng thuốc ở cột 2 (cặp kéo dài QT).
    rules += [Rule("QT", qt["stt"], (parse_side(item["thuoc_1"]),), tuple(parse_side(name) for name in item["thuoc_2"]), qt, item["trang"]) for item in data["cap_thuoc_keo_dai_QT"]]
    return rules
