"""Thư viện hướng dẫn chẩn đoán, điều trị của Bộ Y tế (data/pharmacist/kg/datasets/huong_dan) và chỉ mục tìm đoạn hướng dẫn.

Danh_muc_huong_dan.json liệt kê 29 văn bản, tách thành bài, mỗi bài có mã ICD-10, đối tượng và trạng thái nạp (bài bị bãi bỏ
hoặc đã có văn bản mới hơn thì không nạp, ghi bài thay thế). Toàn văn đã lọc của từng văn bản ở HD_<mã>.json do
scripts/pharmacy_kg/clean_guidelines.py tạo, cùng dạng toàn văn QĐ 2760.

Khoảng 65.000 đoạn toàn văn không nạp vào đồ thị trong RAM (vượt giới hạn bộ nhớ của dịch vụ) mà vào một file SQLite FTS5 trên
đĩa, dựng một lần khi dùng lần đầu, đặt ở thư mục tạm; tên file mang dấu vân tay của dữ liệu nên dữ liệu đổi thì tự dựng lại.
Chỉ mục gồm cả toàn văn QĐ 2760, để một lần tìm xếp hạng chung mọi hướng dẫn. Đồ thị chỉ giữ văn bản, bài, mã ICD và quan hệ
thay thế (kg.load_library).

Tìm đoạn: mỗi đoạn chia khúc khoảng CHUNK từ, mỗi khúc mang tên mục, các mục cha và câu dẫn cấp trên ("+ (1) Nhẹ: …" đi cùng
"* Phân độ tổn thương gan…"); từ được bỏ dấu và thêm từ ghép hai từ liền nhau. Khúc xếp theo BM25 của SQLite; điểm của đoạn là
điểm khúc tốt nhất, giữ các đoạn đạt ít nhất nửa điểm đoạn đầu.
"""
import hashlib
import json
import math
import os
import re
import sqlite3
import tempfile
import threading
from functools import lru_cache
from pathlib import Path

from core.clinical_domains.pharmacy.knowledge_graph.base import RESOURCES_ROOT, normalize

DATASETS = RESOURCES_ROOT / "datasets"
LIBRARY_ROOT = DATASETS / "huong_dan"
CATALOG_PATH = LIBRARY_ROOT / "Danh_muc_huong_dan.json"
# Toàn văn đã nạp vào đồ thị (kg.GUIDELINES) cũng vào chỉ mục: (file, mã văn bản, tên văn bản trong nguồn trích).
GRAPH_TEXTS = (("HD_SXH_Dengue_QD2760.json", "qd2760", "QĐ 2760/QĐ-BYT"),)
INDEX_VERSION = "2"
CHUNK = 40
# Cấp gạch đầu dòng trong văn bản Bộ Y tế: "-" rồi "+" rồi "•"; đoạn không gạch đầu dòng là câu dẫn (cấp 0).
BULLETS = {"-": 1, "+": 2, "•": 3}
AUDIENCES = {"tre_em": "trẻ em", "so_sinh": "trẻ sơ sinh", "thieu_nien": "trẻ vị thành niên", "nguoi_lon": "người lớn", "pnct": "phụ nữ có thai"}
STATUS = {"nap": "đang dùng", "nap_luu_y": "đang dùng, có lưu ý", "khong_nap": "không dùng"}
_lock = threading.Lock()
_local = threading.local()


def words_of(text):
    """Từ không dấu, thêm từ ghép của hai từ liền nhau để "N Acetyl Cystein" khớp "acetylcystein", "Natri clorid" khớp "natriclorid"."""
    words = re.findall(r"[a-z0-9]+", normalize(text))
    return words + [first + second for first, second in zip(words, words[1:]) if not (first.isdigit() or second.isdigit())]


@lru_cache(maxsize=1)
def catalog():
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def documents():
    return {entry["ma"]: entry for entry in catalog()["van_ban"]}


def year(entry):
    return entry["ngay_ban_hanh"][-4:]


