"""Backward compatibility facade for core.clinical_domains.nursing.care_plan_kb."""
from core.clinical_domains.nursing.care_plan_kb import (  # noqa: F401
    CarePlanKnowledgeBase,
    care_plan_kb,
)

__all__ = ["care_plan_kb", "CarePlanKnowledgeBase"]
