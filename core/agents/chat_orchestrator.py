"""
Unified Chat Orchestrator — Điều phối hội thoại lâm sàng cho Bác sĩ và Dược sĩ.

Tách toàn bộ logic định tuyến TaskRouter, fallback ngoại tuyến, CaseTools,
PharmacistConsultantAgent và DiagnosticAgent ra khỏi tầng trình diễn FastAPI (`chat_api.py`).
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, Optional, Tuple

from core.agents.blackboard import EncounterBlackboard
from core.agents.clinical import PharmacistConsultantAgent
from core.agents.pipeline import default_pipeline
from core.clinical_domains.nursing.ward.chat import CaseTools
from core.clinical_domains.nursing.ward.service import ward
from core.infrastructure.governance.pii_redactor import pii_redactor
from core.infrastructure.governance.prompt_guard import prompt_guard
from core.infrastructure.repositories import encounter_repository
from core.infrastructure.routing.router import Route, TaskRouter

logger = logging.getLogger("UnifiedChatOrchestrator")

_FALLBACK_PATTERNS: Tuple[Tuple[str, str], ...] = (
    (r"^(?:xin\s+)?chào\b|^(?:hello|hi)\b|bạn là ai", "greeting"),
    (r"\b(thời tiết|chứng khoán|bóng đá)\b", "out_of_scope"),
    (r"soát (an toàn|thuốc)|an toàn thuốc", "case_safety"),
    (r"tóm tắt|tổng quan|tình trạng", "case_summary"),
    (r"tương tác|dị ứng|chỉnh liều|\bddi\b|\begfr\b|\bclcr\b|\bbhyt\b|\by[- ]?site\b", "drug_interaction_check"),
    (r"phiếu y lệnh|kê đơn|đơn thuốc", "case_orders"),
    (r"cận lâm sàng|\bcls\b|x-?quang|xét nghiệm|vi sinh", "case_paraclinical"),
)


class UnifiedChatOrchestrator:
    """Điều phối xử lý hội thoại lâm sàng cho Bác sĩ và Dược sĩ."""

    def __init__(self, task_router: Optional[TaskRouter] = None) -> None:
        self.task_router = task_router or TaskRouter.from_config()

    def check_prompt_safety(self, message: str, role: str) -> Optional[Tuple[int, Dict[str, Any]]]:
        guard_res = prompt_guard.inspect(message)
        if guard_res.is_safe:
            return None
        logger.warning("Prompt injection attempt blocked at /api/v1/chat: %s", guard_res.detected_patterns)
        return (
            400,
            {
                "status": "blocked",
                "role": role,
                "agent_id": "prompt_guard",
                "message": "Yêu cầu bị từ chối do chứa mẫu lệnh vi phạm an toàn hệ thống y tế (Prompt Injection / Vượt quyền).",
                "detected_patterns": guard_res.detected_patterns,
            },
        )

    def handle_clinical_turn(
        self,
        *,
        message: str,
        role: str,
        order: str = "",
        encounter_id: Optional[str] = None,
        patient_id: Optional[str] = None,
        case_id: Optional[str] = None,
        task: Optional[str] = None,
        include_rag: bool = False,
    ) -> Tuple[int, Dict[str, Any]]:
        norm_role = "doctor_order" if role == "doctor" else "doctor_drug"
        clean_text = pii_redactor.scrub(message.strip()).text
        cid = case_id or encounter_id
        ctx = "case" if cid else "general"

        route = self.task_router.route(clean_text, context=ctx, chosen=task, role=norm_role)
        if route.task is None and not task:
            route = self._offline_fallback_route(clean_text, role, order, ctx, norm_role) or route

        if route.task is None:
            return (
                200,
                {
                    "status": "clarify",
                    "role": role,
                    "agent_id": "global_task_router",
                    "message": "CarePulse cần bạn xác nhận chức năng lâm sàng mong muốn:",
                    "options": [
                        {"id": o.id, "label": o.label, "description": o.description, "view": o.view}
                        for o in route.options
                    ],
                    "confidence": route.confidence,
                },
            )

        if cid and route.task.view in ("summary", "safety", "orders", "paraclinical", "diagnosis") and route.task.id != "case_diagnosis":
            try:
                answer_data = CaseTools(ward, cid).answer(route.task.view)
                rag_domain = "pharmacy" if role == "pharmacist" else "doctor"
                bundle, grounded_summary = self._build_patient_graph_rag(
                    query=clean_text,
                    case_id=cid,
                    role_domain=rag_domain,
                    order_text=order,
                )
                if bundle is not None:
                    answer_data["evidence_bundle"] = bundle.model_dump()
                    answer_data["retrieval_mode"] = bundle.retrieval_mode
                    answer_data["grounded_summary"] = grounded_summary
                return (
                    200,
                    {
                        "status": "success",
                        "role": role,
                        "agent_id": f"case_tools.{route.task.view}",
                        "task": route.task.id,
                        "view": route.task.view,
                        "retrieval_mode": bundle.retrieval_mode if bundle else "REAL_HYBRID",
                        "data": answer_data,
                        "confidence": route.confidence,
                    },
                )
            except Exception as e:
                logger.warning("CaseTools answer error: %s", e)

        if route.task.id == "greeting":
            return (200, self._greeting_response(role))

        if route.task.id == "out_of_scope":
            return (
                200,
                {
                    "status": "out_of_scope",
                    "role": role,
                    "agent_id": "global_task_router",
                    "task": "out_of_scope",
                    "data": {
                        "message": "Yêu cầu nằm ngoài phạm vi hỗ trợ quyết định lâm sàng và an toàn dược của CarePulse.",
                    },
                },
            )

        if role == "pharmacist" or route.task.id in ("drug_interaction_check", "med_order", "case_safety"):
            return (
                200,
                self._run_pharmacist_agent(
                    clean_text=clean_text,
                    order=order,
                    encounter_id=cid,
                    patient_id=patient_id,
                    task_id=route.task.id if route.task else "drug_interaction_check",
                    include_rag=include_rag,
                ),
            )

        if role == "doctor" or route.task.id == "case_diagnosis":
            return (
                200,
                self._run_doctor_agent(
                    clean_text=clean_text,
                    encounter_id=cid,
                    patient_id=patient_id,
                    task_id=route.task.id if route.task else "case_diagnosis",
                ),
            )

        raise ValueError(f"Vai trò '{role}' không được hỗ trợ.")

    def _offline_fallback_route(
        self,
        clean_text: str,
        role: str,
        order: str,
        ctx: str,
        norm_role: str,
    ) -> Optional[Route]:
        lower_txt = clean_text.lower()
        chosen_task_id: Optional[str] = None

        if chosen_task_id := next(
            (task_id for pattern, task_id in _FALLBACK_PATTERNS[:4] if re.search(pattern, lower_txt)),
            None,
        ):
            pass
        elif order or re.search(_FALLBACK_PATTERNS[4][0], lower_txt):
            chosen_task_id = "drug_interaction_check"
        elif chosen_task_id := next(
            (task_id for pattern, task_id in _FALLBACK_PATTERNS[5:] if re.search(pattern, lower_txt)),
            None,
        ):
            pass
        elif re.search(r"chẩn đoán|phân luồng|phân tầng|sốt|\bho\b|khó thở|\bcurb\b|triệu chứng", lower_txt):
            chosen_task_id = "case_diagnosis" if role == "doctor" else "case_summary"
        elif role == "doctor":
            chosen_task_id = "case_diagnosis"
        elif role == "pharmacist":
            chosen_task_id = "drug_interaction_check"

        if not chosen_task_id:
            return None
        task_obj = next(
            (t for t in self.task_router.config.tasks_for(ctx, role=norm_role) if t.id == chosen_task_id),
            None,
        )
        if task_obj is None and ctx == "general":
            task_obj = next(
                (t for t in self.task_router.config.tasks_for("case", role=norm_role) if t.id == chosen_task_id),
                None,
            )
        return Route(task=task_obj, confidence=0.85) if task_obj else None

    @staticmethod
    def _greeting_response(role: str) -> Dict[str, Any]:
        return {
            "status": "success",
            "role": role,
            "agent_id": "hospital_assistant",
            "task": "greeting",
            "data": {
                "headline": "CarePulse Clinical Co-Pilot sẵn sàng hỗ trợ",
                "message": (
                    "Xin chào Bác sĩ! Tôi là CarePulse Clinical Co-Pilot, sẵn sàng hỗ trợ đánh giá chẩn đoán, phân tầng nguy cơ và phác đồ điều trị an toàn."
                    if role == "doctor"
                    else "Xin chào Dược sĩ! Tôi là CarePulse Clinical Co-Pilot, sẵn sàng hỗ trợ tra cứu tương tác thuốc DDI, chỉnh liều eGFR và danh mục BHYT."
                ),
            },
        }

    @staticmethod
    def _extract_proposed_drug(text: str) -> Optional[str]:
        if not text:
            return None
        from core.infrastructure.kg.drug_normalizer import drug_normalizer
        from core.infrastructure.kg.service import kg_service

        norm = drug_normalizer.normalize(text)
        if isinstance(norm, dict) and norm.get("is_mapped") and norm.get("key"):
            k = str(norm["key"]).lower()
            if kg_service.graph.has_node(k):
                return k
        lower = text.lower()
        for tok in re.findall(r"[a-zA-ZÀ-ỹ0-9_/-]{4,}", lower):
            if kg_service.graph.has_node(tok) and kg_service.graph.nodes[tok].get("node_type") == "Drug":
                return tok
            mapped = drug_normalizer.normalize(tok)
            if isinstance(mapped, dict) and mapped.get("is_mapped") and mapped.get("key"):
                mk = str(mapped["key"]).lower()
                if kg_service.graph.has_node(mk):
                    return mk
        return None

    def _build_patient_graph_rag(
        self,
        *,
        query: str,
        case_id: Optional[str],
        role_domain: str,
        order_text: str = "",
        enc: Any = None,
    ) -> Tuple[Optional[Any], Optional[Dict[str, Any]]]:
        """Nối CompositeHybridRetriever (Anomaly-Pruned KG + Qdrant TEXT) -> EvidenceBundle -> Airlock -> ClaimPlan -> Verifier."""
        from core.agents.claim_plan import claim_plan_builder
        from core.infrastructure.rag import get_composite_hybrid_retriever

        cid = case_id or (getattr(enc, "encounter_id", None) if enc else None)
        if not cid and not enc:
            return None, None

        condition_icds: list[str] = []
        symptoms: list[str] = []
        active_meds: list[str] = []
        allergies: list[str] = []
        patient_name = ""

        if enc is not None:
            patient_name = getattr(enc, "patient_name", "") or ""
            condition_icds = [d.icd10 for d in getattr(enc, "diagnoses", []) or [] if getattr(d, "icd10", None)]
            symptoms = list(getattr(enc, "symptoms", []) or [])
            active_meds = list(getattr(enc, "active_medications", []) or [])
            allergies = list(getattr(enc, "allergies", []) or [])

        if cid:
            try:
                actual_cid = ward._resolve_cid(cid)
                case_dict = ward.case(actual_cid)
                sheet = ward.sheets.get(actual_cid) or ward.sheet(actual_cid)
                if not patient_name:
                    patient_name = str(case_dict.get("label") or "")
                for d in case_dict.get("diagnoses") or []:
                    if d.get("icd10") and d["icd10"] not in condition_icds:
                        condition_icds.append(d["icd10"])
                for s in case_dict.get("symptoms") or []:
                    if s and s not in symptoms:
                        symptoms.append(s)
                for a in case_dict.get("allergies") or []:
                    if a and a not in allergies:
                        allergies.append(a)
                for m in case_dict.get("homeMeds") or []:
                    if m and m not in active_meds:
                        active_meds.append(m)
                for ln in sheet.get("lines") or []:
                    if not ln.get("removed") and ln.get("drug") and ln["drug"] not in active_meds:
                        active_meds.append(ln["drug"])
            except Exception as e:
                logger.debug("Ward case context lookup skipped for %s: %s", cid, e)

        proposed_drug = self._extract_proposed_drug(f"{order_text}\n{query}")
        clean_q = pii_redactor.scrub(query).text
        retriever = get_composite_hybrid_retriever()
        bundle = retriever.retrieve_evidence_bundle(
            clean_q,
            top_k=6,
            kg_max_edges=25,
            domain=role_domain,
            condition_icds=condition_icds,
            symptoms=symptoms,
            active_meds=active_meds,
            proposed_drug=proposed_drug,
            allergies=allergies,
        )

        # Đi qua cùng một EvidenceBundle -> ClaimPlan -> Verifier (Zero-PHI), giàu ngữ cảnh Sinh hiệu + Lab + Rào cơ quan
        bundle_payload = bundle.model_dump()
        if enc is not None:
            bundle_payload["vitals"] = enc.vitals.to_dict() if hasattr(enc.vitals, "to_dict") else dict(enc.vitals or {})
            bundle_payload["labs"] = {
                k: (v.get("value") if isinstance(v, dict) else getattr(v, "value", v))
                for k, v in (getattr(enc, "lab_results", {}) or {}).items()
            }
        plan = claim_plan_builder.build_from_evidence_bundle(
            bundle=bundle_payload,
            encounter_id=str(cid or ""),
            patient_name=patient_name,
        )
        if enc is not None:
            try:
                from core.clinical_domains.organ_intelligence.emergent_guard import cross_organ_conflict_engine
                organ_res = cross_organ_conflict_engine.evaluate(
                    condition_icds=condition_icds,
                    labs=bundle_payload.get("labs") or {},
                    active_meds=active_meds,
                )
                for c_idx, conf in enumerate(organ_res or [], 1):
                    c_msg = conf.get("clinical_guidance") or conf.get("message") or str(conf)
                    plan.fact_catalog[f"FACT-ORGAN-{c_idx:02d}"] = str(c_msg)
            except Exception as exc:
                logger.debug("Organ conflict evaluation skipped in GraphRAG: %s", exc)
        ordered = sorted(plan.fact_catalog.items(), key=lambda kv: kv[0])

        def _det_summary() -> str:
            if not ordered:
                return "Chưa có dữ kiện GraphRAG cho truy vấn này."
            return " | ".join(f"[{fid}] {val}" for fid, val in ordered[:8])

        report = claim_plan_builder.synthesize_and_verify(
            plan=plan,
            fallback_fn=_det_summary,
            query=query,
        )
        summary_text = report.final_text or _det_summary()
        grounded = {
            "text": summary_text,
            "retrieval_mode": bundle.retrieval_mode,
            "verification_passed": report.passed,
            "claims": [fid for fid, _ in ordered],
            "kg_facts_count": sum(1 for f in bundle.facts + bundle.excluded if f.channel == "KG"),
            "text_facts_count": sum(1 for f in bundle.facts if f.channel == "TEXT"),
            "excluded_count": len(bundle.excluded),
        }
        return bundle, grounded

    @staticmethod
    def _build_blackboard(
        encounter_id: Optional[str],
        patient_id: Optional[str],
        clean_text: str,
    ) -> Tuple[Any, EncounterBlackboard]:
        enc = None
        actual_ward_cid: Optional[str] = None
        if encounter_id:
            enc = encounter_repository.get_by_id(encounter_id)
            if enc is None:
                try:
                    actual_ward_cid = ward._resolve_cid(encounter_id)
                    w_case = ward.case(actual_ward_cid)
                    if w_case and w_case.get("encounterId"):
                        enc = encounter_repository.get_by_id(w_case["encounterId"])
                except Exception:
                    actual_ward_cid = None
            else:
                try:
                    actual_ward_cid = ward._resolve_cid(encounter_id)
                except Exception:
                    actual_ward_cid = None

        if enc:
            orig_cc = getattr(enc, "chief_complaint", "") or ""
            merged_cc = f"{orig_cc}. {clean_text}".strip(". ") if orig_cc and clean_text not in orig_cc else (orig_cc or clean_text)
            bb = EncounterBlackboard.from_encounter(enc, chief_complaint_override=merged_cc)
            bb.metadata["chat_question"] = clean_text
            if actual_ward_cid:
                try:
                    sheet = ward.sheets.get(actual_ward_cid) or ward.sheet(actual_ward_cid)
                    for ln in sheet.get("lines") or []:
                        if not ln.get("removed") and ln.get("drug") and ln["drug"] not in bb.active_medications:
                            bb.active_medications.append(ln["drug"])
                    w_case = ward.case(actual_ward_cid)
                    if isinstance(w_case.get("vitals"), dict):
                        bb.vitals.update({k: v for k, v in w_case["vitals"].items() if v is not None})
                except Exception as exc:
                    logger.debug("Ward sheet merge skipped for %s: %s", actual_ward_cid, exc)
            try:
                priors = [
                    e for e in encounter_repository.get_by_patient_id(enc.patient_id)
                    if getattr(e, "encounter_id", None) != enc.encounter_id
                ]
                if priors:
                    bb.metadata["prior_encounters"] = priors
            except Exception as exc:
                logger.debug("Prior encounters lookup skipped for %s: %s", enc.patient_id, exc)
        else:
            age_m = re.search(r"(\d{1,3})\s*(?:tuổi|t\b)", clean_text, re.IGNORECASE)
            parsed_age = int(age_m.group(1)) if age_m and 0 < int(age_m.group(1)) <= 120 else 45
            is_female = bool(re.search(r"\b(nữ|bà|chị|thai phụ|mang thai|cho con bú)\b", clean_text, re.IGNORECASE))
            bb = EncounterBlackboard(
                encounter_id=encounter_id or "enc-default",
                patient_id=patient_id or "patient-default",
                age=parsed_age,
                gender="female" if is_female else "male",
                is_pregnant=bool(re.search(r"\b(thai phụ|mang thai|có thai)\b", clean_text, re.IGNORECASE)),
                is_lactating=bool(re.search(r"\b(cho con bú|đang bú mẹ)\b", clean_text, re.IGNORECASE)),
                chief_complaint=clean_text,
            )
        return enc, bb

    def _run_pharmacist_agent(
        self,
        *,
        clean_text: str,
        order: str,
        encounter_id: Optional[str],
        patient_id: Optional[str],
        task_id: str,
        include_rag: bool = False,
    ) -> Dict[str, Any]:
        enc, bb = self._build_blackboard(encounter_id, patient_id, clean_text)
        bb.proposed_orders = [{"thuoc": order or clean_text}]
        result = default_pipeline.execute_agent(PharmacistConsultantAgent(), bb)
        resp_data = dict(result.data or {})
        if enc:
            from core.agents.orchestrator import orchestrator

            brief = orchestrator.build_clinical_brief(enc)
            resp_data["role_directive"] = brief["role_directives"].get("doctor_drug")
            resp_data["product_flow_steps"] = brief["product_flow_steps"]

        r_mode = "REAL_HYBRID"
        try:
            bundle, grounded_summary = self._build_patient_graph_rag(
                query=clean_text,
                case_id=encounter_id,
                role_domain="pharmacy",
                order_text=order,
                enc=enc,
            )
            if bundle is not None:
                r_mode = bundle.retrieval_mode
                resp_data["evidence_bundle"] = bundle.model_dump()
                resp_data["grounded_summary"] = grounded_summary
            else:
                from core.infrastructure.vector.qdrant_store import get_unified_vector_store
                v_store = get_unified_vector_store()
                if v_store is None or v_store.retrieval_mode == "DEGRADED" or getattr(v_store, "last_retrieval_mode", "") == "DEGRADED":
                    r_mode = "DEGRADED"
        except Exception as exc:
            logger.debug("CompositeHybridRetriever pharmacist mode degraded: %s", exc)
            r_mode = "DEGRADED"

        payload: Dict[str, Any] = {
            "status": result.status,
            "role": "pharmacist",
            "agent_id": result.agent_id,
            "task": task_id,
            "retrieval_mode": r_mode,
            "data": resp_data,
            "warnings": result.warnings,
            "hard_blocks": result.hard_blocks,
            "provenance": result.provenance,
        }
        if include_rag:
            from core.clinical_domains.pharmacy.chat import assistant as pharm_assistant
            allow_llm_prose = (r_mode != "DEGRADED")
            egfr_line = [f"eGFR {bb.lab_results['egfr']}"] if "egfr" in bb.lab_results else []
            rag_order_ctx = order or "\n".join([*bb.active_medications, *egfr_line])
            try:
                payload["pharm_reply"] = pharm_assistant.ask(clean_text, rag_order_ctx, use_llm=allow_llm_prose)
            except Exception as e:
                logger.warning("Pharmacist LLM failed (%s), falling back to deterministic RAG tables (DEGRADED)", e)
                payload["retrieval_mode"] = "DEGRADED"
                try:
                    payload["pharm_reply"] = pharm_assistant.ask(clean_text, rag_order_ctx, use_llm=False)
                except Exception as e2:
                    logger.warning("Pharmacist deterministic RAG fallback failed: %s", e2)
        return payload

    def _run_doctor_agent(
        self,
        *,
        clean_text: str,
        encounter_id: Optional[str],
        patient_id: Optional[str],
        task_id: str,
    ) -> Dict[str, Any]:
        from core.agents.clinical import DiagnosticAgent
        from core.agents.session import ClinicalProductSession
        from core.domain.encounter import Encounter

        enc, bb = self._build_blackboard(encounter_id, patient_id, clean_text)
        result = default_pipeline.execute_agent(DiagnosticAgent(), bb)
        resp_data = dict(result.data or {})
        if enc:
            from core.agents.orchestrator import orchestrator

            brief = orchestrator.build_clinical_brief(enc)
            resp_data["role_directive"] = brief["role_directives"].get("doctor_order")
            resp_data["product_flow_steps"] = brief["product_flow_steps"]
            resp_data["regimen_options"] = brief["regimen_options"]
            resp_data["grounded_summary"] = brief.get("grounded_summary")
            resp_data["service_requests"] = [sr.model_dump() if hasattr(sr, "model_dump") else sr for sr in enc.service_requests]
            resp_data["diagnostic_reports"] = [dr.model_dump() if hasattr(dr, "model_dump") else dr for dr in enc.diagnostic_reports]
            resp_data["microbiology_ast"] = [ast.model_dump() if hasattr(ast, "model_dump") else ast for ast in enc.microbiology_ast]
            resp_data["urinalysis_labs"] = enc.get_urinalysis_labs()
            bundle, graph_rag_summary = self._build_patient_graph_rag(
                query=clean_text,
                case_id=encounter_id or enc.encounter_id,
                role_domain="doctor",
                enc=enc,
            )
            if bundle is not None:
                resp_data["evidence_bundle"] = bundle.model_dump()
                resp_data["retrieval_mode"] = bundle.retrieval_mode
                resp_data["graph_rag_summary"] = graph_rag_summary
        else:
            prim = resp_data.get("primary_diagnosis") or {}
            temp_enc = Encounter(
                encounter_id=encounter_id or "enc-general",
                patient_id=patient_id or "anon-patient",
                patient_name="Bệnh nhân ẩn danh",
                age=bb.age,
                gender=bb.gender,
                chief_complaint=clean_text,
            )
            resp_data["grounded_summary"] = ClinicalProductSession(temp_enc).build_grounded_clinical_explanation(
                evidence_bundle={
                    "encounterId": temp_enc.encounter_id,
                    "fact_catalog": {
                        "FACT-DX": f"Chẩn đoán gợi ý {prim.get('icd10', '—')} ({prim.get('condition_name_vi', '')})",
                    },
                }
            )

        return {
            "status": result.status,
            "role": "doctor",
            "agent_id": result.agent_id,
            "task": task_id,
            "retrieval_mode": resp_data.get("retrieval_mode", "REAL_HYBRID"),
            "data": resp_data,
            "warnings": result.warnings,
            "hard_blocks": result.hard_blocks,
            "provenance": result.provenance,
        }


unified_chat_orchestrator = UnifiedChatOrchestrator()
ClinicalCopilotUseCase = UnifiedChatOrchestrator
