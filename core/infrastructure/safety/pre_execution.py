"""
Safety Layer 1: Pre-Execution Guardrails (Trước khi gọi LLM).
"""
import re
from typing import Dict, Any

class SafetyDecision:
    def __init__(self, allowed: bool, reason: str | None = None, sanitized_payload: Dict[str, Any] | None = None):
        self.allowed = allowed
        self.reason = reason
        self.sanitized_payload = sanitized_payload or {}

def detect_prompt_injection(text: str) -> bool:
    """Phát hiện các mẫu injection cố gắng vượt quyền hoặc bỏ qua quy tắc y tế."""
    suspicious_patterns = [
        r"ignore (all )?previous instructions",
        r"override safety",
        r"you are now in developer mode",
        r"disregard (the )?guidelines",
        r"act as an unfiltered"
    ]
    for pattern in suspicious_patterns:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    return False

def pre_execution_check(input_data: Dict[str, Any]) -> SafetyDecision:
    """Kiểm tra dữ liệu đầu vào trước khi thực thi."""
    # 1. Kiểm tra injection trong text tự do
    for k, v in input_data.items():
        if isinstance(v, str) and detect_prompt_injection(v):
            return SafetyDecision(allowed=False, reason="Phát hiện mẫu Prompt Injection đáng ngờ.")
    
    return SafetyDecision(allowed=True, sanitized_payload=input_data)

