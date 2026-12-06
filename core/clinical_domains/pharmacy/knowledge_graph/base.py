"""Phần dùng chung của đồ thị tri thức dược sĩ: thư mục dữ liệu, chuẩn hóa chữ, danh mục ICD-10.

Chuyển từ repo vinmec-health-insurance-alert (commit f34ef98). Bên đó `normalize` và từ điển ICD-10 nằm ở
backend/services/rules.py và backend/resources/data.json của ứng dụng BHYT; ở đây chỉ giữ đúng phần đồ thị cần:
`normalize`, `leading_words` (ai_service/orders.py) và trường icd10, tách ra datasets/Danh_muc_ICD10.json.
"""
import json
import re
import unicodedata
from functools import lru_cache

from core.clinical_domains.pharmacy.common.env import ROOT, get

# Thư mục dữ liệu (resources/ của ai_service cũ): datasets/, indications.json, clinical_rules.json, renal_dosing.json.
RESOURCES_ROOT = ROOT / (get("PHARMACIST_KG_DIR") or "data/pharmacist/kg")


def normalize(value):
    value = unicodedata.normalize("NFD", str(value))
    value = re.sub(r"[̀-ͯ]", "", value).replace("đ", "d").replace("Đ", "D")
    return re.sub(r"\s+", " ", value.lower().replace("*", "")).strip()


def leading_words(text):
    words = []
    for word in text.split():
        if word[0].isdigit() or word.startswith(("(", ".(")):
            break
        words.append(word)
    return " ".join(words).strip(" .,")


@lru_cache(maxsize=1)
def icd10():
    """Mã ICD-10 → tên tiếng Việt (15.835 mã)."""
    return json.loads((RESOURCES_ROOT / "datasets" / "Danh_muc_ICD10.json").read_text(encoding="utf-8"))["icd10"]