def document_name(entry):
    """Tên ngắn trong nguồn trích: "QĐ 1514/QĐ-BYT (2020)" (năm phân biệt hai QĐ 3312 của 2015 và 2024)."""
    return f"QĐ {entry['so_hieu']} ({year(entry)})"


def text_path(code):
    return LIBRARY_ROOT / f"HD_{code}.json"


@lru_cache(maxsize=1)
def chapters():
    """Mọi bài trong danh mục: {mã bài: thông tin}, mã bài là "<mã văn bản>:<bài>"; bài đã nạp có trang và mục gốc."""
    found = {}
    for code, entry in documents().items():
        placed = {row["ma"]: row for row in json.loads(text_path(code).read_text(encoding="utf-8"))["bai"]} if text_path(code).exists() else {}
        for item in entry["bai"]:
            row = placed.get(item["ma"], {})
            found[f"{code}:{item['ma']}"] = {**item, "van_ban": code, "trang_in": row.get("trang_in"), "trang_pdf": row.get("trang_pdf"), "muc": row.get("muc")}
    return found


def passage_source(name, item, appendix=None):
    """Nguồn trích một đoạn: "QĐ 2760/QĐ-BYT, trang 11 (PDF tr.12)"; phụ lục đánh lại trang nên ghi tên phụ lục."""
    where = appendix or (f"trang {item['trang_in']}" if item.get("trang_in") else None)
    return f"{name}, " + (f"{where} (PDF tr.{item['trang_pdf']})" if where else f"PDF tr.{item['trang_pdf']}")


def appendix_of(sections, section):
    while section:
        found = re.match(r"PH[ỤU] L[ỤU]C\s*([\d.]+)", sections[section]["tieu_de"])
        if found:
            return f"Phụ lục {found.group(1).rstrip('.')}"
        section = sections[section]["cha"]
    return None


def rows_of(path, prefix, name, chapter_titles=None):
    """Bản ghi đoạn và khúc từ một file toàn văn: (đoạn, [chuỗi từ của từng khúc])."""
    data = json.loads(path.read_text(encoding="utf-8"))
    sections = {item["id"]: item for item in data["muc"]}
    outline = {}

    def trail(section):
        names = []
        while section:
            names.append(sections[section]["tieu_de"])
            section = sections[section]["cha"]
        return list(reversed(names))

    for item in data["doan"]:
        section = sections[item["muc"]]
        chapter = f"{prefix}:{section['bai']}" if section.get("bai") else None
        path_names = trail(item["muc"])
        level = BULLETS.get(item["noi_dung"].lstrip()[:1], 0)
        stack = [entry for entry in outline.get(item["muc"], []) if entry[0] < level] if level else []
        shared = " ".join([*path_names, item.get("tieu_de", "") if item["loai"] == "hinh" else "", *(text for _, text in stack)])
        outline[item["muc"]] = stack + [(level, item["noi_dung"])]
        appendix = appendix_of(sections, item["muc"]) if chapter is None else None
        title = chapter_titles.get(chapter) if chapter_titles else None
        label = f"{name}, {title}" if title else name
        record = {"id": f"{prefix}:{item['id']}", "doc": prefix, "chapter": chapter, "section": f"{prefix}:{item['muc']}",
                  "path": " › ".join(path_names), "kind": item["loai"], "title": item.get("tieu_de", ""), "text": item["noi_dung"],
                  "audience": section.get("doi_tuong") or "", "page": item.get("trang_in"), "pdf_page": item["trang_pdf"],
                  "source": passage_source(label, item, appendix), "note": item.get("luu_y", ""),
                  "figure_source": item.get("nguon_mo_ta", ""), "amended": item.get("sua_doi", "")}
        own = item["noi_dung"].split()
        chunks = [" ".join(words_of(" ".join(own[start:start + CHUNK]) + " " + shared)) for start in range(0, max(len(own), 1), CHUNK)]
        yield record, chunks


