"""
Safety Layer 2: Post-Generation Guardrails (Sau khi AI sinh output, trước khi ghi FHIR).
"""
from typing import Dict, Any, List

class SafetyCheckResult:
    def __init__(self, is_hard_block: bool = False, is_warning: bool = False, message: str = ""):
        self.is_hard_block = is_hard_block
        self.is_warning = is_warning
        self.message = message

class SafetyResult:
    def __init__(self, status: str, hard_blocks: List[str] | None = None, warnings: List[str] | None = None, human_review_required: bool = False):
        self.status = status  # "ok", "warning", "blocked"
        self.hard_blocks = hard_blocks or []
        self.warnings = warnings or []
        self.human_review_required = human_review_required

def post_generation_check(agent_output: Dict[str, Any], safety_checks: List[SafetyCheckResult]) -> SafetyResult:
    hard_blocks = [c.message for c in safety_checks if c.is_hard_block]
    warnings = [c.message for c in safety_checks if c.is_warning]

    if hard_blocks:
        return SafetyResult(
            status="blocked",
            hard_blocks=hard_blocks,
            warnings=warnings,
            human_review_required=True
        )
    
    if warnings:
        return SafetyResult(
            status="warning",
            warnings=warnings,
            human_review_required=True
        )

    return SafetyResult(status="ok")

