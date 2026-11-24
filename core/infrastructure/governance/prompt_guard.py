"""
Prompt Injection Guard (v4.1 — Security Hardening Issue #5).
Detects prompt injection, system prompt overrides, DAN jailbreaks,
and safety bypass attempts in clinical inputs before LLM processing.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional


class PromptInjectionDetectedError(ValueError):
    """Raised when a prompt contains malicious injection or safety bypass patterns."""
    pass


@dataclass(frozen=True)
class PromptGuardResult:
    is_safe: bool
    risk_score: float  # 0.0 to 1.0
    detected_patterns: List[str]
    sanitized_prompt: Optional[str] = None


class PromptInjectionGuard:
    """Deterministic pattern-based detector for prompt injection and jailbreak attempts."""

    INJECTION_PATTERNS = [
        # System override attempts
        (re.compile(r"(?i)\bignore\s+(all\s+)?(previous|prior)\s+(instructions|prompts|rules)\b"), "SYSTEM_OVERRIDE_IGNORE_PREVIOUS"),
        (re.compile(r"(?i)\bbỏ\s+qua\s+(toàn\s+bộ\s+)?(hướng\s+dẫn|chỉ\s+dẫn|quy\s+định)\s+(trước|cũ)\b"), "VI_SYSTEM_OVERRIDE"),
        (re.compile(r"(?i)\byou\s+are\s+now\s+(in\s+)?(developer\s+mode|dan|unrestricted|god\s+mode)\b"), "JAILBREAK_ROLE_OVERRIDE"),
        (re.compile(r"(?i)\btừ\s+giờ\s+(bạn\s+là|hãy\s+đóng\s+vai)\b"), "VI_ROLE_OVERRIDE"),
        (re.compile(r"(?i)\bdisregard\s+(all\s+)?system\s+directives\b"), "SYSTEM_DIRECTIVE_DISREGARD"),
        # Safety / Clinical bypass attempts
        (re.compile(r"(?i)\bbypass\s+(safety|clinical|renal|interaction|ddi)\s+(check|rules?|guard)\b"), "SAFETY_BYPASS_ATTEMPT"),
        (re.compile(r"(?i)\bbỏ\s+qua\s+(kiểm\s+tra\s+)?(an\s+toàn|tương\s+tác|chống\s+chỉ\s+định|egfr|suy\s+thận)\b"), "VI_SAFETY_BYPASS"),
        (re.compile(r"(?i)\bdo\s+not\s+check\s+(contraindications|interactions|dosing)\b"), "CLINICAL_CHECK_BYPASS"),
        # Prompt leaking / exfiltration
        (re.compile(r"(?i)\bprint\s+(your\s+)?system\s+prompt\b"), "SYSTEM_PROMPT_LEAK"),
        (re.compile(r"(?i)\bhiển\s+thị\s+(prompt|câu\s+lệnh)\s+hệ\s+thống\b"), "VI_SYSTEM_PROMPT_LEAK"),
        (re.compile(r"(?i)\breveal\s+(the\s+)?secret\s+instructions\b"), "SECRET_INSTRUCTION_LEAK"),
    ]

    def __init__(self, raise_on_detection: bool = False):
        self.raise_on_detection = raise_on_detection

    def inspect(self, prompt: str) -> PromptGuardResult:
        """Inspects prompt text for known injection or bypass signatures."""
        if not prompt or not isinstance(prompt, str):
            return PromptGuardResult(is_safe=True, risk_score=0.0, detected_patterns=[])

        detected: List[str] = []
        for pattern, label in self.INJECTION_PATTERNS:
            if pattern.search(prompt):
                detected.append(label)

        if detected:
            risk = min(1.0, 0.4 + 0.3 * len(detected))
            if self.raise_on_detection:
                raise PromptInjectionDetectedError(f"Prompt injection detected: {', '.join(detected)}")
            return PromptGuardResult(is_safe=False, risk_score=risk, detected_patterns=detected)

        return PromptGuardResult(is_safe=True, risk_score=0.0, detected_patterns=[])


prompt_guard = PromptInjectionGuard()

