"""
Clinical Orchestrator (OOP Coordinator).
Điều phối vòng đời 5 Giai đoạn lâm sàng và 4 Cổng An Toàn (Human Gates)
Kết nối các Agent, Event Store và Safety Policies thành một hệ thống đồng nhất.
"""
import logging
from datetime import UTC, datetime
from typing import Any

from core.agents.base import BaseClinicalAgent, ClinicalAgent
from core.agents.context import AgentResult, ClinicalContext
from core.agents.clinical import (
    CareNoteDrafterAgent,
    DeltaMonitoringAgent,
    DiagnosticAgent,
    DischargeAgent,
    NurseAssistantAgent,
    NursingPlannerAgent,
    OrderBuilderAgent,
    PharmacistConsultantAgent,
)
from core.agents.turn_engine import CLSEvent, CLSTriggerResult, ClinicalTurnEngine
from core.clinical_domains.doctor.department_hub import DepartmentHubService
from core.domain.encounter import Encounter
from core.domain.events import Actor, DomainEvent, Provenance
from core.domain.gates import GATE_MAPPING, GATE_ORDER, GATES, GateStatus
from core.infrastructure.fsm.reset_policy import apply_edit_reset_policy
from core.infrastructure.safety.post_commit import audit_and_monitor

logger = logging.getLogger("ClinicalOrchestrator")


