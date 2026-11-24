"""
Pipeline Interceptors & Execution Engine (Chain of Responsibility Pattern).
Tách rời các trách nhiệm tiền kiểm (Sanitization), hậu kiểm (Provenance, Safety Grid, Audit Log)
thành các Interceptor độc lập, thay thế cho God Object `BaseClinicalAgent`.
"""
from __future__ import annotations

import logging
import re
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, List, Optional, Set
import yaml

from core.agents.blackboard import EncounterBlackboard
from core.agents.context import AgentResult, ClinicalContext
from core.infrastructure.events.schema import Actor, DomainEvent
from core.infrastructure.events.store import event_store
from core.infrastructure.governance.pii_redactor import pii_redactor
from core.infrastructure.safety.pre_execution import pre_execution_check

logger = logging.getLogger("AgentPipeline")


class AgentInterceptor(ABC):
    """Giao diện trừu tượng cho một Interceptor trong chuỗi xử lý Agent."""

    def before_process(self, agent: Any, blackboard: EncounterBlackboard) -> None:
        """Tiền xử lý trước khi Agent chạy. Ném ngoại lệ để ngắt tiến trình (Hard Block)."""
        pass

    def after_process(self, agent: Any, blackboard: EncounterBlackboard, result: AgentResult) -> AgentResult:
        """Hậu xử lý kết quả sau khi Agent chạy xong. Có thể sửa đổi hoặc bổ sung cảnh báo."""
        return result


_SENSITIVE_META_KEYS = frozenset({"patient_name", "full_name", "phone", "cccd", "cmnd", "address", "email", "dob", "bhyt"})


class SanitizationInterceptor(AgentInterceptor):
    """Tiền kiểm: Quét Prompt Injection và khử định danh PII (Bất biến số 4)."""

    def before_process(self, agent: Any, blackboard: EncounterBlackboard) -> None:
        text_payload = {
            "chief_complaint": blackboard.chief_complaint,
            "symptoms": " ".join(blackboard.symptoms),
        }
        pre_check = pre_execution_check(text_payload)
        if not pre_check.allowed:
            raise ValueError(f"Pre-execution Guardrail Blocked: {pre_check.reason}")

        raw_name = (blackboard.patient_name or "").strip()
        if raw_name and raw_name != "Bệnh nhân ẩn danh":
            name_pat = re.compile(re.escape(raw_name), re.IGNORECASE)
        else:
            name_pat = None

        if blackboard.chief_complaint:
            cc = name_pat.sub("[TÊN]", blackboard.chief_complaint) if name_pat else blackboard.chief_complaint
            blackboard.chief_complaint = pii_redactor.redact_text(cc)
        if blackboard.patient_name:
            blackboard.patient_name = "Bệnh nhân ẩn danh"
        for ord_item in blackboard.proposed_orders or []:
            if isinstance(ord_item, dict):
                for key in ("thuoc", "text", "reason"):
                    if isinstance(ord_item.get(key), str) and ord_item[key]:
                        val = name_pat.sub("[TÊN]", ord_item[key]) if name_pat else ord_item[key]
                        ord_item[key] = pii_redactor.redact_text(val)
        if blackboard.metadata:
            for k in list(blackboard.metadata.keys()):
                if k.lower() in _SENSITIVE_META_KEYS:
                    blackboard.metadata.pop(k, None)


_REGISTERED_SOURCES: Optional[Set[str]] = None


def _get_registered_sources() -> Set[str]:
    global _REGISTERED_SOURCES
    if _REGISTERED_SOURCES is None:
        try:
            root = Path(__file__).resolve().parents[2]
            sources_file = root / "knowledge" / "shared_standards" / "sources.yaml"
            if not sources_file.exists():
                sources_file = root / "knowledge" / "sources.yaml"
            if sources_file.exists():
                with open(sources_file, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f) or {}
                    _REGISTERED_SOURCES = {s["id"] for s in data.get("sources", []) if isinstance(s, dict) and "id" in s}
            else:
                _REGISTERED_SOURCES = set()
        except Exception as e:
            logger.warning("Không thể nạp sources.yaml: %s", e)
            _REGISTERED_SOURCES = set()
    return _REGISTERED_SOURCES


