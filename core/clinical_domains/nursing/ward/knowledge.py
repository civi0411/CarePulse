"""Nạp tri thức cho luồng theo người bệnh (chỉ đọc từ knowledge/, không sinh mã mới).

Mọi mã ICD-10, LOINC, source_id đều lấy từ các file dưới đây; code ở core/ward chỉ tra cứu.
"""
import csv
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "knowledge").exists()), Path(__file__).resolve().parents[4])
K = ROOT / "knowledge"
PATHWAY_FILE = K / "doctor" / "cap_clinical_pathway.yaml"
GUIDELINE_FILE = K / "doctor" / "guidelines" / "cap_guideline_byt.yaml"


def _yaml(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


@lru_cache(maxsize=1)
def sources() -> dict[str, dict]:
    src_file = (K / "shared_standards" / "sources.yaml") if (K / "shared_standards" / "sources.yaml").exists() else (K / "sources.yaml")
    return {s["id"]: s for s in _yaml(src_file).get("sources", [])}


@lru_cache(maxsize=1)
def icd10() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for cat in _yaml(K / "shared_standards" / "icd10_catalogue.yaml").get("categories", []):
        for c in cat.get("codes", []):
            # Danh mục mới dùng title_vi/title_en; giữ khóa "title" cho mọi chỗ đọc cũ
            out[c["icd10"]] = {**c, "title": c.get("title") or c.get("title_vi") or c.get("title_en", ""), "category": cat.get("category", "")}
    return out


@lru_cache(maxsize=1)
def lab_ranges() -> dict[str, dict]:
    """Khoảng tham chiếu xét nghiệm: lab_reference_ranges.yaml, bổ sung mã còn thiếu từ loinc_reference_catalogue.yaml."""
    out = {r["loinc"]: r for r in _yaml(K / "shared_standards" / "lab_reference_ranges.yaml").get("ranges", [])}
    path = K / "shared_standards" / "loinc_reference_catalogue.yaml"
    if path.exists():
        with open(path, encoding="utf-8") as f:
            cat = yaml.safe_load(f) or []
        rows = cat if isinstance(cat, list) else next((v for v in cat.values() if isinstance(v, list)), [])
        for r in rows:
            if not isinstance(r, dict) or not r.get("loinc") or r["loinc"] in out:
                continue
            b = r.get("clinical_bounds") or {}
            out[r["loinc"]] = {"loinc": r["loinc"], "display": r.get("name_vi") or r.get("name_en") or r["loinc"], "unit": r.get("unit", ""),
                               "normal_min": b.get("normal_min"), "normal_max": b.get("normal_max"),
                               "clinical_interpretation": r.get("clinical_rationale", "")}
    return out


@lru_cache(maxsize=1)
def pathways() -> dict[str, dict]:
    """Phác đồ theo ngày, khóa theo mã ICD-10. Hiện kho chỉ có phác đồ viêm phổi cộng đồng (J18.9)."""
    p = _yaml(PATHWAY_FILE)
    return {p["condition_code"]: p} if p.get("condition_code") else {}


@lru_cache(maxsize=1)
def interactions() -> list[dict]:
    return _yaml(K / "pharmacist" / "drug_interactions.yaml").get("interactions", [])


@lru_cache(maxsize=1)
def renal_rules() -> list[dict]:
    return _yaml(K / "pharmacist" / "renal_adjustments.yaml").get("adjustments", [])


@lru_cache(maxsize=1)
def allergy_taxonomy() -> tuple[dict[str, str], list[dict]]:
    data = _yaml(K / "pharmacist" / "allergy_taxonomy.yaml")
    classes = {c["drug"]: c["drug_class"] for c in data.get("classes", [])}
    return classes, data.get("cross_reactions", [])


@lru_cache(maxsize=1)
def high_alert() -> list[dict]:
    p = K / "pharmacist" / "high_alert_medications.csv"
    if not p.exists():
        p = K / "pharmacist" / "thuoc_nguy_co_cao.csv"
    return _csv(p)


@lru_cache(maxsize=1)
def look_alike() -> list[dict]:
    p = K / "pharmacist" / "lasa_medications.csv"
    if not p.exists():
        p = K / "pharmacist" / "thuoc_de_nham.csv"
    return _csv(p)


def source_brief(source_id: str) -> dict:
    s = sources().get(source_id)
    if not s:
        return {"id": source_id, "title": source_id, "known": False}
    return {"id": source_id, "title": s.get("title", ""), "ref": s.get("reference_code", ""), "issuer": s.get("issuing_body", ""),
            "year": s.get("year"), "scope": s.get("scope", ""), "access": s.get("access"), "known": True}
