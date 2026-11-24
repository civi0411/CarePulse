"""Bảng tra tương tác thuốc DDInter 2.0. Không nằm trong vector, tra theo cặp hoạt chất.

Chạy:  python -m core.clinical_domains.pharmacy.rag.interactions          (tải CSV về data/bronze/ddinter/, dựng data/lookup/ddinter.sqlite)

Đây là luật cố định (tra bảng), không dùng LLM.
Giới hạn: DDInter chỉ cho mức độ (Major / Moderate / Minor / Unknown), không có cơ chế hay
cách xử trí trong bản tải. Không thấy cặp trong bảng KHÔNG có nghĩa là không có tương tác.
Bản tải chia theo nhóm ATC A, B, D, H, L, P, R, V, nên cặp giữa hai thuốc chỉ thuộc nhóm khác
(ví dụ hai kháng sinh nhóm J) có thể thiếu.
Giấy phép CC BY-NC-SA 4.0: chỉ dùng phi thương mại.
"""
from __future__ import annotations

import csv
import io
import itertools
import sqlite3
from datetime import date
from pathlib import Path

import requests

from . import config
from .drugs import BY_KEY

DB_PATH = config.LOOKUP / "ddinter.sqlite"
RAW = config.BRONZE / "ddinter"
LEVEL_ORDER = {"Major": 0, "Moderate": 1, "Minor": 2, "Unknown": 3}
LEVEL_VI = {"Major": "Nghiêm trọng", "Moderate": "Trung bình", "Minor": "Nhẹ", "Unknown": "Chưa rõ mức độ"}


def download() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for url in config.DDINTER_FILES:
        resp = requests.get(url, timeout=120, headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
        (RAW / url.rsplit("/", 1)[1]).write_bytes(resp.content)
    (RAW / "retrieved_at.txt").write_text(date.today().isoformat(), encoding="utf-8")


def build(db_path: Path = DB_PATH, raw: Path = RAW) -> int:
    """Gộp các CSV thành một bảng, khử trùng lặp, lưu cặp theo cả hai chiều để tra nhanh."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    rows: dict[tuple[str, str], tuple] = {}
    for path in sorted(raw.glob("*.csv")):
        for r in csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))):
            a, b = r["Drug_A"].strip(), r["Drug_B"].strip()
            k = tuple(sorted((a.lower(), b.lower())))
            rows[k] = (a, r["DDInterID_A"], b, r["DDInterID_B"], r["Level"].strip())
    retrieved = (raw / "retrieved_at.txt").read_text(encoding="utf-8").strip() \
        if (raw / "retrieved_at.txt").exists() else ""
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    con.execute("CREATE TABLE ddi (a TEXT, a_id TEXT, b TEXT, b_id TEXT, level TEXT)")
    con.execute("CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT)")
    data = []
    for a, a_id, b, b_id, level in rows.values():
        data.append((a.lower(), a_id, b.lower(), b_id, level))
        data.append((b.lower(), b_id, a.lower(), a_id, level))
    con.executemany("INSERT INTO ddi VALUES (?,?,?,?,?)", data)
    con.execute("CREATE INDEX ix_ab ON ddi (a, b)")
    con.execute("INSERT INTO meta VALUES ('retrieved_at', ?)", (retrieved,))
    con.commit()
    con.close()
    return len(rows)


def check(drug_keys: list[str], db_path: Path = DB_PATH) -> list[dict]:
    """Tra mọi cặp trong danh sách hoạt chất. Thuốc phối hợp tra theo từng thành phần.

    Trả về danh sách đã sắp theo mức độ, mỗi dòng kèm link trang thuốc trên DDInter.
    """
    if not db_path.exists():
        return []
    con = sqlite3.connect(db_path)
    retrieved = (con.execute("SELECT v FROM meta WHERE k='retrieved_at'").fetchone() or [""])[0]
    out: list[dict] = []
    keys = [k for k in drug_keys if k in BY_KEY]
    for k1, k2 in itertools.combinations(keys, 2):
        for p1 in BY_KEY[k1].parts:
            for p2 in BY_KEY[k2].parts:
                row = con.execute("SELECT a_id, b_id, level FROM ddi WHERE a=? AND b=?",
                                  (p1.lower(), p2.lower())).fetchone()
                if row:
                    mechanism = ""
                    management = ""
                    detail_url = config.DDINTER_DRUG_URL.format(id=row[0])
                    try:
                        drow = con.execute(
                            "SELECT interaction, management, url FROM detail WHERE (a=? AND b=?) OR (a=? AND b=?) LIMIT 1",
                            (p1.lower(), p2.lower(), p2.lower(), p1.lower()),
                        ).fetchone()
                        if drow:
                            mechanism = drow[0] or ""
                            management = drow[1] or ""
                            if drow[2]:
                                detail_url = drow[2]
                    except sqlite3.OperationalError:
                        pass

                    out.append({
                        "drug_a": k1, "drug_b": k2, "part_a": p1, "part_b": p2,
                        "level": row[2], "level_vi": LEVEL_VI.get(row[2], row[2]),
                        "mechanism": mechanism,
                        "management": management,
                        "url": detail_url,
                        "source": "DDInter 2.0", "license": config.DDINTER_LICENSE,
                        "retrieved_at": retrieved,
                    })
    con.close()
    return sorted(out, key=lambda r: LEVEL_ORDER.get(r["level"], 9))


def main() -> None:
    download()
    n = build()
    print(f"Đã dựng {DB_PATH} với {n} cặp tương tác (DDInter 2.0, {config.DDINTER_LICENSE}).")


if __name__ == "__main__":
    main()
