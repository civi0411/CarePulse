"""
Drug Normalizer: Chuẩn hóa tên thuốc thương mại (Brand Names) & Tên hoạt chất (Generic Names).
Hỗ trợ ánh xạ biệt dược thông dụng tại bệnh viện Việt Nam (Vinmec, Bạch Mai, Chợ Rẫy) sang mã ATC và hoạt chất chuẩn.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Dict, Optional, Tuple
import yaml


def _load_catalogue_brands() -> Dict[str, Dict[str, str]]:
    """Tải bảng ánh xạ biệt dược từ knowledge/shared_standards/drug_catalogue.yaml."""
    brands: Dict[str, Dict[str, str]] = {}
    try:
        cat_file = Path(__file__).resolve().parents[3] / "knowledge" / "shared_standards" / "drug_catalogue.yaml"
        if cat_file.exists():
            with open(cat_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                for d in data.get("drugs", []):
                    gen = d.get("generic_name") or d.get("key")
                    atc = d.get("atc_code")
                    cls_name = d.get("drug_class")
                    for b in d.get("brand_names", []):
                        brands[b.lower()] = {"generic": gen, "atc": atc, "class": cls_name}
    except Exception:
        pass
    return brands


# Bảng ánh xạ biệt dược thông dụng sang hoạt chất gốc (Generic) và mã ATC
COMMON_BRAND_TO_GENERIC: Dict[str, Dict[str, str]] = _load_catalogue_brands() or {
    # Kháng sinh
    "augmentin": {"generic": "Amoxicillin/Clavulanate", "atc": "J01CR02", "class": "Kháng sinh nhóm Penicillin kết hợp"},
    "klamentin": {"generic": "Amoxicillin/Clavulanate", "atc": "J01CR02", "class": "Kháng sinh nhóm Penicillin kết hợp"},
    "curam": {"generic": "Amoxicillin/Clavulanate", "atc": "J01CR02", "class": "Kháng sinh nhóm Penicillin kết hợp"},
    "zithromax": {"generic": "Azithromycin", "atc": "J01FA10", "class": "Kháng sinh nhóm Macrolid"},
    "cravit": {"generic": "Levofloxacin", "atc": "J01MA12", "class": "Kháng sinh nhóm Fluoroquinolone"},
    "tavanic": {"generic": "Levofloxacin", "atc": "J01MA12", "class": "Kháng sinh nhóm Fluoroquinolone"},
    "ciprobay": {"generic": "Ciprofloxacin", "atc": "J01MA02", "class": "Kháng sinh nhóm Fluoroquinolone"},
    "zinnat": {"generic": "Cefuroxime", "atc": "J01DC02", "class": "Kháng sinh Cephalosporin thế hệ 2"},
    "rocephin": {"generic": "Ceftriaxone", "atc": "J01DD04", "class": "Kháng sinh Cephalosporin thế hệ 3"},
    "tienam": {"generic": "Imipenem/Cilastatin", "atc": "J01DH51", "class": "Kháng sinh Carbapenem"},
    "meronem": {"generic": "Meropenem", "atc": "J01DH02", "class": "Kháng sinh Carbapenem"},

    # Tim mạch & Chống đông
    "sintrom": {"generic": "Acenocoumarol", "atc": "B01AA07", "class": "Thuốc kháng vitamin K"},
    "coumadin": {"generic": "Warfarin", "atc": "B01AA03", "class": "Thuốc kháng vitamin K"},
    "xarelto": {"generic": "Rivaroxaban", "atc": "B01AF01", "class": "Thuốc chống đông đường uống trực tiếp (DOAC)"},
    "eliquis": {"generic": "Apixaban", "atc": "B01AF02", "class": "Thuốc chống đông đường uống trực tiếp (DOAC)"},
    "plavix": {"generic": "Clopidogrel", "atc": "B01AC04", "class": "Thuốc chống kết tập tiểu cầu"},
    "aspirin": {"generic": "Acetylsalicylic acid", "atc": "B01AC06", "class": "Thuốc chống kết tập tiểu cầu / NSAID"},
    "concor": {"generic": "Bisoprolol", "atc": "C07AB07", "class": "Thuốc chẹn beta"},
    "betaloc": {"generic": "Metoprolol", "atc": "C07AB02", "class": "Thuốc chẹn beta"},
    "lipitor": {"generic": "Atorvastatin", "atc": "C10AA05", "class": "Thuốc hạ lipid máu nhóm Statin"},
    "crestor": {"generic": "Rosuvastatin", "atc": "C10AA07", "class": "Thuốc hạ lipid máu nhóm Statin"},
    "coversyl": {"generic": "Perindopril", "atc": "C09AA04", "class": "Thuốc ức chế men chuyển (ACEi)"},
    "norvasc": {"generic": "Amlodipine", "atc": "C08CA01", "class": "Thuốc chẹn kênh calci (CCB)"},

    # Giảm đau - Hạ sốt - Kháng viêm
    "panadol": {"generic": "Paracetamol", "atc": "N02BE01", "class": "Thuốc giảm đau hạ sốt"},
    "efferalgan": {"generic": "Paracetamol", "atc": "N02BE01", "class": "Thuốc giảm đau hạ sốt"},
    "hapacol": {"generic": "Paracetamol", "atc": "N02BE01", "class": "Thuốc giảm đau hạ sốt"},
    "voltaren": {"generic": "Diclofenac", "atc": "M01AB05", "class": "Thuốc kháng viêm không steroid (NSAID)"},
    "medrol": {"generic": "Methylprednisolone", "atc": "H02AB04", "class": "Corticosteroid toàn thân"},

    # Hô hấp & Tiêu hóa
    "ventolin": {"generic": "Salbutamol", "atc": "R03AC02", "class": "Thuốc giãn phế quản beta-2 agonist"},
    "seretide": {"generic": "Salmeterol/Fluticasone", "atc": "R03AK06", "class": "Corticosteroid khí dung kết hợp LABA"},
    "nexium": {"generic": "Esomeprazole", "atc": "A02BC05", "class": "Thuốc ức chế bơm proton (PPI)"},
    "losec": {"generic": "Omeprazole", "atc": "A02BC01", "class": "Thuốc ức chế bơm proton (PPI)"},
}


class DrugNormalizer:
    """Bộ chuẩn hóa tên thuốc đa năng."""

    @staticmethod
    def strip_accents(text: str) -> str:
        """Loại bỏ dấu tiếng Việt để so khớp dễ dàng."""
        text = unicodedata.normalize("NFD", text)
        text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
        return unicodedata.normalize("NFC", text).replace("đ", "d").replace("Đ", "D")

    @classmethod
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
    def normalize(cls, drug_name: str) -> Dict[str, Optional[str]]:
        """
        Chuẩn hóa tên thuốc đầu vào sang hoạt chất, mã ATC và nhóm điều trị.
        Trả về dict: {"original": ..., "normalized_query": ..., "generic_name": ..., "atc_code": ..., "drug_class": ...}
        """
        clean_key = cls.clean_name(drug_name)

        # 1. Tìm trực tiếp theo brand name đã định nghĩa
        for brand, info in COMMON_BRAND_TO_GENERIC.items():
            if brand in clean_key:
                return {
                    "original": drug_name,
                    "normalized_query": clean_key,
                    "generic_name": info["generic"],
                    "atc_code": info["atc"],
                    "drug_class": info["class"],
                    "is_brand_mapped": True
                }

        # 2. Nếu tên đầu vào đã là Generic Name hoặc không có trong bảng biệt dược
        return {
            "original": drug_name,
            "normalized_query": clean_key,
            "generic_name": drug_name.strip(),
            "atc_code": None,
            "drug_class": None,
            "is_brand_mapped": False
        }


# Singleton instance
drug_normalizer = DrugNormalizer()

