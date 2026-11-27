"""Nursing LLM Gateway ke thua LLMGateway cua CarePulse (Bat bien 4: Airlock PII).

Khong sua bat ky dong nao trong core/infrastructure/llm/gateway.py.
Moi payload roi khoi he thong deu di qua _airlock_scrub() cua LLMGateway.
Nha cung cap, model, base_url va tham so lay tu chinh sach duyet config/llm.yaml (core.infrastructure.llm.policy);
chi ho tro nha cung cap protocol openai_compatible qua httpx dong bo, retry co gioi han khi gap 429/5xx.
Het luot retry ma model van khong kha dung (404/410/429/5xx) -> thu model du phong ke tiep (FIFO, policy.ResolvedLLM.models).
Ngoai chinh sach hoac chua chon nha cung cap -> gateway khong kha dung, dich vu chuyen Safe Mode.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from core.infrastructure.governance.prompt_guard import prompt_guard, PromptInjectionDetectedError
from core.infrastructure.llm import client as shared_llm_client
from core.infrastructure.llm import policy
from core.infrastructure.llm.gateway import LLMGateway

logger = logging.getLogger("NursingLLMGateway")
SUPPORTED_PROTOCOL = "openai_compatible"


@dataclass
class NursingLLMConfig:
    base_url: str = ""
    api_key: str = ""
    model: str = ""                              # model chinh
    fallback_models: tuple[str, ...] = ()        # thu theo FIFO khi model chinh khong kha dung
    temperature: float = 0.2
    top_p: float = 0.9
    max_output_tokens: int = 2048
    timeout_s: float = 90.0
    disable_reasoning: bool = False  # chi bat khi nha cung cap co reasoning_toggle trong chinh sach
    max_retries: int = 2

    @classmethod
    def from_policy(cls) -> NursingLLMConfig:
        """Cau hinh tu chinh sach duyet; vi pham chinh sach -> cau hinh rong (gateway khong kha dung)."""
        try:
            resolved = policy.resolve()
        except policy.LLMPolicyError as e:
            logger.warning("NursingLLMGateway tat: %s", e)
            return cls()
        if resolved.provider.protocol != SUPPORTED_PROTOCOL:
            logger.warning("NursingLLMGateway tat: nha cung cap '%s' khong dung %s", resolved.provider.name, SUPPORTED_PROTOCOL)
            return cls()
        gw = policy.load_policy().gateway
        return cls(
            base_url=resolved.provider.base_url,
            api_key=resolved.api_key,
            model=resolved.model,
            fallback_models=resolved.models[1:],
            temperature=gw.temperature,
            top_p=gw.top_p,
            max_output_tokens=gw.max_output_tokens,
            timeout_s=gw.timeout_seconds,
            disable_reasoning=gw.disable_reasoning and resolved.provider.reasoning_toggle,
            max_retries=gw.max_retries,
        )


@dataclass
class NursingLLMResponse:
    content: str
    model: str
    usage: dict[str, Any]
    degraded: bool = False
    error: str = ""


class NursingLLMGateway(LLMGateway):
    """Cong goi LLM rieng cho module Dieu duong, tuan thu Airlock PII cua CarePulse."""

    def __init__(self, config: NursingLLMConfig | None = None):
        self.config = config or NursingLLMConfig.from_policy()

    def is_available(self) -> bool:
        return bool(self.config.api_key and self.config.base_url and self.config.model)

    def _do_generate(self, prompt: str, system_prompt: str) -> str:
        res = self._call_chat_completion(
            clean_prompt=prompt,
            clean_system=system_prompt,
            json_mode=False,
        )
        return res.content

    def generate_structured(
        self,
        prompt: str,
        system_prompt: str = "",
        *,
        json_mode: bool = False,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> NursingLLMResponse:
        """Goi LLM co cau truc, bat buoc di qua Prompt Guard va Airlock PII truoc khi gui di."""
        guard_res = prompt_guard.inspect(prompt)
        if not guard_res.is_safe:
            logger.warning("Prompt injection detected in NursingLLMGateway: %s", guard_res.detected_patterns)
            raise PromptInjectionDetectedError(f"Prompt injection detected: {', '.join(guard_res.detected_patterns)}")

        clean_prompt = self._airlock_scrub(prompt)
        clean_system = self._airlock_scrub(system_prompt) if system_prompt else ""
        return self._call_chat_completion(
            clean_prompt=clean_prompt,
            clean_system=clean_system,
            json_mode=json_mode,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        )

    def _call_chat_completion(
        self,
        *,
        clean_prompt: str,
        clean_system: str,
        json_mode: bool,
        temperature: float | None = None,
        max_output_tokens: int | None = None,
    ) -> NursingLLMResponse:
        if not self.is_available():
            return NursingLLMResponse(
                content="",
                model="safe-mode-fallback",
                usage={},
                degraded=True,
                error="Chua cau hinh API key cho NursingLLMGateway.",
            )

        content, used_model, usage, err = shared_llm_client.call_httpx_openai_compatible(
            base_url=self.config.base_url,
            api_key=self.config.api_key,
            models=(self.config.model, *self.config.fallback_models),
            system=clean_system,
            prompt=clean_prompt,
            temperature=self.config.temperature if temperature is None else temperature,
            top_p=self.config.top_p,
            max_output_tokens=self.config.max_output_tokens if max_output_tokens is None else max_output_tokens,
            timeout_s=self.config.timeout_s,
            max_retries=self.config.max_retries,
            disable_reasoning=self.config.disable_reasoning,
            json_mode=json_mode,
            extra_headers={
                "HTTP-Referer": "https://carepulse.local/nursing",
                "X-Title": "CarePulse Nursing CP03",
            },
        )
        return NursingLLMResponse(
            content=content,
            model=used_model,
            usage=usage,
            degraded=not bool(content),
            error="" if content else (err or "Model tra ve noi dung rong."),
        )
