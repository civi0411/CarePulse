"""
Application Layer Facades (Clean Architecture Presentation -> Application Boundary).
Tất cả FastAPI routers gọi qua lớp Facade này thay vì import trực tiếp `core.clinical_domains` hay `core.infrastructure`.
"""
from __future__ import annotations

import logging
from typing import Any

from core.agents.clinical_facades_roles import (
    CarePlanFacade,
    NurseAssistantFacade,
    PharmacistFacade,
)
from core.clinical_domains.alert_fatigue_policy import alert_fatigue_policy
from core.clinical_domains.doctor.nlp import clinical_nlp_extractor
from core.clinical_domains.nursing.ward.orders import OrderError
from core.clinical_domains.nursing.ward.service import ward
from core.clinical_domains.pharmacy.safety_grid import safety_grid
from core.domain.ports import resolve_port
from core.infrastructure.fhir.cds_hooks import cds_hooks_service
from core.infrastructure.repositories.idempotency_store import IdempotencyStore

log = logging.getLogger("ClinicalFacades")


def create_idempotency_store(ttl_seconds: float = 300.0) -> IdempotencyStore:
    return IdempotencyStore(ttl_seconds=ttl_seconds)


class SafetyFacade:
    """Application Facade cho Phanh An toàn Dược & HL7 CDS Hooks 2.0."""

    def check(
        self,
        proposed_drug: str,
        active_meds: list[str],
        egfr: float | None = None,
        allergies: list[str] | None = None,
    ) -> dict:
        drug_check = safety_grid.check_drug_safety(proposed_drug=proposed_drug, active_meds=active_meds, egfr=egfr)
        allergy_check = safety_grid.check_allergy(drug=proposed_drug, allergies=allergies or [])
        raw_alerts: list[dict[str, Any]] = []
        for hb in drug_check.get("hard_blocks", []):
            raw_alerts.append({"severity": "CRITICAL", "message": hb.get("mechanism") or hb.get("message") or hb.get("action") or str(hb), "category": "DRUG_SAFETY", "is_hard_stop": True})
        for w in drug_check.get("warnings", []):
            raw_alerts.append({"severity": "MAJOR" if any(k in str(w).lower() for k in ("chỉnh liều", "egfr", "suy thận")) else "MODERATE", "message": w.get("mechanism") or w.get("action") or str(w), "category": "DRUG_SAFETY"})
        for b in allergy_check.get("blocks", []):
            raw_alerts.append({"severity": "CRITICAL", "message": b.get("message") or str(b), "category": "ALLERGY", "is_hard_stop": True})
        for w in allergy_check.get("warnings", []):
            raw_alerts.append({"severity": "MAJOR", "message": w.get("message") or str(w), "category": "ALLERGY"})
        triaged = alert_fatigue_policy.triage_alerts(raw_alerts)
        return {
            "drug_safety": drug_check,
            "allergy_safety": allergy_check,
            "is_safe_to_prescribe": drug_check["safe"] and allergy_check["safe"],
            "triaged_alerts": triaged.model_dump(),
        }

    def cds_discovery(self) -> dict:
        return cds_hooks_service.discovery()

    def cds_order_select(self, request: dict) -> dict:
        return cds_hooks_service.handle_order_select(request)


class KGFacade:
    """Application Facade cho Knowledge Graph Explorer."""

    @property
    def _kg(self):
        return resolve_port("kg_service")

    def stats(self) -> dict:
        return self._kg.get_stats()

    def search_nodes(self, query: str = "", node_type: str | None = None, limit: int = 20) -> list:
        return self._kg.search_nodes(query=query, node_type=node_type, limit=limit)

    def node_details(self, node_id: str) -> dict | None:
        return self._kg.get_node_details(node_id)

    def subgraph(self, focus: str | None = None, depth: int = 1, max_nodes: int = 40) -> dict:
        return self._kg.get_subgraph(focus_node=focus, depth=depth, max_nodes=max_nodes)

    def patient_subgraph(self, **kwargs: Any) -> dict:
        return self._kg.get_patient_clinical_subgraph(**kwargs)

    def iv_incompatibility(self, drug_a: str, drug_b: str, age_days: int | None = None) -> list:
        return self._kg.check_iv_incompatibility(drug_a=drug_a, drug_b=drug_b, age_days=age_days)

    def lactation_risk(self, drug_name: str) -> dict | None:
        return self._kg.get_lactation_safety(drug_name)

    def hub_cluster(self, icd_code: str) -> dict:
        return self._kg.get_hub_and_cluster_for_condition(icd_code)

    def nanda_plan(self, nanda_id: str) -> dict | None:
        return self._kg.get_nanda_care_plan(nanda_id)

    def contraindicated(self, drug_name: str) -> list:
        return self._kg.get_byt_5948_contraindications(drug_name)


