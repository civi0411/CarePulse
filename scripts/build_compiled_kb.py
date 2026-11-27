"""Compile data/compiled_kb/qd5948_drug_map.json with SHA-256 checksum for 255/255 QĐ 5948 coverage."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
QD5948_PATH = REPO_ROOT / "data" / "pharmacist" / "lookup" / "qd5948_ccd.json"
CATALOGUE_PATH = REPO_ROOT / "knowledge" / "shared_standards" / "drug_catalogue.yaml"
OUT_PATH = REPO_ROOT / "data" / "compiled_kb" / "qd5948_drug_map.json"
ICD10_SRC = REPO_ROOT / "datasets" / "benchmarks" / "icd10_codes" / "icd10.json"
ICD10_OUT = REPO_ROOT / "data" / "compiled_kb" / "icd10_who.json"

# Chuẩn hóa đặc thù tên tiếng Việt / combo / dạng bào chế trong QĐ 5948 -> canonical key & generic INN
_SPECIAL_MAP: Dict[str, tuple[str, str, str]] = {
    "acid mefenamic": ("mefenamic-acid", "Mefenamic acid", "M01AG01"),
    "acid tranexamic": ("tranexamic-acid", "Tranexamic acid", "B02AA02"),
    "arsenic trioxid": ("arsenic-trioxide", "Arsenic trioxide", "L01XX27"),
    "artemether/lumefantrin": ("artemether-lumefantrine", "Artemether/Lumefantrine", "P01BF01"),
    "atazanavir/ritonavir": ("atazanavir-ritonavir", "Atazanavir/Ritonavir", "J05AR23"),
    "atazanavir/ritonavir (ritonavir)": ("atazanavir-ritonavir", "Atazanavir/Ritonavir", "J05AR23"),
    "calci clorid": ("calcium-chloride", "Calcium chloride", "B05XA07"),
    "calci glubionat": ("calcium-glubionate", "Calcium glubionate", "A12AA02"),
    "calci gluconat": ("calcium-gluconate", "Calcium gluconate", "A12AA03"),
    "cloroquin": ("chloroquine", "Chloroquine", "P01BA01"),
    "clorpromazin": ("chlorpromazine", "Chlorpromazine", "N05AA01"),
    "darunavir/ritonavir": ("darunavir-ritonavir", "Darunavir/Ritonavir", "J05AE10"),
    "darunavir/ritonavir (ritonavir)": ("darunavir-ritonavir", "Darunavir/Ritonavir", "J05AE10"),
    "dung dịch nuôi dưỡng đường tĩnh mạch chứa calci": ("iv-nutrition-calcium", "Parenteral nutrition with calcium", "B05BA10"),
    "ephedrin (sử dụng đường uống)": ("ephedrine", "Ephedrine", "R01AA03"),
    "grazoprevir/elbasvir": ("elbasvir-grazoprevir", "Elbasvir/Grazoprevir", "J05AP54"),
    "hydroxycloroquin": ("hydroxychloroquine", "Hydroxychloroquine", "P01BA02"),
    "hyoscin butylbromid": ("hyoscine-butylbromide", "Hyoscine butylbromide", "A03BB01"),
    "indinavir +/- ritonavir": ("indinavir-ritonavir", "Indinavir/Ritonavir", "J05AE02"),
    "indinavir/ritonavir (ritonavir)": ("indinavir-ritonavir", "Indinavir/Ritonavir", "J05AE02"),
    "ioxaglic natri/ioxaglic meglumin": ("ioxaglate", "Ioxaglate sodium/meglumine", "V08AB03"),
    "ioxitalamat natri/ioxitalamat meglumin": ("ioxitalamate", "Ioxitalamate sodium/meglumine", "V08AA05"),
    "levodopa/carbidopa +/- entacapon": ("levodopa-carbidopa-entacapone", "Levodopa/Carbidopa/Entacapone", "N04BA03"),
    "lopinavir/ritonavir": ("lopinavir-ritonavir", "Lopinavir/Ritonavir", "J05AR10"),
    "lopinavir/ritonavir (lopinavir)": ("lopinavir-ritonavir", "Lopinavir/Ritonavir", "J05AR10"),
    "lopinavir/ritonavir (ritonavir)": ("lopinavir-ritonavir", "Lopinavir/Ritonavir", "J05AR10"),
    "peginterferon-alpha (2a hoặc 2b)": ("peginterferon-alfa", "Peginterferon alfa", "L03AB10"),
    "phenylephrin (sử dụng đường uống)": ("phenylephrine", "Phenylephrine", "R01AB01"),
    "piperaquin/dihydroartemisinin (piperaquin)": ("dihydroartemisinin-piperaquine", "Dihydroartemisinin/Piperaquine", "P01BF05"),
    "pseudoephedrin (sử dụng đường uống)": ("pseudoephedrine", "Pseudoephedrine", "R01BA02"),
    "ringer lactat": ("ringer-lactate", "Ringer's lactate", "B05BB01"),
    "saquinavir +/- ritonavir": ("saquinavir-ritonavir", "Saquinavir/Ritonavir", "J05AE01"),
    "saquinavir/ritonavir": ("saquinavir-ritonavir", "Saquinavir/Ritonavir", "J05AE01"),
    "saquinavir/ritonavir (ritonavir)": ("saquinavir-ritonavir", "Saquinavir/Ritonavir", "J05AE01"),
    "sofosbuvir/ledipasvir (ledipasvir)": ("ledipasvir-sofosbuvir", "Ledipasvir/Sofosbuvir", "J05AP51"),
    "xanh methylen (sử dụng đường tiêm tĩnh mạch)": ("methylene-blue", "Methylthioninium chloride", "V03AB17"),
}


def _strip_accents(text: str) -> str:
    nfd = unicodedata.normalize("NFD", text)
    return "".join(c for c in nfd if unicodedata.category(c) != "Mn").replace("đ", "d").replace("Đ", "D")


def _infer_canonical(raw: str) -> tuple[str, str]:
    low = raw.strip().lower()
    if low in _SPECIAL_MAP:
        k, g, _ = _SPECIAL_MAP[low]
        return k, g
    clean = re.sub(r"\s*\([^)]*\)", "", low).strip()
    # Quy tắc INN Việt -> Anh cho tên thuốc lược bỏ 'e' cuối hoặc âm tiết đơn giản
    key = re.sub(r"[^a-z0-9\-/]+", "-", _strip_accents(clean)).strip("-")
    generic = clean.capitalize()
    return key, generic


def build_compiled_kb() -> Path:
    qd_data = json.loads(QD5948_PATH.read_text(encoding="utf-8"))
    pairs = qd_data.get("pairs", [])
    raw_names = sorted({p["a"].strip().lower() for p in pairs} | {p["b"].strip().lower() for p in pairs})

    cat_data = yaml.safe_load(CATALOGUE_PATH.read_text(encoding="utf-8")) or {}
    cat_lookup: Dict[str, Dict[str, Any]] = {}
    for d in cat_data.get("drugs", []):
        for alias in [d.get("key"), d.get("generic_name"), d.get("vietnamese_name"), *(d.get("aliases") or [])]:
            if alias:
                cat_lookup[str(alias).strip().lower()] = d

    entries = []
    for raw in raw_names:
        matched = cat_lookup.get(raw) or cat_lookup.get(raw + "e")
        if matched:
            key = str(matched.get("key") or raw).lower().strip()
            generic = str(matched.get("generic_name") or raw)
            vn = str(matched.get("vietnamese_name") or raw)
            atc = matched.get("atc_code")
            dclass = matched.get("drug_class")
        else:
            key, generic = _infer_canonical(raw)
            vn = raw.capitalize()
            atc = _SPECIAL_MAP[raw][2] if raw in _SPECIAL_MAP else None
            dclass = "Thuốc danh mục QĐ 5948/QĐ-BYT"

        entries.append({
            "raw_qd5948": raw,
            "key": key,
            "generic_name": generic,
            "vietnamese_name": vn,
            "atc_code": atc,
            "drug_class": dclass,
            "aliases": sorted({raw, key, generic.lower()}),
        })

    payload = {
        "schema_version": "1.0.0",
        "source_id": "S-BYT-5948-2021",
        "total_drugs": len(entries),
        "drugs": entries,
    }
    raw_bytes = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    payload["sha256"] = hashlib.sha256(raw_bytes).hexdigest()

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return OUT_PATH


def build_icd10_compiled_lookup() -> Path | None:
    """Compile normalized WHO ICD-10 lookup dictionary into data/compiled_kb/icd10_who.json."""
    if not ICD10_SRC.is_file():
        return None
    raw = json.loads(ICD10_SRC.read_text(encoding="utf-8"))
    cleaned: list[dict[str, str]] = []
    for item in raw:
        code = str(item.get("code") or "").strip().upper()
        name = re.sub(r"\s+", " ", str(item.get("name_en") or "")).strip()
        # Deduplicate repeated halves ("Cholera ...  Cholera ...") if identical
        half = len(name) // 2
        if len(name) > 8 and len(name) % 2 == 1 and name[half] == " " and name[:half] == name[half + 1:]:
            name = name[:half]
        if code:
            cleaned.append({"code": code, "name_en": name})
    ICD10_OUT.parent.mkdir(parents=True, exist_ok=True)
    ICD10_OUT.write_text(json.dumps(cleaned, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return ICD10_OUT


if __name__ == "__main__":
    out = build_compiled_kb()
    print(f"Built {out}")
    icd_out = build_icd10_compiled_lookup()
    if icd_out:
        print(f"Built {icd_out}")

