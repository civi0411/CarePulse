"""
Base Clinical Agent Architecture (OOP Abstract Base Class).
Mọi Agent trong hệ thống bắt buộc kế thừa từ BaseClinicalAgent, tuân thủ Template Method pattern:
1. Tiền kiểm (Pre-execution & Zero PII Redaction)
2. Thực thi chuyên môn (Domain Execution via execute())
3. Hậu kiểm (Post-generation Guardrails & Provenance Verification)
"""
import logging
import time
from abc import ABC, abstractmethod

from core.agents.context import AgentResult, ClinicalContext
from core.agents.registry import AgentSpec
from core.governance.pii_redactor import pii_redactor
from core.safety.deterministic_grid import safety_grid
from core.safety.pre_execution import pre_execution_check

logger = logging.getLogger("BaseClinicalAgent")

class BaseClinicalAgent(ABC):
    """Lớp trừu tượng định nghĩa khung vận hành chuẩn cho Clinical AI Agent."""

    def __init__(self, spec: AgentSpec):
        self.spec = spec
        self.agent_id = spec.agent_id
        self.display_name = spec.display_name
        self.risk_tier = spec.risk_tier
        self.safety_grid = safety_grid

    def sanitize_input(self, context: ClinicalContext) -> ClinicalContext:
        """Khử PII/PHI và phát hiện prompt injection trước khi thực thi."""
        # 1. Kiểm tra Prompt Injection trong các trường tự do
        text_payload = {
            "chief_complaint": context.chief_complaint,
            "symptoms": " ".join(context.symptoms)
        }
        pre_check = pre_execution_check(text_payload)
        if not pre_check.allowed:
            raise ValueError(f"Pre-execution Guardrail Blocked: {pre_check.reason}")

        # 2. Khử định danh PII (Ẩn tên, chuyển tuổi, lọc số điện thoại/CCCD)
        sanitized_context = context.model_copy(deep=True)
        if sanitized_context.chief_complaint:
            sanitized_context.chief_complaint = pii_redactor.redact_text(sanitized_context.chief_complaint)
        if sanitized_context.patient_name:
            sanitized_context.patient_name = "Bệnh nhân ẩn danh"

        return sanitized_context

    @abstractmethod
    def execute(self, context: ClinicalContext) -> AgentResult:
        """Hàm thực thi nghiệp vụ chuyên môn của từng Agent (bắt buộc override ở lớp con)."""

    def validate_output(self, result: AgentResult) -> AgentResult:
        """Hậu kiểm an toàn: Cưỡng chế Bất biến số 3 (Strict Provenance) và Bất biến số 1 (Hard Blocks)."""
        # 1. Kiểm tra Provenance (Bắt buộc có source_id trừ phi degraded mode)
        source_ids = result.provenance.get("source_ids", [])
        if not source_ids and result.status not in ["degraded", "blocked"]:
            logger.warning(f"Agent {self.agent_id} sinh kết quả thiếu source_id minh chứng!")
            result.warnings.append("Thiếu mã nguồn minh chứng (Strict Provenance Missing).")
            if self.risk_tier == "high":
                result.status = "warning"
                result.human_review_required = True

        # 2. Kiểm tra nếu có Hard Blocks thì cưỡng chế status="blocked"
        if result.hard_blocks:
            result.status = "blocked"
            result.human_review_required = True

        return result

    def run(self, context: ClinicalContext) -> AgentResult:
        """Template Method thực thi chu trình an toàn 3 pha khép kín."""
        start_time = time.perf_counter()
        logger.info(f"[{self.agent_id}] Khởi chạy Agent (Risk Tier: {self.risk_tier})...")

        try:
            # Pha 1: Tiền kiểm & Khử định danh
            sanitized_context = self.sanitize_input(context)

            # Pha 2: Thực thi chuyên môn lâm sàng
            raw_result = self.execute(sanitized_context)

            # Pha 3: Hậu kiểm an toàn & Nguồn gốc
            final_result = self.validate_output(raw_result)

        except ValueError as ve:
            # Phát hiện tấn công hoặc dữ liệu nguy hiểm
            logger.error(f"[{self.agent_id}] Tiền kiểm thất bại: {ve}")
            final_result = AgentResult(
                agent_id=self.agent_id,
                status="blocked",
                hard_blocks=[str(ve)],
                human_review_required=True
            )
        except Exception as e:
            # Safe Mode Fallback (Bất biến số 7)
            logger.exception(f"[{self.agent_id}] Ngoại lệ trong thực thi")
            final_result = AgentResult(
                agent_id=self.agent_id,
                status="degraded",
                warnings=[f"Agent gặp sự cố: {e!s}. Đã chuyển sang Safe Mode."],
                provenance={"source_ids": ["fallback_safe_mode"], "model": "rule_fallback"},
                human_review_required=True
            )

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        final_result.execution_time_ms = round(elapsed_ms, 2)
        logger.info(f"[{self.agent_id}] Hoàn tất trong {final_result.execution_time_ms}ms (Status: {final_result.status}).")
        return final_result
