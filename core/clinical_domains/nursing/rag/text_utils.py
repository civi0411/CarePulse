"""Chuan hoa tieng Viet y khoa va uy quyen khu PII cho pii_redactor dung chung cua CarePulse."""
from __future__ import annotations

import re
import unicodedata
from typing import Mapping

from core.infrastructure.governance.pii_redactor import pii_redactor

STOPWORDS_VI = frozenset({
    "va", "la", "cua", "cho", "nguoi", "benh", "cac", "nhung", "mot", "tai",
    "trong", "voi", "duoc", "can", "khi", "nhu", "the", "nao", "gi", "co",
    "khong", "de", "tu", "den", "ve", "sau", "truoc", "nay", "do", "bi",
    "thi", "hay", "hoac", "theo", "toi", "giup", "xin",
})

# Tu dien viet tat y khoa tieu chuan quoc te & bo y te (khong chua tu khoa tai lieu noi bo)
STANDARD_MEDICAL_ACRONYMS: dict[str, str] = {
    "copd": "benh phoi tac nghen man tinh",
    "pci": "can thiep dong mach vanh qua da",
    "nmct": "nhoi mau co tim",
    "dhst": "dau hieu sinh ton",
    "spo2": "do bao hoa oxy",
    "phcn": "phuc hoi chuc nang",
    "ksnk": "kiem soat nhiem khuan",
    "gdsk": "giao duc suc khoe",
    "bptnmt": "benh phoi tac nghen man tinh",
}

_TOKEN_RX = re.compile(r"[a-z0-9]+")
_EMAIL_RX = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.I)


def normalize_vi(text: str) -> str:
    """Bo dau tieng Viet, chuyen thuong va gop khoang trang."""
    raw = unicodedata.normalize("NFD", text or "")
    stripped = "".join(ch for ch in raw if unicodedata.category(ch) != "Mn")
    stripped = stripped.replace("đ", "d").replace("Đ", "D").lower()
    return re.sub(r"\s+", " ", stripped).strip()


def expand_medical_query(query: str, extra_acronyms: Mapping[str, str] | None = None) -> str:
    """Mo rong cac tu viet tat y khoa tieu chuan de tang do phu cho tim kiem."""
    norm = normalize_vi(query)
    mapping = dict(STANDARD_MEDICAL_ACRONYMS)
    if extra_acronyms:
        mapping.update(extra_acronyms)
    for acr, expansion in mapping.items():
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
