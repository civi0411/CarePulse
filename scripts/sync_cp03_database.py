"""Đồng bộ bộ dữ liệu điều dưỡng CP03 (repo giaiphap_vinmec / awnpvng/CP03, thư mục database/) vào
knowledge/nurse/cp03_database/ của CarePulse.

Chỉ ghi vào knowledge/nurse/cp03_database/. KHÔNG đụng tới bất kỳ file nào khác trong knowledge/
(pharmacist/, nurse/care_plans/, nurse/order_verification/… giữ nguyên để không vỡ code hiện có).

    uv run python scripts/sync_cp03_database.py --src D:/giaiphap_vinmec/database --commit <hash nguồn>
    uv run python scripts/sync_cp03_database.py --check        # chỉ kiểm tra file khớp MANIFEST.json

Ba file tích hợp của CarePulse ở gốc thư mục đích được giữ lại khi đồng bộ:
CAREPULSE_INTEGRATION.md, anh_xa_nguon_carepulse.csv, MANIFEST.json (sinh lại).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import date
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):          # console Windows mặc định cp1252, không in được tiếng Việt
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "knowledge" / "nurse" / "cp03_database"
GIU_LAI = {"CAREPULSE_INTEGRATION.md", "anh_xa_nguon_carepulse.csv", "MANIFEST.json"}
BO_QUA = {"__pycache__", ".DS_Store", "Thumbs.db"}


TEXT = {".csv", ".jsonl", ".json", ".md", ".html", ".txt"}


def _sha(p: Path) -> str:
    """sha256 của nội dung; file chữ được chuẩn hoá CRLF → LF để không lệch khi git checkout trên Windows."""
    b = p.read_bytes()
    if p.suffix.lower() in TEXT:
        b = b.replace(b"\r\n", b"\n")
    return hashlib.sha256(b).hexdigest()


def _files(base: Path) -> list[Path]:
    return sorted(p for p in base.rglob("*")
                  if p.is_file() and not (set(p.relative_to(base).parts) & BO_QUA)
                  and not (p.parent == base and p.name in GIU_LAI))


def sync(src: Path, commit: str) -> None:
    if not (src / "README.md").exists() or not (src / "_chung" / "nguon_tai_lieu.csv").exists():
        raise SystemExit(f"{src} không giống thư mục database/ của CP03 (thiếu README.md hoặc _chung/nguon_tai_lieu.csv)")
    DEST.mkdir(parents=True, exist_ok=True)
    for p in _files(DEST):                                  # xoá bản cũ, trừ 3 file tích hợp
        p.unlink()
    for d in sorted((p for p in DEST.rglob("*") if p.is_dir()), key=lambda x: -len(x.parts)):
        if not any(d.iterdir()):
            d.rmdir()
    for p in _files(src):
        out = DEST / p.relative_to(src)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, out)
    manifest = {
        "nguon": "giaiphap_vinmec/database (GitHub awnpvng/CP03)",
        "commit_nguon": commit,
        "ngay_dong_bo": date.today().isoformat(),
        "so_file": 0,
        "files": [],
    }
    for p in _files(DEST):
        manifest["files"].append({"path": p.relative_to(DEST).as_posix(), "bytes": p.stat().st_size, "sha256": _sha(p)})
    manifest["so_file"] = len(manifest["files"])
    (DEST / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Đã đồng bộ {manifest['so_file']} file → {DEST.relative_to(ROOT).as_posix()}")


def check() -> int:
    m = json.loads((DEST / "MANIFEST.json").read_text(encoding="utf-8"))
    ghi = {f["path"]: f["sha256"] for f in m["files"]}
    co = {p.relative_to(DEST).as_posix(): p for p in _files(DEST)}
    loi = [f"thiếu {k}" for k in ghi if k not in co]
    loi += [f"thừa {k}" for k in co if k not in ghi]
    loi += [f"khác nội dung {k}" for k, p in co.items() if k in ghi and _sha(p) != ghi[k]]
    for x in loi[:20]:
        print("  LỖI:", x)
    print(f"{len(co)} file, nguồn commit {m['commit_nguon']} ({m['ngay_dong_bo']}) · LỖI ({len(loi)})")
    return 1 if loi else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path)
    ap.add_argument("--commit", default="không rõ")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        sys.exit(check())
    if not a.src:
        ap.error("cần --src hoặc --check")
    sync(a.src.resolve(), a.commit)
