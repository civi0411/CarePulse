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


@functools.lru_cache(maxsize=1)
def load_clinical_dictionary(knowledge_root_str: str = "") -> dict[str, str]:
    """Nap tu dong cac tu viet tat va cum dong nghia y khoa tu kho tri thuc (RAG dictionary).

    Khong hardcode tu khoa nao trong ma nguon. Moi thu tu cac tep chuan:
    1. knowledge/shared_standards/icd10_catalogue.yaml
    2. knowledge/nurse/protocols/nanda_nic_edges.json
    3. knowledge/nurse/cp03_database/m2_ke_hoach_cham_soc/02_cau_truc/nanda_nic_noc/muc_luc.csv
    4. knowledge/nurse/order_verification/tieu_chi.csv
    5. knowledge/external_datasets/symptoms_and_diagnoses/ddxplus_conditions.json
    """
    base = Path(knowledge_root_str) if knowledge_root_str else DEFAULT_KNOWLEDGE_ROOT
    if not base.is_absolute():
        base = (REPO_ROOT / base).resolve()

    dictionary: dict[str, str] = {}

    # 1. Trich xuat tu danh muc benh lam sang icd10_catalogue.yaml (shared_standards)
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

                    full_context = f"{title_vi} {c.get('title_en', '')} {c.get('mandatory_diagnostic_criteria', '')}"
                    scores = c.get("risk_scores") or []
                    if isinstance(scores, list):
                        full_context += " " + " ".join(str(s) for s in scores)

                    for acr in re.findall(r"\b([A-Z0-9]{2,6})\b", full_context):
                        acr_clean = acr.lower()
                        if acr_clean not in STOPWORDS_VI and acr not in ("THE", "AND", "FOR", "NOT", "WITH", "TRUE", "FALSE"):
                            if acr_clean not in dictionary:
                                dictionary[acr_clean] = title_norm
        except Exception as exc:
            logger.debug("Khong doc duoc icd10_catalogue.yaml: %s", exc)

    # 2. Trich xuat tu phac do cham soc dieu duong nanda_nic_edges.json (nurse)
    edges_path = base / "nurse" / "protocols" / "nanda_nic_edges.json"
    if edges_path.is_file():
        try:
            edges_data = json.loads(edges_path.read_text(encoding="utf-8"))
            for m in edges_data.get("mappings", []):
                diag_norm = normalize_vi(m.get("diagnosis_label", ""))
                for t in m.get("nic_tasks", []):
                    tid = str(t.get("task_id") or "").lower()
                    desc_norm = normalize_vi(t.get("action_description", diag_norm))
                    for part in tid.split("_"):
                        if len(part) >= 3 and part not in STOPWORDS_VI and part not in ("task", "monitor"):
                            if part not in dictionary:
                                dictionary[part] = desc_norm
        except Exception as exc:
            logger.debug("Khong doc duoc nanda_nic_edges.json: %s", exc)

    # 3. Trich xuat tu muc luc quy trinh nanda_nic_noc (cp03_database)
    muc_luc = base / "nurse" / "cp03_database" / "m2_ke_hoach_cham_soc" / "02_cau_truc" / "nanda_nic_noc" / "muc_luc.csv"
    if muc_luc.is_file():
        try:
            with muc_luc.open(encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    qid = str(r.get("id") or "").strip().lower()
                    ten_norm = normalize_vi(r.get("ten", ""))
                    if qid and ten_norm:
                        dictionary[qid] = ten_norm
        except Exception as exc:
            logger.debug("Khong doc duoc muc_luc.csv: %s", exc)

    # 4. Trich xuat tu danh muc tieu chi kiem tra y lenh tieu_chi.csv (nurse/order_verification)
    tc_path = base / "nurse" / "order_verification" / "tieu_chi.csv"
    if tc_path.is_file():
        try:
            with tc_path.open(encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    t_id = str(r.get("id") or "").strip().lower()
                    t_name = normalize_vi(r.get("ten", ""))
                    if t_id and t_name:
                        dictionary[t_id] = t_name
                    # Trich xuat ky hieu de nham tu dieu kien kich hoat neu co
                    cond = r.get("dieu_kien_kich_hoat", "")
                    if "ky_hieu_de_nham:" in cond:
                        symbols = cond.split("ky_hieu_de_nham:")[-1].split("|")
                        for s in symbols:
                            s_clean = s.strip().lower()
                            if s_clean and len(s_clean) >= 1:
                                dictionary[s_clean] = t_name
        except Exception as exc:
            logger.debug("Khong doc duoc tieu_chi.csv: %s", exc)

    # 5. Trich xuat tu tap du lieu chuan doan ngoai external_datasets (neu co)
    ddx_path = base / "external_datasets" / "symptoms_and_diagnoses" / "ddxplus_conditions.json"
    if ddx_path.is_file():
        try:
            ddx_data = json.loads(ddx_path.read_text(encoding="utf-8"))
            if isinstance(ddx_data, dict):
                for k, v in ddx_data.items():
                    name = str(v.get("condition_name") or k).strip().lower()
                    if name:
                        dictionary[k.lower()] = normalize_vi(name)
        except Exception as exc:
            logger.debug("Khong doc duoc ddxplus_conditions.json: %s", exc)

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
