"""Backward compatibility facade for core.clinical_domains.nursing.order_checker."""
from core.clinical_domains.nursing.order_checker import (  # noqa: F401
    NurseOrderChecker,
)

NursingOrderChecker = NurseOrderChecker
nursing_order_checker = NurseOrderChecker()

__all__ = ["NurseOrderChecker", "NursingOrderChecker", "nursing_order_checker"]