def inputs():
    files = [DATASETS / file for file, _, _ in GRAPH_TEXTS] + [text_path(code) for code in documents() if text_path(code).exists()]
    return files + [CATALOG_PATH]


def fingerprint():
    digest = hashlib.sha256(INDEX_VERSION.encode())
    for path in inputs():
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


def database_path():
    folder = Path(os.environ.get("PHARMACIST_KG_LIBRARY_DIR") or tempfile.gettempdir())
    return folder / f"carepulse_huong_dan_{fingerprint()}.sqlite"


COLUMNS = ("id", "doc", "chapter", "section", "path", "kind", "title", "text", "audience", "page", "pdf_page", "source", "note", "figure_source", "amended")


def build(path):
    """Dựng chỉ mục vào file tạm rồi đổi tên, để tiến trình khác không đọc phải file dựng dở."""
    temporary = path.with_suffix(f".{os.getpid()}.tmp")
    temporary.unlink(missing_ok=True)
    connection = sqlite3.connect(temporary)
    connection.executescript(f"""
        CREATE TABLE passages ({", ".join(f"{column} {'INTEGER' if column in ('page', 'pdf_page') else 'TEXT'}" for column in COLUMNS)}, PRIMARY KEY (id));
        CREATE VIRTUAL TABLE chunks USING fts5(words, scope, passage UNINDEXED);
        CREATE VIRTUAL TABLE vocab USING fts5vocab(chunks, 'row');
        CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
    """)
    titles = {code: item["tieu_de"] for code, item in chapters().items()}
    sources = [(DATASETS / file, prefix, name) for file, prefix, name in GRAPH_TEXTS]
    sources += [(text_path(code), code, document_name(entry)) for code, entry in documents().items() if text_path(code).exists()]
    count = 0
    with connection:
        for file, prefix, name in sources:
            for record, chunk_words in rows_of(file, prefix, name, titles):
                connection.execute(f"INSERT INTO passages VALUES ({', '.join('?' * len(COLUMNS))})", [record[column] for column in COLUMNS])
                scope = " ".join(scope_token(kind, value) for kind, value in (("doc", record["doc"]), ("bai", record["chapter"])) if value)
                connection.executemany("INSERT INTO chunks VALUES (?, ?, ?)", [(words, scope, record["id"]) for words in chunk_words])
                count += len(chunk_words)
        connection.execute("INSERT INTO meta VALUES ('chunks', ?)", (str(count),))
    connection.execute("INSERT INTO chunks(chunks) VALUES ('optimize')")
    connection.commit()
    connection.close()
    os.replace(temporary, path)


@lru_cache(maxsize=1)
def ready_path():
    path = database_path()
    with _lock:
        if not path.exists():
            build(path)
    return path


def connection():
    """Kết nối chỉ đọc riêng cho từng luồng (sqlite3 không dùng chung kết nối giữa các luồng)."""
    path = ready_path()
    current = getattr(_local, "connection", None)
    if current is None or getattr(_local, "path", None) != path:
        current = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, check_same_thread=False)
        current.row_factory = sqlite3.Row
        _local.connection, _local.path = current, path
    return current


def reset():
    """Dữ liệu đổi (dựng lại đồ thị): tính lại dấu vân tay, dựng chỉ mục mới nếu cần."""
    catalog.cache_clear()
    chapters.cache_clear()
    ready_path.cache_clear()
    _local.connection = None


def stats():
    db = connection()
    return {"passages": db.execute("SELECT count(*) FROM passages").fetchone()[0], "chunks": int(db.execute("SELECT value FROM meta WHERE key = 'chunks'").fetchone()[0])}


def scope_token(kind, value):
    """Từ khóa phạm vi trong cột scope ("docqd15142020", "baiqd15142020b33"): lọc theo văn bản, bài bằng chính chỉ mục FTS."""
    return kind + re.sub(r"[^a-z0-9]", "", value.lower())