class ClinicalOrchestrator:
    """Bộ điều phối trung tâm quản lý Agent, Human Gates, ClinicalTurnEngine và Specialty Hubs."""

    def __init__(self):
        self.agents: dict[str, ClinicalAgent] = {
            "diagnostic.ddx": DiagnosticAgent(),
            "therapeutic.order_builder": OrderBuilderAgent(),
            "therapeutic.nursing_planner": NursingPlannerAgent(),
            "monitoring.delta_analyzer": DeltaMonitoringAgent(),
            "discharge.summary_synthesizer": DischargeAgent(),
            "nurse.procedure_assistant": NurseAssistantAgent(),
            "pharmacist.safety_consultant": PharmacistConsultantAgent(),
            "nurse.care_note_drafter": CareNoteDrafterAgent(),
        }
        self.turn_engine = ClinicalTurnEngine()
        self.department_hub = DepartmentHubService()
        self.default_encounter_id = "enc-V2611-0042-01"
        # Trạng thái Human Gates cách ly theo từng Encounter ID
        self._encounter_gates: dict[str, dict[str, GateStatus]] = {}

    def get_gate_states(self, encounter_id: str | None = None) -> dict[str, GateStatus]:
        """Truy xuất hoặc khởi tạo trạng thái 4 Human Gates cho từng Encounter."""
        enc_id = encounter_id or self.default_encounter_id
        if enc_id not in self._encounter_gates:
            self._encounter_gates[enc_id] = {
                gid: GateStatus(gate_id=gid, status="PENDING")
                for gid in GATE_ORDER
            }
        return self._encounter_gates[enc_id]

    @property
    def gate_states(self) -> dict[str, GateStatus]:
        """Thuộc tính tương thích ngược cho orchestrator.gate_states."""
        return self.get_gate_states(self.default_encounter_id)

    _GATE_ROLE_ALIASES = {
        "doctor": "attending_physician", "doctor_order": "attending_physician", "attending_physician": "attending_physician",
        "pharmacist": "clinical_pharmacist", "doctor_drug": "clinical_pharmacist", "clinical_pharmacist": "clinical_pharmacist",
        "nurse": "charge_nurse", "charge_nurse": "charge_nurse",
    }

    @staticmethod
    def _normalize_role(role: str) -> str:
        """Chuẩn hóa tên vai trò về định dạng chuẩn trong GATES config.

        Khớp chính xác, không so chuỗi con: "doctor_drug" là Dược sĩ (ClinicalRole.PHARMACIST), không phải Bác sĩ.
        Vai lạ giữ nguyên để bị từ chối ở bước kiểm tra thẩm quyền (fail-closed).
        """
        return ClinicalOrchestrator._GATE_ROLE_ALIASES.get(str(role or "").strip().lower(), role)

    def get_agent(self, agent_id: str) -> ClinicalAgent | None:
        """Lấy agent theo định danh."""
        return self.agents.get(agent_id)

    def run_agent(self, agent_id: str, context: ClinicalContext) -> AgentResult:
        """Kích hoạt một agent cụ thể qua phương thức run() hoặc pipeline."""
        agent = self.get_agent(agent_id)
        if not agent:
            raise KeyError(f"Agent '{agent_id}' không tồn tại trong hệ sinh thái.")
        if hasattr(agent, "run"):
            import re
            from core.infrastructure.governance.pii_redactor import pii_redactor

            cc = context.chief_complaint or ""
            if cc and context.patient_name and context.patient_name != "Bệnh nhân ẩn danh":
                cc = re.sub(re.escape(context.patient_name.strip()), "[TÊN]", cc, flags=re.IGNORECASE)
            safe_ctx = context.model_copy(
                update={
                    "patient_name": "Bệnh nhân ẩn danh" if context.patient_name else None,
                    "chief_complaint": pii_redactor.redact_text(cc) if cc else "",
                }
            )
            return agent.run(safe_ctx)
        from core.agents.blackboard import EncounterBlackboard
        from core.agents.pipeline import default_pipeline
        bb = EncounterBlackboard.from_context(context)
        return default_pipeline.execute_agent(agent, bb)

    def step_stage(self, stage: str, context: ClinicalContext) -> dict[str, Any]:
        """Điều phối chạy các Agent phù hợp theo từng Giai đoạn lâm sàng (1 -> 5)."""
        logger.info(f"Đang xử lý Giai đoạn lâm sàng: {stage}")
        enc_id = context.encounter_id or self.default_encounter_id
        enc_gates = self.get_gate_states(enc_id)

        if stage in ["intake", "1"]:
            # Giai đoạn 1: Tiếp nhận ban đầu & Cận lâm sàng
            diag_res = self.run_agent("diagnostic.ddx", context)
            return {
                "stage": "intake",
                "status": "completed",
                "next_stage": "diagnosis",
                "agent_result": diag_res.model_dump(),
                "next_gate": "GATE_3"
            }

        elif stage in ["diagnosis", "2"]:
            # Giai đoạn 2: Chẩn đoán & Hội chẩn -> Chuẩn bị cho GATE_3
            diag_res = self.run_agent("diagnostic.ddx", context)
            return {
                "stage": "diagnosis",
                "gate_id": "GATE_3",
                "gate_name": GATE_MAPPING["GATE_3"],
                "gate_status": enc_gates["GATE_3"].model_dump(),
                "agent_result": diag_res.model_dump()
            }

        elif stage in ["treatment", "orders", "3"]:
            # Giai đoạn 3: Kê đơn, Thẩm định Dược & Kế hoạch Điều dưỡng -> Chuẩn bị cho GATE_4
            order_res = self.run_agent("therapeutic.order_builder", context)
            if order_res.status in ["ok", "warning"] and not context.proposed_orders:
                context.proposed_orders = order_res.data.get("recommended_orders", [])
            pharm_res = self.run_agent("pharmacist.safety_consultant", context)
            nurse_res = self.run_agent("therapeutic.nursing_planner", context)
            return {
                "stage": "treatment",
                "gate_id": "GATE_4",
                "gate_name": GATE_MAPPING["GATE_4"],
                "gate_status": enc_gates["GATE_4"].model_dump(),
                "doctor_order_agent": order_res.model_dump(),
                "pharmacist_consultant_agent": pharm_res.model_dump(),
                "nurse_planner_agent": nurse_res.model_dump(),
            }

        elif stage in ["monitoring", "4"]:
            # Giai đoạn 4: Đi buồng & Theo dõi diễn biến -> Chuẩn bị cho GATE_6
            delta_res = self.run_agent("monitoring.delta_analyzer", context)
            return {
                "stage": "monitoring",
                "gate_id": "GATE_6",
                "gate_name": GATE_MAPPING["GATE_6"],
                "gate_status": enc_gates["GATE_6"].model_dump(),
                "agent_result": delta_res.model_dump()
            }

        elif stage in ["discharge", "5"]:
            # Giai đoạn 5: Tổng kết bệnh án & Ký số xuất viện -> Chuẩn bị cho GATE_5
            dc_res = self.run_agent("discharge.summary_synthesizer", context)
            return {
                "stage": "discharge",
                "gate_id": "GATE_5",
                "gate_name": GATE_MAPPING["GATE_5"],
                "gate_status": enc_gates["GATE_5"].model_dump(),
                "agent_result": dc_res.model_dump()
            }

        else:
            raise ValueError(f"Giai đoạn '{stage}' không hợp lệ. Chọn: intake, diagnosis, treatment, monitoring, discharge.")

    def approve_gate(
        self,
        gate_id: str,
        actor_role: str,
        actor_id: str,
        payload: dict[str, Any] | None = None,
        override_reason: str | None = None,
        encounter_id: str | None = None
    ) -> GateStatus:
        """Phê duyệt một Human Gate theo cấu hình thẩm quyền và ghi nhận Event Store."""
        enc_id = encounter_id or (payload.get("encounter_id") if payload else None) or self.default_encounter_id
        enc_gates = self.get_gate_states(enc_id)

        if gate_id not in enc_gates:
            raise KeyError(f"Gate {gate_id} không hợp lệ.")

        config = GATES.get(gate_id)
        norm_role = self._normalize_role(actor_role)

        # 1. Bất biến số 2 & 6: Kiểm tra thẩm quyền RBAC nghiêm ngặt (Reject, don't just warn!)
        if config and norm_role not in config.approvers and "*" not in config.approvers and actor_role not in config.approvers:
            err_msg = f"Từ chối phê duyệt: Vai trò '{actor_role}' không có thẩm quyền phê duyệt cổng {gate_id} ({config.name}). Yêu cầu: {config.approvers}"
            logger.error(err_msg)
            raise PermissionError(err_msg)

        # 2. Kiểm tra thứ tự tuần tự của Gate (GATE_3 -> GATE_4 -> GATE_6 -> GATE_5)
        if gate_id in GATE_ORDER:
            idx = GATE_ORDER.index(gate_id)
            if idx > 0:
                prereq_id = GATE_ORDER[idx - 1]
                if enc_gates[prereq_id].status != "APPROVED":
                    err_msg = f"Từ chối thứ tự: Không thể phê duyệt {gate_id} khi cổng tiên quyết {prereq_id} chưa được duyệt (trạng thái hiện tại: {enc_gates[prereq_id].status})."
                    logger.error(err_msg)
                    raise ValueError(err_msg)

        current_gate = enc_gates[gate_id]
        if actor_id not in current_gate.approved_by:
            current_gate.approved_by.append(actor_id)

        # Cập nhật trạng thái
        current_gate.status = "APPROVED"
        current_gate.timestamp = datetime.now(UTC).isoformat()
        current_gate.override_reason = override_reason

        # Ghi nhận DomainEvent bất biến vào Event Store (Bất biến số 5)
        event = DomainEvent(
            event_type=f"{GATE_MAPPING[gate_id]}.approved",
            aggregate_id=enc_id,
            aggregate_type="Encounter",
            actor=Actor(user_id=actor_id, role=actor_role),
            payload=payload or {"gate_id": gate_id, "approved_by": actor_id, "encounter_id": enc_id},
            provenance=Provenance(source_ids=["human_gate_approval"])
        )
        audit_and_monitor(event)
        logger.info(f"Cổng {gate_id} ({GATE_MAPPING[gate_id]}) của encounter {enc_id} đã được phê duyệt bởi {actor_id} ({actor_role})")

        return current_gate

    def edit_order_and_reset(
        self,
        care_plan: dict[str, Any],
        editor_role: str,
        editor_id: str,
        encounter_id: str | None = None
    ) -> dict[str, Any]:
        """Thực thi Reset Policy (Bác sĩ sửa y lệnh -> Thu hồi xác nhận của Dược & Điều dưỡng)."""
        enc_id = encounter_id or care_plan.get("encounter_id") or self.default_encounter_id
        enc_gates = self.get_gate_states(enc_id)
        revised_plan = apply_edit_reset_policy(care_plan, editor_role)

        # Đặt lại trạng thái GATE_4 về RESET
        enc_gates["GATE_4"].status = "RESET"
        enc_gates["GATE_4"].approved_by = [editor_id]

        event = DomainEvent(
            event_type="care_plan.revised",
            aggregate_id=care_plan.get("id", "careplan-001"),
            aggregate_type="CarePlan",
            actor=Actor(user_id=editor_id, role=editor_role),
            payload=revised_plan,
            provenance=Provenance(source_ids=["reset_policy"])
        )
        audit_and_monitor(event)
        logger.info(f"Y lệnh đã được sửa bởi {editor_id}. Đã reset xác nhận của Dược sĩ và Điều dưỡng trên encounter {enc_id}!")

        return revised_plan

    def process_cls_event(self, encounter: Encounter, event: CLSEvent) -> CLSTriggerResult:
        """Ủy quyền xử lý sự kiện cận lâm sàng (T_0 -> T_1 -> T_k) qua ClinicalTurnEngine thống nhất."""
        return self.turn_engine.process_cls_event(encounter=encounter, event=event)

    def process_cls_event_payload(
        self,
        encounter: Encounter,
        payload: dict[str, Any],
        thin_ai_store: Any = None,
    ) -> CLSTriggerResult:
        """Tạo CLSEvent từ payload chuẩn hóa và thực thi qua ClinicalTurnEngine."""
        if thin_ai_store is not None and self.turn_engine.thin_ai_store is None:
            self.turn_engine.thin_ai_store = thin_ai_store
        evt = CLSEvent(**payload)
        return self.turn_engine.process_cls_event(encounter=encounter, event=evt)

    def evaluate_cls_order_prerequisites(
        self,
        encounter: Encounter,
        service_requests: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Ủy quyền kiểm tra tiền điều kiện trước khi chỉ định CLS qua ClinicalTurnEngine."""
        return self.turn_engine.evaluate_cls_order_prerequisites(encounter=encounter, service_requests=service_requests)

    def create_product_session(self, encounter: Encounter):
        """Khởi tạo đối tượng OOP ClinicalProductSession hợp nhất 3 vai (Doctor/Pharmacist/Nurse) cho một Encounter."""
        from core.agents.session import ClinicalProductSession
        return ClinicalProductSession(
            encounter=encounter,
            hub_service=self.department_hub,
            turn_engine=self.turn_engine,
        )

    def build_clinical_brief(self, encounter: Encounter) -> dict[str, Any]:
        """Tổng hợp hồ sơ trí tuệ lâm sàng toàn diện qua xương sống OOP ClinicalProductSession."""
        session = self.create_product_session(encounter)
        return session.build_unified_brief(order_agent_runner=self.run_agent)


# Singleton instance phục vụ toàn bộ ứng dụng
orchestrator = ClinicalOrchestrator()

from core.domain.ports import register_clinical_brief_builder, register_cls_processor  # noqa: E402
register_clinical_brief_builder(orchestrator.build_clinical_brief)
register_cls_processor(orchestrator.process_cls_event_payload)
