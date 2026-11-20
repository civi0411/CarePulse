"""Care Note Drafter Agent (OOP ClinicalAgent — CP03 Hybrid RAG -> CarePulse).

Ke thua truc tiep `ClinicalAgent` de chay tron tru qua `default_pipeline` (4 Interceptors:
Timing, Audit, Safety Guard, Provenance) va doc/ghi tren `EncounterBlackboard`
ma KHONG can sua bat ky file dung chung nao trong `core/agents/`.
"""
from __future__ import annotations

import time
from typing import Any

from core.agents.base import ClinicalAgent
from core.agents.blackboard import EncounterBlackboard
from core.agents.context import AgentResult
from core.domain.encounter import DeidentifiedClinicalContext
from core.clinical_domains.nursing.rag import (
    NursingCareService,
    get_nursing_care_service,
)


class CareNoteDrafterAgent(ClinicalAgent):
    """Agent dieu duong soan dong Phieu cham soc MS: 09/BV-01 tu EncounterBlackboard."""

    agent_id: str = "nurse.care_note_drafter"
    display_name: str = "Nursing Care Note Drafter (CP03 Hybrid RAG)"
    risk_tier: str = "medium"

    def __init__(self, service: NursingCareService | None = None, *, use_llm: bool = True):
        self._service = service
        self._use_llm = use_llm

    @property
    def service(self) -> NursingCareService:
        if self._service is None:
            self._service = get_nursing_care_service()
        return self._service

    def process(self, blackboard: EncounterBlackboard) -> AgentResult:
        t0 = time.perf_counter()
        meta: dict[str, Any] = blackboard.metadata or {}

        current_note = str(
            meta.get("current_nursing_note")
            or blackboard.chief_complaint
            or ", ".join(blackboard.symptoms)
        ).strip()
        history_entries = list(meta.get("nursing_history") or [])
        as_of = str(meta.get("as_of") or "")
        loai_ghi = str(meta.get("loai_ghi") or "theo_doi")
        mode = str(meta.get("care_note_mode") or "phieu_cham_soc")
        quy_trinh = str(meta.get("quy_trinh") or "")
        user_query = str(
            meta.get("nursing_query")
            or current_note
            or blackboard.diagnosis_title
            or "Soạn ghi nhận chăm sóc điều dưỡng"
        ).strip()

        # Schema DeidentifiedClinicalContext chi giu cac truong lam sang duoc phep (khong co patient_name)
        clinical_context = DeidentifiedClinicalContext(
            age=blackboard.age,
            gender=blackboard.gender,
            icd10=blackboard.confirmed_diagnosis or "",
            diagnosis_title=blackboard.diagnosis_title or "",
            treatment_day=blackboard.treatment_day,
            vitals=blackboard.vitals,
            active_medications=blackboard.active_medications,
            allergies=blackboard.allergies,
            symptoms=blackboard.symptoms,
        )

        result = self.service.draft_care_note(
            user_query=user_query,
            mode=mode,
            current_note=current_note,
            history_entries=history_entries,
            clinical_context=clinical_context,
            quy_trinh=quy_trinh,
            icd10=blackboard.confirmed_diagnosis or "",
            as_of=as_of,
            loai_ghi=loai_ghi,
            use_llm=self._use_llm,
        )

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        status = "degraded" if result.get("degraded") else ("warning" if result.get("warnings") else "ok")

        agent_result = AgentResult(
            agent_id=self.agent_id,
            status=status,
            data={
                "mode": result["mode"],
                "in_domain": result["in_domain"],
                "quy_trinh": result["quy_trinh"],
                "answer": result["answer"],
                "phieu_cham_soc": result["phieu_cham_soc"],
                "schema_errors": result["schema_errors"],
                "authority_flags": result["authority_flags"],
            },
            provenance={
                "source_ids": result["provenance"]["source_ids"],
                "model": result["model"],
                "retrieval_mode": result["provenance"]["retrieval_mode"],
                "order_pattern": result["provenance"]["order_pattern"],
                "chunk_ids": result["provenance"]["chunk_ids"],
            },
            warnings=list(result.get("warnings") or []),
            hard_blocks=[],
            human_review_required=True,
            execution_time_ms=elapsed_ms,
        )
        blackboard.set_result(self.agent_id, agent_result)
        return agent_result
