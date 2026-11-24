"""Chốt chặn nội dung (OWASP LLM Top 10): lọc định danh và thẻ HTML ở đầu ra, hậu kiểm ý trả lời với nguồn."""
import re

from core.infrastructure.governance.pii_redactor import pii_redactor
from core.infrastructure.governance.sanitize import sanitize_html

from .textnorm import fold

TAG = re.compile(r"<[^>]{1,200}>")


def sanitize_output(value):
    """LLM02 + LLM05: mọi chuỗi trả về giao diện là văn bản thuần, đã lọc định danh và HTML an toàn."""
    if isinstance(value, str):
        if not value:
            return value
        cleaned = TAG.sub("", value)
        scrubbed = pii_redactor.scrub(cleaned).text
        return sanitize_html(scrubbed)
    if isinstance(value, list):
        return [sanitize_output(v) for v in value]
    if isinstance(value, dict):
        return {k: sanitize_output(v) for k, v in value.items()}
    return value


def grounded(point: str, source_texts: list[str], threshold: float = 0.9) -> bool:
    """LLM09: ý trả lời phải nằm trong đoạn nguồn; không khớp thì bỏ."""
    p = fold(point)
    if not p:
        return False
    src = " ".join(fold(s) for s in source_texts)
    if p in src:
        return True
    words = [w for w in p.split() if len(w) > 2]
    return bool(words) and sum(w in src.split() for w in words) / len(words) >= threshold
