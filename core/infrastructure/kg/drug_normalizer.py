"""
Drug Normalizer: Chuẩn hóa tên thuốc thương mại (Brand Names) & Tên hoạt chất (Generic Names).
Hỗ trợ ánh xạ biệt dược thông dụng tại bệnh viện Việt Nam (Vinmec, Bạch Mai, Chợ Rẫy) sang mã ATC và hoạt chất chuẩn.
Nguồn dữ liệu chuẩn (SSOT): knowledge/shared_standards/drug_catalogue.yaml.
"""
from __future__ import annotations

import json
import logging
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml


def _load_catalogue_data() -> tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, str]]]:
    """Tải toàn bộ ánh xạ hoạt chất, biệt dược, tên tiếng Việt và mã ATC từ drug_catalogue.yaml."""
    name_lookup: Dict[str, Dict[str, Any]] = {}
    brand_lookup: Dict[str, Dict[str, str]] = {}
    try:
        cat_file = Path(__file__).resolve().parents[3] / "knowledge" / "shared_standards" / "drug_catalogue.yaml"
        if cat_file.exists():
            with open(cat_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                for d in data.get("drugs", []):
                    key = str(d.get("key") or "").lower().strip()
                    gen = d.get("generic_name") or d.get("key")
                    vn = d.get("vietnamese_name")
                    atc = d.get("atc_code")
                    cls_name = d.get("drug_class")
                    parts = list(d.get("ddinter_parts") or ([gen] if gen else []))

                    item_info = {
                        "key": key,
                        "generic": gen,
                        "vietnamese_name": vn,
                        "atc": atc,
                        "class": cls_name,
                        "ddinter_parts": parts,
                        "is_brand": False,
                    }

                    # Index by key and generic
                    if key:
                        name_lookup[key] = item_info
                        name_lookup[key.replace("-", " ")] = item_info
                    if gen:
                        name_lookup[DrugNormalizer.clean_name(gen)] = item_info
                    if vn:
                        name_lookup[DrugNormalizer.clean_name(vn)] = item_info

                    # Index by aliases
                    for a in d.get("aliases", []):
                        clean_a = DrugNormalizer.clean_name(str(a))
                        if clean_a:
                            name_lookup[clean_a] = item_info

                    # Index by brand names (gắn cờ is_brand = True)
                    for b in d.get("brand_names", []):
                        clean_b = DrugNormalizer.clean_name(str(b))
                        if clean_b:
                            brand_info = dict(item_info)
                            brand_info["is_brand"] = True
                            name_lookup[clean_b] = brand_info
                            brand_lookup[clean_b] = {"generic": gen, "atc": atc, "class": cls_name}

        # Nạp thêm từ điển biên dịch data/compiled_kb/qd5948_drug_map.json (phủ 255/255 thuốc QĐ 5948)
        compiled_file = Path(__file__).resolve().parents[3] / "data" / "compiled_kb" / "qd5948_drug_map.json"
        if compiled_file.exists():
            cdata = json.loads(compiled_file.read_text(encoding="utf-8")) or {}
            for d in cdata.get("drugs", []):
                key = str(d.get("key") or "").lower().strip()
                gen = d.get("generic_name") or key
                vn = d.get("vietnamese_name")
                atc = d.get("atc_code")
                cls_name = d.get("drug_class")
                item_info = {
                    "key": key,
                    "generic": gen,
                    "vietnamese_name": vn,
                    "atc": atc,
                    "class": cls_name,
                    "ddinter_parts": [gen] if gen else [key],
                    "is_brand": False,
                }
                for raw_alias in [d.get("raw_qd5948"), key, gen, *(d.get("aliases") or [])]:
                    if raw_alias:
                        clean_a = DrugNormalizer.clean_name(str(raw_alias))
                        if clean_a and clean_a not in name_lookup:
                            name_lookup[clean_a] = item_info
    except Exception as e:
        logging.getLogger("DrugNormalizer").debug("Could not load drug catalogue: %s", e)
    return name_lookup, brand_lookup


class DrugNormalizer:
    """Bộ chuẩn hóa tên thuốc đa năng theo chuẩn SSOT."""

    @staticmethod
    def strip_accents(text: str) -> str:
        """Loại bỏ dấu tiếng Việt để so khớp dễ dàng."""
        text = unicodedata.normalize("NFD", text)
        text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
        return unicodedata.normalize("NFC", text).replace("đ", "d").replace("Đ", "D")

    @classmethod
    @lru_cache(maxsize=4096)
    def clean_name(cls, raw_name: str) -> str:
        """Lọc bỏ liều lượng, dạng bào chế và ký tự đặc biệt."""
        cleaned = raw_name.lower().strip()
        cleaned = cls.strip_accents(cleaned)
        # Loại bỏ định lượng (500mg, 1g, 2ml, v.v.)
        cleaned = re.sub(r"\b\d+(\.\d+)?\s*(mg|g|mcg|ml|iu|ui|viên|goi|ong)\b", "", cleaned)
        # Loại bỏ ký tự phân tách dư thừa
        cleaned = re.sub(r"[\(\)\[\],]", " ", cleaned)
        return re.sub(r"\s+", " ", cleaned).strip()

    @classmethod
    @lru_cache(maxsize=4096)
    def normalize(cls, drug_name: str) -> Dict[str, Any]:
        """
        Chuẩn hóa tên thuốc đầu vào sang hoạt chất, mã ATC và nhóm điều trị.
        Trả về dict: {"original": ..., "normalized_query": ..., "generic_name": ..., "atc_code": ..., "drug_class": ..., "is_mapped": ...}
        """
        clean_key = cls.clean_name(drug_name)

        # 1. Tìm trực tiếp trong name_lookup
        if clean_key in NAME_LOOKUP:
            info = NAME_LOOKUP[clean_key]
            return {
                "original": drug_name,
                "normalized_query": clean_key,
                "key": info["key"],
                "generic_name": info["generic"],
                "vietnamese_name": info.get("vietnamese_name"),
                "atc_code": info["atc"],
                "drug_class": info["class"],
                "ddinter_parts": info["ddinter_parts"],
                "is_brand_mapped": info["is_brand"],
                "is_mapped": True,
            }

        # 2. Tìm theo tên dài nhất xuất hiện trong chuỗi (chống LASA, không fuzzy)
        for cand, pat in CANDIDATE_PATTERNS:
            # So khớp nếu cand là một từ hoặc cụm từ trọn vẹn trong clean_key
            if pat.search(clean_key):
                info = NAME_LOOKUP[cand]
                return {
                    "original": drug_name,
                    "normalized_query": clean_key,
                    "key": info["key"],
                    "generic_name": info["generic"],
                    "vietnamese_name": info.get("vietnamese_name"),
                    "atc_code": info["atc"],
                    "drug_class": info["class"],
                    "ddinter_parts": info["ddinter_parts"],
                    "is_brand_mapped": info["is_brand"],
                    "is_mapped": True,
                }

        # 3. Nếu không có trong danh mục
        return {
            "original": drug_name,
            "normalized_query": clean_key,
            "key": clean_key,
            "generic_name": drug_name.strip(),
            "vietnamese_name": None,
            "atc_code": None,
            "drug_class": None,
            "ddinter_parts": [drug_name.strip()],
            "is_brand_mapped": False,
            "is_mapped": False,
        }


# Tải dữ liệu ban đầu
NAME_LOOKUP, COMMON_BRAND_TO_GENERIC = _load_catalogue_data()
SORTED_CANDIDATES: List[str] = sorted(NAME_LOOKUP.keys(), key=len, reverse=True)
CANDIDATE_PATTERNS = [(cand, re.compile(rf"(?<![a-z0-9]){re.escape(cand)}(?![a-z0-9])")) for cand in SORTED_CANDIDATES]

# Singleton instance
drug_normalizer = DrugNormalizer()
