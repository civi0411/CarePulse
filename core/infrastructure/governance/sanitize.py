"""
HTML Sanitizer for Clinical Chat and Outputs (v4.1 — Security Hardening Issue #7).
Sanitizes raw text and LLM outputs to prevent XSS attacks when rendered in web UI.
"""
from __future__ import annotations

import html
from typing import Any, Dict, List, Union


def sanitize_html(text: str) -> str:
    """Escapes HTML entities in input string using Python standard library html.escape."""
    if not text or not isinstance(text, str):
        return "" if text is None else str(text)
    return html.escape(text, quote=True)


def sanitize_payload(obj: Union[str, Dict[str, Any], List[Any], Any]) -> Any:
    """Recursively sanitizes string fields in nested JSON payloads."""
    if isinstance(obj, str):
        return sanitize_html(obj)
    if isinstance(obj, dict):
        return {k: sanitize_payload(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize_payload(item) for item in obj]
    return obj

