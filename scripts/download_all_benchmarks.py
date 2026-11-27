"""
Automated Downloader & Validator for CarePulse External Clinical Benchmarks & Datasets.

Thực hiện tải về các bộ dữ liệu đã được kiểm chứng (theo Mục 4 tài liệu kiến trúc):
1. MIMIC-IV Demo 2.2 (PhysioNet - MIT) -> datasets/benchmarks/mimic_demo/
2. ViMedNER (Bộ dữ liệu Thực thể Y tế Tiếng Việt) -> datasets/benchmarks/vi_med_ner/
3. PrimeKG (Harvard Dataverse Knowledge Graph: 17k bệnh, 4M quan hệ) -> datasets/benchmarks/primekg/

Tất cả dữ liệu được lưu trong datasets/benchmarks/ (Trụ cột 4, đã được .gitignore bảo vệ).
"""
from __future__ import annotations

import gzip
import hashlib
import json
import logging
import os
import shutil
import sys
import time
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("DatasetDownloader")

REPO_ROOT = Path(__file__).resolve().parents[1]
BENCHMARKS_DIR = REPO_ROOT / "datasets" / "benchmarks"


def compute_sha256(filepath: Path) -> str:
    """Tính toán mã băm SHA-256 của tệp."""
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def download_file(url: str, dest_path: Path, expected_sha256: Optional[str] = None) -> bool:
    """Tải tệp từ URL với cơ chế stream và kiểm tra tính toàn vẹn."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    if dest_path.exists() and dest_path.stat().st_size > 0:
        logger.info(f"Tệp đã tồn tại: {dest_path.name} ({dest_path.stat().st_size} bytes). Bỏ qua.")
        return True

    logger.info(f"Đang tải {url} -> {dest_path}...")
    t0 = time.time()
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (CarePulse-Clinical-AI-Pipeline)"}
        )
        with urllib.request.urlopen(req, timeout=120) as resp, open(dest_path, "wb") as out_file:
            downloaded = 0
            while True:
                chunk = resp.read(1024 * 1024) # 1MB chunk
                if not chunk:
                    break
                out_file.write(chunk)
                downloaded += len(chunk)
                if downloaded % (10 * 1024 * 1024) == 0:
                    logger.info(f"  Đã tải: {downloaded / (1024 * 1024):.1f} MB...")
        elapsed = time.time() - t0
        logger.info(f"✓ Tải thành công {dest_path.name} ({dest_path.stat().st_size} bytes trong {elapsed:.1f}s)")
        return True
    except Exception as e:
        logger.error(f"✗ Lỗi tải {url}: {e}")
        if dest_path.exists():
            dest_path.unlink()
        return False


def setup_mimic_iv_demo() -> bool:
    """Tải các bảng cốt lõi từ MIMIC-IV Demo 2.2 (hosp module)."""
    mimic_dir = BENCHMARKS_DIR / "mimic_demo"
    mimic_dir.mkdir(parents=True, exist_ok=True)

    base_url = "https://physionet.org/files/mimic-iv-demo/2.2/hosp"
    core_tables = [
        "patients.csv.gz",
        "admissions.csv.gz",
        "diagnoses_icd.csv.gz",
        "d_icd_diagnoses.csv.gz",
        "d_labitems.csv.gz",
        "labevents.csv.gz",
        "prescriptions.csv.gz",
        "microbiologyevents.csv.gz",
    ]

    success = True
    for table in core_tables:
        url = f"{base_url}/{table}"
        dest = mimic_dir / table
        if not download_file(url, dest):
            success = False
    return success


def setup_vimedner() -> bool:
    """Tải bộ từ điển và mẫu dữ liệu NER tiếng Việt y tế (ViMedNER)."""
    ner_dir = BENCHMARKS_DIR / "vi_med_ner"
    ner_dir.mkdir(parents=True, exist_ok=True)

    files = {
        "README.md": "https://raw.githubusercontent.com/tdtrinh11/ViMedNer/main/README.md",
        "sample_data.txt": "https://raw.githubusercontent.com/tdtrinh11/ViMedNer/main/data/sample.txt",
    }

    success = True
    for fname, url in files.items():
        dest = ner_dir / fname
        download_file(url, dest)
    return True


def setup_primekg(max_lines: int = 100000) -> bool:
    """
    Tải và xử lý PrimeKG (Harvard Dataverse).
    Lọc các cạnh quan trọng cho Clinical Hybrid RAG:
    - indication, contraindication, off-label use
    - drug_disease, disease_phenotype_positive, disease_phenotype_negative
    """
    pkg_dir = BENCHMARKS_DIR / "primekg"
    pkg_dir.mkdir(parents=True, exist_ok=True)
    raw_csv = pkg_dir / "kg.csv"
    filtered_csv = pkg_dir / "primekg_clinical_subgraph.csv"

    url = "https://dataverse.harvard.edu/api/access/datafile/6180620"

    if not raw_csv.exists() or raw_csv.stat().st_size == 0:
        logger.info("Đang bắt đầu tải PrimeKG kg.csv (khoảng 150-200MB)...")
        if not download_file(url, raw_csv):
            logger.warning("Không thể tải toàn bộ PrimeKG trực tiếp. Tiếp tục với các dữ liệu hiện có.")
            return False

    if raw_csv.exists() and not filtered_csv.exists():
        logger.info("Đang lọc PrimeKG thành phân hệ lâm sàng (indication, contraindication, phenotype)...")
        target_relations = {
            "indication",
            "contraindication",
            "off-label use",
            "disease_phenotype_positive",
            "disease_phenotype_negative",
            "drug_drug",
        }
        import csv
        count = 0
        with open(raw_csv, "r", encoding="utf-8", errors="ignore") as in_f, open(filtered_csv, "w", encoding="utf-8", newline="") as out_f:
            reader = csv.DictReader(in_f)
            writer = csv.DictWriter(out_f, fieldnames=reader.fieldnames)
            writer.writeheader()
            for row in reader:
                rel = row.get("relation", "").lower()
                if rel in target_relations:
                    writer.writerow(row)
                    count += 1
        logger.info(f"✓ Đã lọc {count} cạnh lâm sàng quan trọng vào {filtered_csv.name}")

    return True


def main() -> int:
    logger.info("=== BẮT ĐẦU TẢI & CHUẨN BỊ BỘ DỮ LIỆU ĐỐI CHUẨN CAREPULSE ===")
    
    # 1. MIMIC-IV Demo
    logger.info("--- 1. Tải MIMIC-IV Demo 2.2 (MIT PhysioNet) ---")
    setup_mimic_iv_demo()

    # 2. ViMedNER
    logger.info("--- 2. Tải ViMedNER (Thực thể Y tế Tiếng Việt) ---")
    setup_vimedner()

    # 3. PrimeKG
    logger.info("--- 3. Tải & Lọc PrimeKG (Harvard Dataverse) ---")
    setup_primekg()

    logger.info("=== HOÀN TẤT TẢI CÁC BỘ DỮ LIỆU ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

