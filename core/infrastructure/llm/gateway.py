"""
Unified LLM Gateway with Airlock PII Protection (Bất biến số 4).
Tất cả các lệnh gọi LLM trong CarePulse bắt buộc phải đi qua Gateway này.
Tự động áp dụng Airlock: khử định danh dữ liệu người bệnh trước khi payload rời khỏi ranh giới hệ thống.
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from core.infrastructure.governance.pii_redactor import pii_redactor
from core.infrastructure.governance.prompt_guard import prompt_guard, PromptInjectionDetectedError

logger = logging.getLogger("LLMGateway")


class LLMGateway(ABC):
    """Cổng giao tiếp trừu tượng tới mô hình ngôn ngữ lớn (LLM)."""

    def generate(self, prompt: str, system_prompt: str = "") -> str:
        """
        Airlock Pattern: Tự động che định danh và quét prompt injection trước khi gửi tới API bên ngoài.
        """
        guard_res = prompt_guard.inspect(prompt)
        if not guard_res.is_safe:
            logger.warning("Prompt injection detected in LLMGateway: %s", guard_res.detected_patterns)
            raise PromptInjectionDetectedError(f"Prompt injection detected: {', '.join(guard_res.detected_patterns)}")

        clean_prompt = self._airlock_scrub(prompt)
        clean_system = self._airlock_scrub(system_prompt) if system_prompt else ""
        return self._do_generate(clean_prompt, clean_system)

    def generate_verified(
        self,
        prompt: str,
        fact_catalog: Dict[str, str],
        critical_safety_facts: Optional[Dict[str, List[str]]] = None,
        disallowed_phi_names: Optional[List[str]] = None,
        system_prompt: str = "",
        deterministic_fallback_fn: Optional[Any] = None,
    ):
        """
        Grounded + Multi-Stage Verifier (V0-V4): Sinh phản hồi và tự động kiểm định chống ảo giác/rò PHI.
        Nếu vi phạm, tự động chuyển sang Fallback tiền định.
        """
        raw_text = self.generate(prompt=prompt, system_prompt=system_prompt)
        from core.infrastructure.llm.verifier import post_llm_verifier
        return post_llm_verifier.verify_or_fallback(
            llm_text=raw_text,
            fact_catalog=fact_catalog,
            critical_safety_facts=critical_safety_facts,
            disallowed_phi_names=disallowed_phi_names,
            deterministic_fallback_fn=deterministic_fallback_fn,
        )

    def generate_grounded(
        self,
        system_prompt: str,
        trusted_sources: str,
        user_context: str,
        max_tokens: int = 16000
    ):
        """
        Airlock cho Grounded RAG: Chỉ khử định danh trên `user_context` (câu hỏi & y lệnh người dùng),
        giữ nguyên 100% số liệu y khoa trong `trusted_sources` và trả về `LLMResult(text, stop)`.
        """
        from core.infrastructure.llm import client as ph_client
        guard_res = prompt_guard.inspect(user_context)
        if not guard_res.is_safe:
            logger.warning("Prompt injection detected in LLMGateway.generate_grounded: %s", guard_res.detected_patterns)
            raise PromptInjectionDetectedError(f"Prompt injection detected: {', '.join(guard_res.detected_patterns)}")
        clean_user = self._airlock_scrub(user_context)
        full_prompt = f"{trusted_sources}\n\n{clean_user}".strip() if trusted_sources else clean_user
        res = ph_client.generate_text(system=system_prompt, prompt=full_prompt, max_tokens=max_tokens)
        if res and hasattr(res, "text") and res.text:
            from core.infrastructure.llm.verifier import post_llm_verifier
            from core.infrastructure.llm.client import LLMResult
            v0_text = post_llm_verifier._scrub_foreign_tokens(res.text)
            v2_text = post_llm_verifier._normalize_mass_units(v0_text)
            v4_res = pii_redactor.redact_clinical_text(v2_text)
            return LLMResult(text=v4_res.text, stop=res.stop)
        return res

    def _airlock_scrub(self, text: str) -> str:
        """Kiểm tra và khử sạch PII/PHI."""
        res = pii_redactor.redact_clinical_text(text)
        return res.text

    def generate_with_ephemeral_projection(
        self,
        encounter: Any,
        query: str,
        trusted_sources: str = "",
        system_prompt: str = "",
        max_tokens: int = 16000,
    ):
        """Chiếu Encounter qua EphemeralClinicalProjection (Zero-PHI + T_k) rồi gọi generate_grounded."""
        import json as _json
        from core.infrastructure.governance.ephemeral_projection import EphemeralClinicalProjection

        proj = EphemeralClinicalProjection.project_from(encounter)
        projected_sources = "\n".join(
            part for part in (
                f"EPHEMERAL_CLINICAL_PROJECTION_ZERO_PHI:\n{_json.dumps(proj.model_dump(), ensure_ascii=False)}",
                trusted_sources,
            ) if part
        )
        return self.generate_grounded(
            system_prompt=system_prompt,
            trusted_sources=projected_sources,
            user_context=query,
            max_tokens=max_tokens,
        )

    @abstractmethod
    def _do_generate(self, prompt: str, system_prompt: str) -> str:
        """Thực thi gọi mô hình (sau khi đã khử PII an toàn)."""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Kiểm tra kết nối và API Key của mô hình."""
        pass


class MockLLMGateway(LLMGateway):
    """Mô phỏng phản hồi LLM phục vụ kiểm thử đơn vị và môi trường Offline/CI."""

    def __init__(self, canned_response: Optional[str] = None):
        self.canned_response = canned_response or "Phản hồi giả lập an toàn từ MockLLMGateway."

    def _do_generate(self, prompt: str, system_prompt: str) -> str:
        logger.info("MockLLMGateway đang phản hồi prompt (độ dài: %d ký tự)", len(prompt))
        return self.canned_response

    def is_available(self) -> bool:
        return True


class DefaultLLMGateway(LLMGateway):
    """Gateway tích hợp với core/pharmacist/llm hoặc API có sẵn."""

    def is_available(self) -> bool:
        from core.infrastructure.llm import client as ph_client
        return ph_client.ready()

    def _do_generate(self, prompt: str, system_prompt: str) -> str:
        try:
            from core.infrastructure.llm import client as ph_client
            if ph_client.is_available():
                res = ph_client.generate_text(system=system_prompt, prompt=prompt)
                return res.text
        except Exception as e:
            logger.warning("Không thể gọi pharmacist.llm.client: %s. Trả về fallback.", e)

        # Fallback an toàn nếu chưa cấu hình API key
        return f"[Safe Mode Fallback] Đã tiếp nhận yêu cầu lâm sàng. Cần Bác sĩ/Dược sĩ thẩm định trực tiếp."


llm_gateway: LLMGateway = DefaultLLMGateway()

