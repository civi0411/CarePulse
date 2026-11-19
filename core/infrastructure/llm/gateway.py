"""
Unified LLM Gateway with Airlock PII Protection (Bất biến số 4).
Tất cả các lệnh gọi LLM trong CarePulse bắt buộc phải đi qua Gateway này.
Tự động áp dụng Airlock: khử định danh dữ liệu người bệnh trước khi payload rời khỏi ranh giới hệ thống.
"""
from __future__ import annotations

import logging
import os
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

from core.infrastructure.governance.pii_redactor import pii_redactor

logger = logging.getLogger("LLMGateway")


class LLMGateway(ABC):
    """Cổng giao tiếp trừu tượng tới mô hình ngôn ngữ lớn (LLM)."""

    def generate(self, prompt: str, system_prompt: str = "") -> str:
        """
        Airlock Pattern: Tự động che định danh trước khi gửi tới API bên ngoài.
        """
        clean_prompt = self._airlock_scrub(prompt)
        clean_system = self._airlock_scrub(system_prompt) if system_prompt else ""
        return self._do_generate(clean_prompt, clean_system)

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
        clean_user = self._airlock_scrub(user_context)
        full_prompt = f"{trusted_sources}\n\n{clean_user}".strip() if trusted_sources else clean_user
        return ph_client.generate_text(system=system_prompt, prompt=full_prompt, max_tokens=max_tokens)

    def _airlock_scrub(self, text: str) -> str:
        """Kiểm tra và khử sạch PII/PHI."""
        res = pii_redactor.redact_clinical_text(text)
        return res.text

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

    def __init__(self):
        self._provider = os.getenv("LLM_PROVIDER", "").lower()

    def is_available(self) -> bool:
        try:
            from core.infrastructure.llm import client as ph_client
            return ph_client.is_available()
        except Exception:
            return bool(os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY") or os.getenv("NVIDIA_API_KEY"))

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

