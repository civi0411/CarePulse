"""
Infrastructure Composition Root (Hexagonal Adapter Wiring & Domain Config Loader).
Nạp cấu hình YAML cho tầng Domain (giữ core/domain/ 0 I/O) và đăng ký các Adapter hạ tầng vào core.domain.ports.
"""
from __future__ import annotations

import logging
from pathlib import Path
import yaml

from core.domain.gates import configure_gates
from core.domain.ports import register_port
from core.domain.scoring import configure_scoring_criteria
from core.domain.timeline import configure_decay_rules

logger = logging.getLogger(__name__)
_ROOT = Path(__file__).resolve().parents[2]
_BOOTSTRAPPED = False


def _load_yaml_dict(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except Exception as exc:
        logger.warning("Failed loading config %s: %s", path, exc)
        return {}


def bootstrap_runtime(force: bool = False) -> None:
    """Nạp cấu hình thuần vào Domain và đăng ký toàn bộ Infrastructure adapters qua Ports."""
    global _BOOTSTRAPPED
    if _BOOTSTRAPPED and not force:
        return

    gates_raw = _load_yaml_dict(_ROOT / "config" / "gates.yaml")
    if gates_raw.get("gates"):
        configure_gates(gates_raw["gates"])

    criteria_raw = _load_yaml_dict(_ROOT / "knowledge" / "doctor" / "criteria" / "curb65_psi_criteria.yaml")
    if criteria_raw:
        configure_scoring_criteria(criteria_raw)

    decay_raw = _load_yaml_dict(_ROOT / "knowledge" / "shared_standards" / "loinc_decay_and_mar_invalidation.yaml")
    if decay_raw:
        configure_decay_rules(decay_raw)

    # Dùng factory động để tương thích với monkeypatch trong unit/integration tests
    def _vec_store():
        from core.infrastructure.vector import qdrant_store
        return qdrant_store.get_unified_vector_store()

    def _comp_retriever():
        from core.infrastructure import rag
        return rag.get_composite_hybrid_retriever()

    def _kill_switch():
        from core.infrastructure.governance.kill_switch import kill_switch
        return kill_switch

    def _kg_service():
        from core.infrastructure.kg.service import kg_service
        return kg_service

    def _drug_normalizer():
        from core.infrastructure.kg.drug_normalizer import drug_normalizer
        return drug_normalizer

    def _pii_redactor():
        from core.infrastructure.governance.pii_redactor import pii_redactor
        return pii_redactor

    def _prompt_guard():
        from core.infrastructure.governance.prompt_guard import prompt_guard
        return prompt_guard

    def _event_store():
        from core.infrastructure.events.store import event_store
        return event_store

    def _encounter_repo():
        from core.infrastructure.repositories import encounter_repository
        return encounter_repository

    def _llm_verifier():
        from core.infrastructure.llm.verifier import post_llm_verifier
        return post_llm_verifier

    def _identity_verifier():
        from core.infrastructure.governance.identity import HmacTokenVerifier
        return HmacTokenVerifier.from_env()

    def _fhir_mapper():
        from core.infrastructure.fhir.mapper import fhir_mapper
        return fhir_mapper

    def _fhir_validator():
        from core.infrastructure.fhir.validator import validate_fhir_resource
        return validate_fhir_resource

    register_port("vector_store", _vec_store)
    register_port("composite_retriever", _comp_retriever)
    register_port("kill_switch", _kill_switch)
    register_port("kg_service", _kg_service)
    register_port("drug_normalizer", _drug_normalizer)
    register_port("pii_redactor", _pii_redactor)
    register_port("prompt_guard", _prompt_guard)
    register_port("event_store", _event_store)
    register_port("encounter_repository", _encounter_repo)
    register_port("llm_verifier", _llm_verifier)
    register_port("identity_verifier", _identity_verifier)
    register_port("fhir_mapper", _fhir_mapper)
    register_port("fhir_validator", _fhir_validator)
    _BOOTSTRAPPED = True
