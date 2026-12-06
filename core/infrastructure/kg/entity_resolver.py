"""Canonical Entity Resolver (SSOT cho Thuốc/ATC, LOINC, ICD-10 và CĐHA FIND_*)."""
from __future__ import annotations

import json
import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml

from core.domain.paraclinical import LOINCCanonicalResolver
from core.infrastructure.kg.drug_normalizer import DrugNormalizer

logger = logging.getLogger("CanonicalEntityResolver")
_ROOT = Path(__file__).resolve().parents[3]


@lru_cache(maxsize=1)
def _load_findings_index() -> Dict[str, Dict[str, Any]]:
    path = _ROOT / "knowledge" / "shared_standards" / "imaging_findings.yaml"
    idx: Dict[str, Dict[str, Any]] = {}
    if not path.exists():
        return idx
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    for item in data.get("findings", []):
        code = str(item.get("code") or "").strip().upper()
        if not code:
            continue
        idx[code] = item
    return idx


@lru_cache(maxsize=1)
def _load_icd10_who() -> Dict[str, Dict[str, Any]]:
    idx: Dict[str, Dict[str, Any]] = {}
    cat_path = _ROOT / "knowledge" / "shared_standards" / "icd10_catalogue.yaml"
    if cat_path.exists():
        cat_data = yaml.safe_load(cat_path.read_text(encoding="utf-8")) or {}
        for cat in cat_data.get("categories", []):
            for item in cat.get("codes", []):
                code = str(item.get("icd10") or "").strip().upper()
                if code:
                    idx[code] = {
                        "code": code,
                        "title": item.get("title_vi") or item.get("title") or item.get("title_en") or code,
                        "title_vi": item.get("title_vi") or item.get("title") or "",
                        "title_en": item.get("title_en") or "",
                        "category": cat.get("category", ""),
                    }
    path = _ROOT / "data" / "compiled_kb" / "icd10_who.json"
    if path.exists():
        raw = json.loads(path.read_text(encoding="utf-8")) or {}
        if isinstance(raw, list):
            for row in raw:
                if isinstance(row, dict):
                    code = str(row.get("code") or row.get("icd10") or "").strip().upper()
                    if code:
                        idx.setdefault(code, row)
        elif isinstance(raw, dict):
            for k, v in raw.items():
                code = str(k).strip().upper()
                if code:
                    idx.setdefault(code, v if isinstance(v, dict) else {"code": code, "title": str(v)})
    return idx


@lru_cache(maxsize=1)
def _load_loinc_code_map() -> Dict[str, str]:
    path = _ROOT / "knowledge" / "shared_standards" / "loinc_reference_catalogue.yaml"
    mapping: Dict[str, str] = {}
    if not path.exists():
        return mapping
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    for item in data.get("loinc_catalog", []):
        code = str(item.get("loinc") or "").strip()
        if not code:
            continue
        mapping[code.lower()] = code
        blob = f"{item.get('name_en', '')} {item.get('name_vi', '')}".lower()
        for tok in re.findall(r"[a-z0-9_]+", blob):
            if len(tok) >= 3 or tok in ("ph", "hb", "k", "na"):
                mapping.setdefault(tok, code)
        for paren in re.findall(r"\(([^)]+)\)", blob):
            for sub in re.split(r"[\s/\-,+]+", paren.strip()):
                s = re.sub(r"[^a-z0-9_]", "", sub)
                if s:
                    mapping.setdefault(s, code)
    # Bổ sung ánh xạ ngược qua aliases chuẩn của LOINCCanonicalResolver
    for alias, canon in getattr(LOINCCanonicalResolver, "ALIASES", {}).items():
        target_code = mapping.get(canon.lower()) or mapping.get(alias.lower())
        if target_code:
            mapping.setdefault(alias.lower(), target_code)
            mapping.setdefault(canon.lower(), target_code)
    return mapping


class CanonicalEntityResolver:
    """Bộ phân giải thực thể y khoa chuẩn hóa duy nhất cho toàn trục Data -> KG -> VectorDB -> LLM."""

    @staticmethod
    def resolve_drug(raw_name: str) -> Dict[str, Any]:
        return DrugNormalizer.normalize(raw_name)

    @staticmethod
    def resolve_drug_key(raw_name: str) -> Optional[str]:
        res = DrugNormalizer.normalize(raw_name)
        return res.get("key") if res.get("is_mapped") else None

    @staticmethod
    def resolve_loinc(code_or_name: str) -> str:
        return LOINCCanonicalResolver.to_canonical(code_or_name)

    @staticmethod
    def resolve_loinc_code(code_or_name: str) -> str:
        """Phân giải tên xét nghiệm hoặc viết tắt (wbc, pct, creat) sang mã LOINC chuẩn (6690-2, 33959-8...)."""
        raw = str(code_or_name or "").strip()
        if not raw:
            return ""
        lmap = _load_loinc_code_map()
        canon = LOINCCanonicalResolver.to_canonical(raw).lower()
        return lmap.get(raw.lower()) or lmap.get(canon) or raw

    @staticmethod
    def resolve_finding(code_or_text: str) -> Optional[Dict[str, Any]]:
        raw = str(code_or_text or "").strip()
        if not raw:
            return None
        findings = _load_findings_index()
        up = raw.upper()
        if up in findings:
            return findings[up]
        low = raw.lower()
        for code, item in findings.items():
            title = str(item.get("title_en") or "").lower()
            aliases = [str(a).lower() for a in (item.get("vi_aliases") or [])]
            if low == title or any(a and a in low for a in aliases):
                return item
        return None

    @staticmethod
    def resolve_icd10(code: str) -> Optional[Dict[str, Any]]:
        clean = str(code or "").strip().upper()
        if not clean:
            return None
        who = _load_icd10_who()
        if clean in who:
            val = who[clean]
            return val if isinstance(val, dict) else {"code": clean, "title": str(val)}
        return None

    @classmethod
    def extract_entities(cls, text: str) -> Dict[str, List[str]]:
        """Trích xuất mã thuốc chuẩn, ICD-10 và FIND_* từ văn bản tự do."""
        drugs: List[str] = []
        seen_d = set()
        for tok in re.findall(r"[a-zA-ZÀ-ỹ0-9_/-]{3,}(?:\s+[a-zA-ZÀ-ỹ0-9_/-]{3,})?", text or ""):
            res = DrugNormalizer.normalize(tok)
            if res.get("is_mapped") and res.get("key") and res["key"] not in seen_d:
                seen_d.add(res["key"])
                drugs.append(res["key"])
        icds = sorted(set(re.findall(r"\b[A-Z]\d{2}(?:\.\d{1,2})?\b", (text or "").upper())))
        f_codes = sorted(set(re.findall(r"\bFIND_[A-Z0-9_]+\b", (text or "").upper())))
        return {"canonical_drugs": drugs, "icd10_codes": icds, "finding_codes": f_codes}


entity_resolver = CanonicalEntityResolver()

