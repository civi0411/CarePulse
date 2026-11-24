"""
Core Infrastructure Vector Package — Unified Qdrant Local Store for CarePulse.
Replaces fragmented FAISS and separate silos with 1 local Qdrant instance.
"""

from .qdrant_store import UnifiedQdrantStore, get_unified_vector_store

__all__ = ["UnifiedQdrantStore", "get_unified_vector_store"]