class ProvenanceInterceptor(AgentInterceptor):
    """Hậu kiểm: Bắt buộc đính kèm source_id theo Bất biến số 3 (Strict Provenance)."""

    def after_process(self, agent: Any, blackboard: EncounterBlackboard, result: AgentResult) -> AgentResult:
        source_ids = result.provenance.get("source_ids", [])
        if not source_ids and result.status not in ["degraded", "blocked"]:
            logger.warning(f"Agent {agent.agent_id} sinh kết quả thiếu source_id minh chứng!")
            result.warnings.append("Thiếu mã nguồn minh chứng (Strict Provenance Missing).")
            if getattr(agent, "risk_tier", "medium") == "high":
                result.status = "warning"
                result.human_review_required = True
        elif source_ids:
            valid_sources = _get_registered_sources()
            if valid_sources:
                for sid in source_ids:
                    if sid not in valid_sources and not any(sid.startswith(v.replace("*", "")) for v in valid_sources if "*" in v):
                        logger.warning(f"Agent {agent.agent_id} sinh source_id chưa đăng ký trong sources.yaml: {sid}")
                        result.warnings.append(f"Mã nguồn '{sid}' chưa được đăng ký trong sources.yaml.")
        return result


class SafetyGridInterceptor(AgentInterceptor):
    """Hậu kiểm: Cưỡng chế Bất biến số 1 (Deterministic Safety Grid là Tối thượng)."""

    def after_process(self, agent: Any, blackboard: EncounterBlackboard, result: AgentResult) -> AgentResult:
        if result.hard_blocks:
            result.status = "blocked"
            result.human_review_required = True
        return result


class AuditLogInterceptor(AgentInterceptor):
    """Hậu kiểm: Ghi nhận sự kiện thực thi bất biến vào Event Store (Bất biến số 5)."""

    def after_process(self, agent: Any, blackboard: EncounterBlackboard, result: AgentResult) -> AgentResult:
        try:
            actor = Actor(user_id=getattr(agent, "agent_id", "system"), role="system")
            event = DomainEvent(
                event_type="AGENT_EXECUTION_COMPLETED",
                aggregate_id=blackboard.encounter_id,
                aggregate_type="Encounter",
                actor=actor,
                payload={
                    "agent_id": result.agent_id,
                    "status": result.status,
                    "execution_time_ms": result.execution_time_ms,
                    "hard_blocks_count": len(result.hard_blocks),
                    "warnings_count": len(result.warnings)
                }
            )
            event_store.append(event)
        except Exception as e:
            logger.warning("Không thể ghi log sự kiện vào Event Store: %s", e)
        return result


class AgentPipeline:
    """Động cơ điều phối thực thi Agent với danh sách các Interceptors bảo vệ."""

    def __init__(self, interceptors: Optional[List[AgentInterceptor]] = None):
        self.interceptors = interceptors or [
            SanitizationInterceptor(),
            SafetyGridInterceptor(),
            ProvenanceInterceptor(),
            AuditLogInterceptor()
        ]

    def execute_agent(self, agent: Any, blackboard: EncounterBlackboard) -> AgentResult:
        start_time = time.perf_counter()
        agent_id = getattr(agent, "agent_id", "anonymous_agent")
        logger.info(f"[{agent_id}] Khởi chạy qua AgentPipeline...")

        try:
            # 1. Chạy tất cả before_process interceptors
            for interceptor in self.interceptors:
                interceptor.before_process(agent, blackboard)

            # 2. Thực thi Agent nghiệp vụ
            if hasattr(agent, "process"):
                result = agent.process(blackboard)
            elif hasattr(agent, "execute"):
                # Adapter cho BaseClinicalAgent cũ
                context = blackboard.to_context()
                result = agent.execute(context)
            else:
                raise NotImplementedError(f"Agent {agent_id} không hỗ trợ process() hoặc execute().")

            # 3. Chạy tất cả after_process interceptors
            for interceptor in self.interceptors:
                result = interceptor.after_process(agent, blackboard, result)

        except ValueError as ve:
            logger.error(f"[{agent_id}] Tiền kiểm thất bại: {ve}")
            result = AgentResult(
                agent_id=agent_id,
                status="blocked",
                hard_blocks=[str(ve)],
                human_review_required=True
            )
        except Exception as e:
            logger.exception(f"[{agent_id}] Ngoại lệ trong thực thi")
            result = AgentResult(
                agent_id=agent_id,
                status="degraded",
                warnings=[f"Agent gặp sự cố: {e!s}. Đã chuyển sang Safe Mode."],
                provenance={"source_ids": ["fallback_safe_mode"], "model": "rule_fallback"},
                human_review_required=True
            )

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        result.execution_time_ms = round(elapsed_ms, 2)
        blackboard.set_result(agent_id, result)
        logger.info(f"[{agent_id}] Hoàn tất trong {result.execution_time_ms}ms (Status: {result.status}).")
        return result


default_pipeline = AgentPipeline()
