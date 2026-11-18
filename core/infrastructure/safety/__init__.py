"""
Core Infrastructure Safety Package.
Consolidates pre-execution guardrails, post-generation checks, and post-commit audit monitoring.
"""
from core.infrastructure.safety.post_commit import audit_and_monitor
from core.infrastructure.safety.post_generation import (
    SafetyCheckResult,
    SafetyResult,
    post_generation_check,
)
from core.infrastructure.safety.pre_execution import (
    SafetyDecision,
    detect_prompt_injection,
    pre_execution_check,
)

__all__ = [
    "SafetyDecision",
    "detect_prompt_injection",
    "pre_execution_check",
    "SafetyCheckResult",
    "SafetyResult",
    "post_generation_check",
    "audit_and_monitor",
]

