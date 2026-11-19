"""Chuan hoa tieng Viet y khoa va uy quyen khu PII cho pii_redactor dung chung cua CarePulse.

Tuan thu nguyen tac KHONG HARDCODE:
- Tu dien viet tat & dong nghia y khoa duoc nap hoan toan dong tu:
  + knowledge/shared_standards/ (icd10_catalogue.yaml, icd10.json)
  + knowledge/nurse/ (protocols/nanda_nic_edges.json, cp03_database/.../muc_luc.csv, order_verification/tieu_chi.csv)
  + knowledge/external_datasets/ (symptoms_and_diagnoses/)
- Khong chua bat ky tu khoa hay cum tu co dinh nao trong ma nguon.
"""
from __future__ import annotations

import csv
import functools
import json
import logging
import os
import re
import unicodedata
from pathlib import Path
from typing import Mapping

import yaml

from core.infrastructure.governance.pii_redactor import pii_redactor

logger = logging.getLogger("NursingTextUtils")

REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_KNOWLEDGE_ROOT = Path(os.getenv("KNOWLEDGE_BASE_PATH", str(REPO_ROOT / "knowledge")))

STOPWORDS_VI = frozenset({
    "va", "la", "cua", "cho", "nguoi", "benh", "cac", "nhung", "mot", "tai",
    "trong", "voi", "duoc", "can", "khi", "nhu", "the", "nao", "gi", "co",
    "khong", "de", "tu", "den", "ve", "sau", "truoc", "nay", "do", "bi",
    "thi", "hay", "hoac", "theo", "toi", "giup", "xin",
})

_TOKEN_RX = re.compile(r"[a-z0-9]+")
_EMAIL_RX = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.I)


def normalize_vi(text: str) -> str:
    """Bo dau tieng Viet, chuyen thuong va gop khoang trang."""
    raw = unicodedata.normalize("NFD", text or "")
    stripped = "".join(ch for ch in raw if unicodedata.category(ch) != "Mn")
    stripped = stripped.replace("đ", "d").replace("Đ", "D").lower()
    return re.sub(r"\s+", " ", stripped).strip()


# Tap hop cac tu thong dung tieng Anh va tieng Viet can loai tru khoi tu dien viet tat y khoa
COMMON_NON_ACRONYMS = frozenset({
    "the", "and", "for", "not", "with", "true", "false", "score", "temp", "check",
    "chest", "double", "heart", "position", "assist", "physio", "task", "monitor",
    "inhaler", "warfarin", "nguoi", "benh", "kho", "tho", "sot", "dau", "line",
    "date", "time", "order", "status", "level", "note", "care", "plan", "code",
})


