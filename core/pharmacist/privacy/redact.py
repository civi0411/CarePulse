"""Che định danh trước khi nội dung tới LLM hoặc bất cứ nơi nào có thể lưu lại.
THUỘC: module dược sĩ (core/pharmacist).
Ủy quyền cho engine thống nhất tại `core.governance.pii_redactor`.
"""
from __future__ import annotations

from core.infrastructure.governance.pii_redactor import RedactionResult, pii_redactor


def redact(text: str) -> RedactionResult:
    """Ủy quyền che định danh cho PIIRedactor trung tâm."""
    return pii_redactor.redact_clinical_text(text)
