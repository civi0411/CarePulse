"""
Clinical NLP Facade.
Re-exports from `core.clinical_domains.doctor.nlp`.
"""
from core.clinical_domains.doctor.nlp import (
    ClinicalNLPExtractor,
    ClinicalNLPResult,
    ExtractedEntity,
    NLPResult,
    clinical_nlp_extractor,
)

__all__ = [
    "ClinicalNLPExtractor",
    "clinical_nlp_extractor",
    "ClinicalNLPResult",
    "ExtractedEntity",
    "NLPResult",
]
