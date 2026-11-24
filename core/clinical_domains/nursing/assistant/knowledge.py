"""Nạp tri thức CP03 trực tiếp từ `knowledge/nurse/cp03_database/` (chỉ đọc, không sửa file nguồn).

- M1 `02_cau_truc/van_ban.csv` + `doan.csv` → các đoạn quy trình có đủ metadata trích dẫn (mã, phiên bản, mục, trang).
- M2 `02_cau_truc/nanda_nic_noc/qt*/`         → thư viện chẩn đoán NANDA-I kèm NOC, NIC, hoạt động.
- M3 không nạp: Module 3 (kiểm tra y lệnh) tắt tới khi có bộ tiêu chí Khoa Dược duyệt.

Dữ liệu CP03 hiện là giả lập, trạng thái `nhap_chua_duyet`, nên mọi tài liệu mang nhãn CHƯA DUYỆT.
Mã NANDA/NOC/NIC chỉ lấy từ CSV; module không tự tạo mã.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

from core.infrastructure.governance.pii_redactor import pii_redactor

from .textnorm import fold, strip_html

_this_dir = Path(__file__).resolve()
ROOT = next((p for p in _this_dir.parents if (p / "knowledge").exists()), _this_dir.parents[2])
CP03_DIR = ROOT / "knowledge" / "nurse" / "cp03_database"
KEYWORDS_FILE = Path(__file__).with_name("keywords.json")
UNAPPROVED = "CHƯA DUYỆT · dữ liệu giả lập CP03"

GENERIC = {fold(w) for w in [
    "quy", "trình", "định", "hướng", "dẫn", "phòng", "ngừa", "trong", "chăm", "sóc", "người", "bệnh", "nhân",
    "viên", "y", "tế", "khi", "các", "của", "và", "cho", "với", "hoặc", "theo", "một", "những", "được", "là", "có",
    "phải", "cần", "đã", "tại", "từ", "đến", "này", "đó", "qua", "về", "trên", "dưới", "nào", "thì", "gì", "khác",
    "chung", "yêu", "cầu", "thực", "hiện"]}


@dataclass
class Chunk:
    id: str
    source_id: str
    doc_code: str
    doc_title: str
    version: str
    effective_from: str
    owner: str
    section: str
    page: int
    text: str
    answer_points: list[str] = field(default_factory=list)
    doc_keywords_folded: list[str] = field(default_factory=list)
    keywords_folded: list[str] = field(default_factory=list)
    content_hash: str = ""


def _rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _iso(d: str) -> str:
    d = d.strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(d, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"Ngày không hợp lệ: {d!r}")


def _phrases(text: str, max_n: int = 3) -> list[str]:
    words = re.findall(r"[\wÀ-ỹ]+", text.lower())
    out: list[str] = []
    for n in range(max_n, 1, -1):
        for i in range(len(words) - n + 1):
            g = words[i:i + n]
            if fold(g[0]) in GENERIC or fold(g[-1]) in GENERIC:
                continue
            p = " ".join(g)
            if p not in out:
                out.append(p)
    return out


def _points(text: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"(?<=[.;])\s+(?=[A-ZÀ-Ỹ0-9])", text.strip()) if p.strip()]
    return parts or [text.strip()]


def _split(v: str | None) -> list[str]:
    return [x.strip() for x in (v or "").split(";") if x.strip()]


def _keep_distinctive(procs: list[dict]) -> None:
    """Chỉ giữ cụm phân biệt được giữa các tài liệu/mục, tránh mọi tài liệu khớp ngang nhau."""
    doc_df: dict[str, int] = defaultdict(int)
    sec_df: dict[str, int] = defaultdict(int)
    for d in procs:
        for k in set(map(fold, d["keywords"])):
            doc_df[k] += 1
        for s in d["sections"]:
            for k in set(map(fold, s["keywords"])):
                sec_df[k] += 1
    for d in procs:
        d["keywords"] = [k for k in d["keywords"] if doc_df[fold(k)] == 1]
        doc_kw = {fold(k) for k in d["keywords"]}
        for s in d["sections"]:
            s["keywords"] = [k for k in s["keywords"] if sec_df[fold(k)] <= 2 and fold(k) not in doc_kw]


def load_procedures(db: Path = CP03_DIR) -> list[dict]:
    ov = json.loads(KEYWORDS_FILE.read_text(encoding="utf-8")) if KEYWORDS_FILE.exists() else {}
    base = db / "m1_tra_cuu_quy_trinh" / "02_cau_truc"
    if not (base / "sop_sections.csv").exists() and not (base / "doan.csv").exists():
        base = ROOT / "knowledge" / "nurse" / "procedures"
    by_doc: dict[str, list[dict]] = defaultdict(list)
    doan_file = base / "sop_sections.csv" if (base / "sop_sections.csv").exists() else base / "doan.csv"
    for r in _rows(doan_file):
        by_doc[r["van_ban_id"]].append(r)
    chosen: dict[str, dict] = {}
    van_ban_file = base / "sop_documents.csv" if (base / "sop_documents.csv").exists() else base / "van_ban.csv"
    for v in _rows(van_ban_file):  # mỗi mã văn bản giữ 1 bản: ưu tiên bản hiệu lực, rồi bản mới nhất
        cur = chosen.get(v["ma_van_ban"])
        rank = (v["trang_thai"] == "hieu_luc", _iso(v["ngay_hieu_luc"]))
        if cur is None or rank > (cur["trang_thai"] == "hieu_luc", _iso(cur["ngay_hieu_luc"])):
            chosen[v["ma_van_ban"]] = v
    procs = []
    for v in chosen.values():
        secs = []
        for d in sorted(by_doc[v["id"]], key=lambda r: int(r["stt"])):
            kws = (_split(d.get("tu_khoa")) or ov.get("sections", {}).get(d["id"]) or _phrases(d["tieu_de_muc"]))
            secs.append({"heading": f"{d['muc']}. {d['tieu_de_muc']}".strip(),
                         "page": int(d["trang"]) if d["trang"].strip().isdigit() else 0,
                         "text": d["noi_dung"].strip(), "keywords": list(dict.fromkeys(kws)), "source_id": d["id"]})
        procs.append({
            "code": v["ma_van_ban"], "title": v["ten"], "owner": v["don_vi_ban_hanh"], "version": v["phien_ban"],
            "effective_from": _iso(v["ngay_hieu_luc"]), "status": "effective" if v["trang_thai"] == "hieu_luc" else "superseded",
            "keywords": _split(v.get("tu_khoa")) or ov.get("documents", {}).get(v["ma_van_ban"]) or _phrases(v["ten"]),
            "sections": secs,
        })
    _keep_distinctive(procs)
    return procs


def chunk_procedures(procs: list[dict], today: date | None = None) -> list[Chunk]:
    """Chỉ nhận tài liệu đang hiệu lực. Tài liệu chứa thông tin định danh làm dừng cả lượt nạp."""
    today = today or date.today()
    chunks: list[Chunk] = []
    for doc in procs:
        if doc["status"] != "effective" or date.fromisoformat(doc["effective_from"]) > today:
            continue
        for i, sec in enumerate(doc["sections"]):
            if pii_redactor.scrub(sec["text"]).found:
                raise ValueError(f"{doc['code']} · {sec['heading']}: phát hiện thông tin định danh. Dừng nạp.")
            text = strip_html(sec["text"])
            chunks.append(Chunk(
                id=f"{doc['code']}@{doc['version']}#{i}", source_id=sec["source_id"], doc_code=doc["code"],
                doc_title=doc["title"], version=doc["version"], effective_from=doc["effective_from"], owner=doc["owner"],
                section=sec["heading"], page=sec["page"], text=text, answer_points=_points(text),
                doc_keywords_folded=[fold(k) for k in doc["keywords"]], keywords_folded=[fold(k) for k in sec["keywords"]],
                content_hash=hashlib.sha256(text.encode("utf-8")).hexdigest()[:16],
            ))
    return chunks


def load_library(db: Path = CP03_DIR) -> list[dict]:
    """Chẩn đoán NANDA-I có mã trong CP03 M2, kèm NOC (từ lượng giá) và NIC (nhóm can thiệp + hành động)."""
    root = db / "m2_ke_hoach_cham_soc" / "02_cau_truc" / "nanda_nic_noc"
    if not root.exists():
        root = ROOT / "knowledge" / "nurse" / "care_plans" / "nanda_nic_noc"
    titles = {r["id"]: r["ten"] for r in _rows(root / "muc_luc.csv")} if (root / "muc_luc.csv").exists() else {}
    out = []
    for qt in sorted(p for p in root.iterdir() if p.is_dir() and (p / "chan_doan.csv").exists()):
        notes = {r["so"]: r for r in _rows(qt / "chu_thich.csv")}
        goals, evals, groups, acts = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)
        for r in _rows(qt / "muc_tieu.csv"):
            goals[r["chan_doan_id"]].append(r)
        for r in _rows(qt / "luong_gia.csv"):
            evals[r["muc_tieu_id"]].append(r)
        for r in _rows(qt / "nhom_can_thiep.csv"):
            groups[r["muc_tieu_id"]].append(r)
        for r in _rows(qt / "hanh_dong.csv"):
            acts[r["nhom_id"]].append(r)
        for i, dx in enumerate(_rows(qt / "chan_doan.csv")):
            code = dx["ma_nanda"].strip()
            if not code:  # chẩn đoán chưa có mã NANDA-I: không gợi ý (không tự gán mã)
                continue
            qt_id = dx["quy_trinh"]
            noc, nic = [], []
            for g in goals[dx["id"]]:
                for e in evals[g["id"]]:
                    n = notes.get(e["chu_thich"].strip())
                    if n and n["he_phan_loai"] == "NOC" and all(x["code"] != n["ma"] for x in noc):
                        noc.append({"code": n["ma"], "name": e["ket_qua"], "default_target": 4, "default_timeframe": "24 giờ"})
                for gr in groups[g["id"]]:
                    n = notes.get(gr["chu_thich"].strip())
                    nic.append({"code": n["ma"] if n and n["he_phan_loai"] == "NIC" else "", "name": gr["ten_nhom"],
                                "activities": [a["hanh_dong"] for a in sorted(acts[gr["id"]], key=lambda a: int(a["stt"]))]})
            name = dx["ten_chan_doan"].strip()
            out.append({
                "id": dx["id"], "code": code, "name": name[:1].upper() + name[1:], "relatedTo": dx["lien_quan"].strip(),
                "nameEn": dx["ten_nanda_en"].strip(), "process": qt_id, "processTitle": titles.get(qt_id, qt.name),
                "page": int(dx["trang"]) if dx["trang"].strip().isdigit() else 0, "priority": i + 1,
                "approval": UNAPPROVED, "noc": noc, "nic": nic,
            })
    return out


@lru_cache(maxsize=1)
def cached_chunks() -> tuple[Chunk, ...]:
    return tuple(chunk_procedures(load_procedures()))


@lru_cache(maxsize=1)
def cached_library() -> tuple[dict, ...]:
    return tuple(load_library())


@lru_cache(maxsize=1)
def _source_catalogue() -> dict[str, dict]:
    path = CP03_DIR / "_chung" / "nguon_tai_lieu.csv"
    return {r["id"]: r for r in _rows(path)} if path.exists() else {}


@lru_cache(maxsize=64)
def document_provenance(code: str) -> dict:
    """Thông tin minh chứng của một văn bản M1 cho ngăn xem nguồn (PRD F9): link văn bản, các nguồn gốc kèm
    bản quyền, link, ghi chú kiểm tra link. Chỉ đọc đúng giá trị trong CP03; trường trống trả None, không tự điền."""
    base = CP03_DIR / "m1_tra_cuu_quy_trinh" / "02_cau_truc"
    if not (base / "sop_documents.csv").exists() and not (base / "van_ban.csv").exists():
        base = ROOT / "knowledge" / "nurse" / "procedures"
    van_ban_p = base / "sop_documents.csv" if (base / "sop_documents.csv").exists() else base / "van_ban.csv"
    rows = [v for v in _rows(van_ban_p) if v["ma_van_ban"] == code]
    if not rows:
        return {"link": None, "scope": None, "note": None, "references": []}
    v = max(rows, key=lambda r: (r["trang_thai"] == "hieu_luc", _iso(r["ngay_hieu_luc"])))
    cat = _source_catalogue()
    refs = []
    for sid in _split(v.get("nguon_id")):
        s = cat.get(sid)
        refs.append({"id": sid, "known": bool(s), "title": (s or {}).get("ten") or sid,
                     "license": ((s or {}).get("ban_quyen") or "").strip() or None,
                     "url": ((s or {}).get("url") or "").strip() or None,
                     "checked": ((s or {}).get("kiem_tra_link") or "").strip() or None,
                     "year": ((s or {}).get("nam") or "").strip() or None})
    return {"link": (v.get("duong_dan") or "").strip() or None, "scope": (v.get("pham_vi") or "").strip() or None,
            "note": (v.get("ghi_chu") or "").strip() or None, "references": refs}
