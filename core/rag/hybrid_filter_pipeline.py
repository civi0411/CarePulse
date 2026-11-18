"""
Hybrid Filter Pipeline Facade.
Re-exports from `core.clinical_domains.doctor.hybrid_pipeline`.
"""
from core.clinical_domains.doctor.hybrid_pipeline import (
    DiagnosticCandidate,
    FilterContext,
    HybridFilterPipeline,
    HybridRAGFilterPipeline,
    get_hybrid_pipeline,
)

__all__ = [
    "DiagnosticCandidate",
    "FilterContext",
    "HybridFilterPipeline",
    "HybridRAGFilterPipeline",
    "get_hybrid_pipeline",
]