class NLPFacade:
    """Application Facade cho Medical NegEx NLP."""

    def extract(self, text: str) -> dict:
        res = clinical_nlp_extractor.extract(text)
        return {
            "raw_text": text,
            "positive_symptoms": res.positive_symptoms,
            "negated_symptoms": res.negated_symptoms,
            "positive_antecedents": res.positive_antecedents,
            "entities": [
                {
                    "raw_term": e.raw_term, "canonical_id": e.canonical_id, "evidence_code": e.evidence_code,
                    "is_negated": e.is_negated, "duration": e.duration, "severity": e.severity, "confidence": e.confidence,
                }
                for e in res.entities
            ],
        }


def warmup_clinical_core() -> None:
    """Nạp sẵn KG, DrugNormalizer và cache Làn 1 ở nền để người dùng đầu tiên không bị trễ cold-start."""
    try:
        from core.agents.ward_coordinator import ward_coordinator

        _ = resolve_port("kg_service").graph
        resolve_port("drug_normalizer").normalize("ceftriaxone")
        try:
            vstore = resolve_port("vector_store")
            _ = vstore.retrieval_mode
        except Exception as exc:
            log.debug("Vector store warm-up skipped: %s", exc)
        for item in ward.list_cases():
            cid = item["id"]
            ward_coordinator.enrich_case_record(ward.case(cid), ward.record(cid), ward.sheets[cid])
    except Exception as exc:
        log.warning("Background warm-up skipped: %s", exc)


class EncounterFacade:
    """Application Facade cho EMR Encounter Repository & FHIR R4."""

    @property
    def _repo(self):
        return resolve_port("encounter_repository")

    def list_encounters(self, limit: int = 50, encounter_type: str | None = None) -> list:
        encs = self._repo.list_encounters(limit=limit)
        return [e for e in encs if e.encounter_type == encounter_type.lower()] if encounter_type else encs

    def get_by_patient_id(self, patient_id: str) -> list:
        return self._repo.get_by_patient_id(patient_id)

    def get_by_id(self, encounter_id: str):
        return self._repo.get_by_id(encounter_id)

    def ingest_fhir(self, bundle: dict) -> tuple[Any, list]:
        errors = resolve_port("fhir_validator")(bundle)
        if errors:
            return None, errors
        enc = resolve_port("fhir_mapper").fhir_bundle_to_encounter(bundle)
        self._repo.save(enc)
        return enc, []

    def export_fhir(self, encounter: Any) -> dict:
        return resolve_port("fhir_mapper").encounter_to_fhir_bundle(encounter)


class SystemFacade:
    """Application Facade cho Event Store & Kill Switch Governance."""

    def query_events(self, aggregate_id: str | None = None, event_type: str | None = None) -> list:
        store = resolve_port("event_store")
        return store.get_by_aggregate(aggregate_id) if aggregate_id else store.query(event_type=event_type)

    def get_kill_switches(self) -> dict:
        ks = resolve_port("kill_switch")
        return {"switches": ks.get_all_switches(), "audit_trail": ks.get_audit_trail()}

    def set_kill_switch(self, feature_name: str, enabled: bool, updated_by: str, reason: str) -> bool:
        return resolve_port("kill_switch").set_switch(
            feature_name=feature_name, enabled=enabled, updated_by=updated_by, reason=reason,
        )

    def is_experimental_rd_enabled(self) -> bool:
        return resolve_port("kill_switch").is_enabled("enable_experimental_rd")

    def is_feature_enabled(self, feature_name: str) -> bool:
        return resolve_port("kill_switch").is_enabled(feature_name)


nurse_assistant_facade = NurseAssistantFacade()
pharmacist_facade = PharmacistFacade()
care_plan_facade = CarePlanFacade()
safety_facade = SafetyFacade()
kg_facade = KGFacade()
nlp_facade = NLPFacade()
encounter_facade = EncounterFacade()
system_facade = SystemFacade()

__all__ = [
    "OrderError", "ward", "create_idempotency_store", "warmup_clinical_core",
    "nurse_assistant_facade", "pharmacist_facade", "care_plan_facade",
    "safety_facade", "kg_facade", "nlp_facade", "encounter_facade", "system_facade",
    "NurseAssistantFacade", "PharmacistFacade", "CarePlanFacade",
]