# Cách gọi khác nhau của cùng một khái niệm trong các văn bản (đã bỏ dấu): câu hỏi có một cách thì tìm thêm cách kia.
SYNONYMS = (("nhiem khuan", "nhiem trung"), ("duong tiet nieu", "duong tieu"), ("dai thao duong", "dtd"), ("copd", "bptnmt"),
            ("benh phoi tac nghen man tinh", "bptnmt"), ("thuyen tac huyet khoi tinh mach", "tthktm"), ("tang huyet ap", "tha"),
            ("lo xe mi", "bach cau"))


def expand(query):
    text = " ".join(re.findall(r"[a-z0-9]+", normalize(query)))
    extra = [second for pair in SYNONYMS for first, second in (pair, pair[::-1])
             if re.search(rf"\b{first}\b", text) and not re.search(rf"\b{second}\b", text)]
    return " ".join([query, *dict.fromkeys(extra)])


def search(query, limit=5, documents=None, chapters=None):
    """Mã đoạn xếp theo điểm khúc khớp nhất; documents/chapters giới hạn trong các văn bản hoặc bài đó.

    Điểm khúc là BM25 nhân tỷ lệ "độ hiếm" (IDF) của các từ đơn trong câu có mặt trong khúc: khúc chứa từ hiếm như tên thuốc
    ("metformin") đứng trên khúc chỉ khớp nhiều cụm phổ biến ("mức lọc cầu thận" trong bảng chỉnh liều thuốc khác).
    """
    db = connection()
    query = expand(query)
    words = [word for word in dict.fromkeys(words_of(query)) if len(word) > 1]
    if not words:
        return []
    total = int(db.execute("SELECT value FROM meta WHERE key = 'chunks'").fetchone()[0])
    frequency = {row["term"]: row["doc"] for row in db.execute(f"SELECT term, doc FROM vocab WHERE term IN ({', '.join('?' * len(words))})", words)}
    wanted = [word for word in words if frequency.get(word)]
    if not wanted:
        return []
    # Từ có trong hơn 1/5 số khúc ("dieu", "tri", "benh") hầu như không phân biệt được đoạn: bỏ để tìm nhanh (đo trên bộ câu hỏi
    # mẫu: độ đúng như khi giữ, nhanh hơn khoảng 20%), trừ khi chỉ còn các từ đó.
    wanted = [word for word in wanted if frequency[word] <= total / 5] or wanted
    match = "{words}: (" + " OR ".join(f'"{word}"' for word in wanted) + ")"
    scopes = [scope_token("doc", value) for value in documents or []] + [scope_token("bai", value) for value in chapters or []]
    if scopes:
        match += " AND {scope}: (" + " OR ".join(f'"{token}"' for token in scopes) + ")"
    single = [word for word in dict.fromkeys(re.findall(r"[a-z0-9]+", normalize(query))) if word in wanted]
    weight = {word: math.log(1 + (total - frequency[word] + 0.5) / (frequency[word] + 0.5)) for word in single}
    whole = sum(weight.values()) or 1.0
    best = {}
    for row in db.execute("SELECT passage, bm25(chunks, 1.0, 0.0) AS score, words FROM chunks WHERE chunks MATCH ? ORDER BY score LIMIT 500", [match]):
        present = set(row["words"].split())
        value = -row["score"] * (sum(weight[word] for word in single if word in present) / whole if single else 1.0)
        best[row["passage"]] = max(best.get(row["passage"], 0.0), value)
    scored = sorted(best.items(), key=lambda item: (-item[1], item[0]))
    top = scored[0][1] if scored else 0
    return [passage for passage, value in scored[:limit] if value > 0 and value >= top / 2]


def passages(ids):
    """Bản ghi đoạn theo đúng thứ tự mã truyền vào."""
    if not ids:
        return []
    rows = {row["id"]: dict(row) for row in connection().execute(f"SELECT * FROM passages WHERE id IN ({', '.join('?' * len(ids))})", list(ids))}
    return [rows[item] for item in ids if item in rows]
