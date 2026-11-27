"""Knowledge Graph Block Loaders Package (Clean OOP)."""
from core.infrastructure.kg.loaders.base import IKGBlockLoader
from core.infrastructure.kg.loaders.disease_card_loader import DiseaseCardGuidelineLoader
from core.infrastructure.kg.loaders.integrity_finalizer import GraphIntegrityFinalizer
from core.infrastructure.kg.loaders.nursing_loader import NursingKGLoader
from core.infrastructure.kg.loaders.order_set_loader import OrderSetKGLoader
from core.infrastructure.kg.loaders.paraclinical_loader import ParaclinicalTriggerLoader
from core.infrastructure.kg.loaders.pharmacy_loader import PharmacyKGLoader
from core.infrastructure.kg.loaders.symptom_loader import SymptomEvidenceLoader
from core.infrastructure.kg.loaders.syndrome_archetype_loader import SyndromeArchetypeKGLoader
from core.infrastructure.kg.loaders.taxonomy_loader import TaxonomyAndSyndromeLoader

__all__ = [
    "IKGBlockLoader",
    "TaxonomyAndSyndromeLoader",
    "SymptomEvidenceLoader",
    "ParaclinicalTriggerLoader",
    "DiseaseCardGuidelineLoader",
    "PharmacyKGLoader",
    "NursingKGLoader",
    "OrderSetKGLoader",
    "SyndromeArchetypeKGLoader",
    "GraphIntegrityFinalizer",
]