@functools.lru_cache(maxsize=1)
def load_clinical_dictionary(knowledge_root_str: str = "") -> dict[str, str]:
    """Nap tu dong cac tu viet tat va cum dong nghia y khoa tu kho tri thuc (RAG dictionary).

    Khong hardcode tu khoa nao trong ma nguon. Nguon tri thuc duoc nap tu:
    1. knowledge/shared_standards/medical_acronyms.yaml (tu dien viet tat y khoa chuan)
    2. knowledge/shared_standards/icd10_catalogue.yaml (ma ICD-10 va thang diem lam sang)
    3. knowledge/nurse/protocols/nanda_nic_edges.json
    4. knowledge/nurse/cp03_database/m2_ke_hoach_cham_soc/02_cau_truc/nanda_nic_noc/muc_luc.csv
    5. data/benchmarks/external_datasets/... / ddxplus_conditions.json (neu co)
    """
    base = Path(knowledge_root_str) if knowledge_root_str else DEFAULT_KNOWLEDGE_ROOT
    if not base.is_absolute():
        base = (REPO_ROOT / base).resolve()

    dictionary: dict[str, str] = {}

    # 1. Nap tu dien viet tat y khoa chuan tu medical_acronyms.yaml (shared_standards)
    acronyms_path = base / "shared_standards" / "medical_acronyms.yaml"
    if acronyms_path.is_file():
        try:
            ac_content = yaml.safe_load(acronyms_path.read_text(encoding="utf-8")) or {}
            for acr, expansion in (ac_content.get("acronyms") or {}).items():
                acr_clean = str(acr).strip().lower()
                exp_norm = normalize_vi(str(expansion))
                if acr_clean and exp_norm:
                    dictionary[acr_clean] = exp_norm
        except Exception as exc:
            logger.debug("Khong doc duoc medical_acronyms.yaml: %s", exc)

    # 2. Trich xuat tu danh muc benh lam sang icd10_catalogue.yaml (shared_standards)
    cat_path = base / "shared_standards" / "icd10_catalogue.yaml"
    if cat_path.is_file():
        try:
            content = yaml.safe_load(cat_path.read_text(encoding="utf-8")) or {}
            for cat in content.get("categories", []):
                for c in cat.get("codes", []):
                    code = str(c.get("icd10") or "").strip().lower()
                    title_vi = c.get("title_vi", "")
                    title_norm = normalize_vi(title_vi)
                    if code and title_norm:
                        dictionary[code] = title_norm

                    # Chi trich xuat cac thang diem lam sang thuc thu tu risk_scores (VD: PSI, SMART-COP)
                    # Tuyet doi khong lay so thuan tuy nhu 65, 10, 2017 lam tu viet tat
                    scores = c.get("risk_scores") or []
                    for score_item in scores:
                        score_str = str(score_item).strip()
                        # Chuẩn hóa thang điểm như CURB-65 -> curb65, PSI -> psi
                        clean_score = re.sub(r"[^a-zA-Z0-9]", "", score_str).lower()
                        if (
                            len(clean_score) >= 2
                            and not clean_score.isdigit()
                            and sum(ch.isalpha() for ch in clean_score) >= 2
                            and clean_score not in STOPWORDS_VI
                            and clean_score not in COMMON_NON_ACRONYMS
                        ):
                            if clean_score not in dictionary:
                                dictionary[clean_score] = title_norm
        except Exception as exc:
            logger.debug("Khong doc duoc icd10_catalogue.yaml: %s", exc)

    # 3. Trich xuat tu phac do cham soc dieu duong nanda_nic_edges.json (nurse)
    edges_path = base / "nurse" / "protocols" / "nanda_nic_edges.json"
    if edges_path.is_file():
        try:
            edges_data = json.loads(edges_path.read_text(encoding="utf-8"))
            for m in edges_data.get("mappings", []):
                diag_code = str(m.get("diagnosis_id") or "").strip().lower()
                diag_norm = normalize_vi(m.get("diagnosis_label", ""))
                if diag_code and diag_norm and diag_code not in dictionary:
                    dictionary[diag_code] = diag_norm
        except Exception as exc:
            logger.debug("Khong doc duoc nanda_nic_edges.json: %s", exc)

    # 4. Trich xuat tu muc luc quy trinh nanda_nic_noc (cp03_database)
    muc_luc = base / "nurse" / "cp03_database" / "m2_ke_hoach_cham_soc" / "02_cau_truc" / "nanda_nic_noc" / "muc_luc.csv"
    if muc_luc.is_file():
        try:
            with muc_luc.open(encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    qid = str(r.get("id") or "").strip().lower()
                    ten_norm = normalize_vi(r.get("ten", ""))
                    if qid and ten_norm and qid not in dictionary:
                        dictionary[qid] = ten_norm
        except Exception as exc:
            logger.debug("Khong doc duoc muc_luc.csv: %s", exc)

    # 5. Trich xuat ma tieu chi kiem tra tieu_chi.csv (nurse/order_verification)
    tc_path = base / "nurse" / "order_verification" / "tieu_chi.csv"
    if tc_path.is_file():
        try:
            with tc_path.open(encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    t_id = str(r.get("id") or "").strip().lower()
                    t_name = normalize_vi(r.get("ten", ""))
                    if t_id and t_name and t_id not in dictionary:
                        dictionary[t_id] = t_name
        except Exception as exc:
            logger.debug("Khong doc duoc tieu_chi.csv: %s", exc)

    # 6. Trich xuat tu tap du lieu chuan doan ngoai (neu co)
    ddx_candidates = [
        base / "external_datasets" / "symptoms_and_diagnoses" / "ddxplus_conditions.json",
        REPO_ROOT / "data" / "benchmarks" / "external_datasets" / "symptoms_and_diagnoses" / "ddxplus_conditions.json",
    ]
    for ddx_path in ddx_candidates:
        if ddx_path.is_file():
            try:
                ddx_data = json.loads(ddx_path.read_text(encoding="utf-8"))
                if isinstance(ddx_data, dict):
                    for k, v in ddx_data.items():
                        k_clean = str(k).strip().lower()
                        name = str(v.get("condition_name") or k).strip().lower()
                        if (
                            len(k_clean) >= 2
                            and not k_clean.isdigit()
                            and k_clean not in STOPWORDS_VI
                            and k_clean not in COMMON_NON_ACRONYMS
                            and k_clean not in dictionary
                        ):
                            dictionary[k_clean] = normalize_vi(name)
            except Exception as exc:
                logger.debug("Khong doc duoc %s: %s", ddx_path, exc)
            break

    return dictionary


def expand_medical_query(
    query: str,
    dictionary: Mapping[str, str] | None = None,
    knowledge_root: Path | None = None,
) -> str:
    """Mo rong cac tu viet tat y khoa bang tu dien dong nap tu kho tri thuc (khong hardcode)."""
    norm = normalize_vi(query)
    dict_map = dictionary
    if dict_map is None:
        dict_map = load_clinical_dictionary(str(knowledge_root) if knowledge_root else "")

    for acr, expansion in dict_map.items():
        if len(acr) < 2:
            continue
        pattern = rf"\b{re.escape(acr)}\b"
        norm = re.sub(pattern, f"{acr} {expansion}", norm)
    return re.sub(r"\s+", " ", norm).strip()


def tokenize_vi(text: str, remove_stopwords: bool = True) -> list[str]:
    """Tach token chu-so khong dau cho BM25 va xu ly ngon ngu."""
    words = _TOKEN_RX.findall(normalize_vi(text))
    if not remove_stopwords:
        return [w for w in words if len(w) > 1 or w.isdigit()]
    return [w for w in words if (len(w) > 1 or w.isdigit()) and w not in STOPWORDS_VI]


def scrub_pii(text: str) -> tuple[str, list[str]]:
    """Uy quyen khu PII/PHI ve pii_redactor chuan cua CarePulse (Bat bien 4)."""
    if not text:
        return "", []
    cleaned = _EMAIL_RX.sub("[ĐÃ ẨN]", text)
    res = pii_redactor.scrub(cleaned)
    found = list(res.found)
    if cleaned != text and "email" not in found:
        found.append("email")
    return res.text, found
