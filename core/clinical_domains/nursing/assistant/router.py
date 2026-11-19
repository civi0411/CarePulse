"""Phân loại yêu cầu vào đúng module. Chạy SAU bộ lọc định danh."""
import re
from pathlib import Path
from typing import Literal
import yaml

from .careplan import extract, wants_plan
from .retrieval import Retriever
from .textnorm import fold

Intent = Literal["greeting", "lookup", "care_plan", "med_order", "out_of_scope"]


def _load_domain_keywords() -> list[str]:
    """Tải từ khóa chuyên môn từ knowledge/nurse/protocols/routing_keywords.yaml."""
    path = Path(__file__).resolve().parents[4] / "knowledge" / "nurse" / "protocols" / "routing_keywords.yaml"
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                return data.get("domain_keywords", [])
        except Exception:
            pass
    return []


_GREETING = re.compile(r"^\s*(xin\s+)?chào\b|^\s*(hello|hi)\b|bạn là ai|bạn làm được gì|bạn giúp được gì"
                       r"|bạn hỗ trợ (được )?gì|hướng dẫn sử dụng", re.IGNORECASE)
_EXPLICIT_PLAN = re.compile(r"kế hoạch chăm sóc|lập kế hoạch|chẩn đoán điều dưỡng|nanda|\bnic\b|\bnoc\b", re.IGNORECASE)
_EXPLICIT_ORDER = re.compile(r"kiểm tra y lệnh|kiểm tra đơn thuốc|rà soát y lệnh", re.IGNORECASE)
_ORDER_LINE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:mg|mcg|g|ml|đơn vị|UI|IU|U|viên|ống)\b.*"
                         r"(?:uống|tiêm|truyền|\bTM\b|\bTB\b|TDD|ngậm|khí dung)", re.IGNORECASE)
_HOW_QUESTION = re.compile(r"thế nào|ra sao|cần làm gì|làm gì|khi nào|bao lâu|bao nhiêu|mấy|có được|quy trình|quy định"
                           r"|hướng dẫn|cách\s|là gì|nào\?", re.IGNORECASE)
_SCORED = re.compile(r"(morse|braden|vas|nrs|spo2)\s*[:=]?\s*\d", re.IGNORECASE)
DOMAIN = _load_domain_keywords() or ["nguoi benh", "benh nhan", "dieu duong", "quy trinh", "quy dinh", "huong dan", "thuoc", "lieu", "y lenh",
          "cham soc", "cach ly", "tiem", "truyen", "nhiem khuan", "ve sinh tay", "rua tay", "nga", "loet", "catheter",
          "mau", "ppe", "khau trang", "sot", "dau", "benh", "kham", "dieu tri", "phong ngua", "nanda", "emr",
          "bac si", "xet nghiem", "ho hap", "sinh ton", "tre em", "phau thuat", "vet mo", "insulin", "suy tim", "copd"]


def in_domain(text: str) -> bool:
    q = f" {fold(text)} "
    return any(f" {k} " in q for k in DOMAIN)


def classify(text: str, retriever: Retriever) -> Intent:
    if _GREETING.search(text):
        return "greeting"
    if _EXPLICIT_ORDER.search(text) or (not _EXPLICIT_PLAN.search(text) and _ORDER_LINE.search(text)):
        return "med_order"
    if _EXPLICIT_PLAN.search(text):
        return "care_plan"
    confident = retriever.confident(retriever.search(text))
    how = bool(_HOW_QUESTION.search(text))
    if how and (confident or (in_domain(text) and not _SCORED.search(text))):
        return "lookup"
    if wants_plan(text, extract(text)):
        return "care_plan"
    if confident or in_domain(text):
        return "lookup"
    return "out_of_scope"
