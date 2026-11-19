"""Nursing LLM Gateway ke thua LLMGateway cua CarePulse (Bat bien 4: Airlock PII).

Khong sua bat ky dong nao trong core/infrastructure/llm/gateway.py.
Moi payload roi khoi he thong deu di qua _airlock_scrub() cua LLMGateway.
Ho tro OpenAI / OpenRouter / NVIDIA NIM qua httpx dong bo, tu dong tat reasoning
cho model OpenRouter (co fallback HTTP 400) va retry co gioi han khi gap 429/5xx.
"""
from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from typing import Any

import httpx

from core.infrastructure.llm.gateway import LLMGateway

logger = logging.getLogger("NursingLLMGateway")


@dataclass
class NursingLLMConfig:
    base_url: str = ""
    api_key: str = ""
    model: str = ""
    temperature: float = 0.2
    top_p: float = 0.9
    max_output_tokens: int = 2048
    timeout_s: float = 90.0
    disable_reasoning: bool = True
    max_retries: int = 2

    @classmethod
    def from_env(cls) -> NursingLLMConfig:
        try:
            from core.clinical_domains.pharmacy.common import env
            env.load_dotenv(override=False)
        except Exception:
            pass
        api_key = (
            os.getenv("NURSE_LLM_API_KEY")
            or os.getenv("OPENROUTER_API_KEY")
            or os.getenv("OPENAI_API_KEY")
            or os.getenv("NVIDIA_API_KEY")
            or os.getenv("GEMINI_API_KEY")
            or os.getenv("LLM_API_KEY")
            or ""
        ).strip()

        default_base_url = "https://openrouter.ai/api/v1"
        default_model = "google/gemma-3-27b-it:free"

        if not os.getenv("NURSE_LLM_BASE_URL") and not os.getenv("OPENROUTER_BASE_URL") and not os.getenv("OPENAI_BASE_URL"):
            if os.getenv("GEMINI_API_KEY") and not os.getenv("OPENROUTER_API_KEY"):
                default_base_url = "https://generativelanguage.googleapis.com/v1beta/openai"
                default_model = "gemini-1.5-flash"
            elif os.getenv("NVIDIA_API_KEY") and not os.getenv("OPENROUTER_API_KEY"):
                default_base_url = "https://integrate.api.nvidia.com/v1"
                default_model = "deepseek-ai/deepseek-v4.1-flash"

        base_url = (
            os.getenv("NURSE_LLM_BASE_URL")
            or os.getenv("OPENROUTER_BASE_URL")
            or os.getenv("OPENAI_BASE_URL")
            or default_base_url
        ).rstrip("/")

        model = (
            os.getenv("NURSE_LLM_MODEL")
            or os.getenv("OPENROUTER_MODEL")
            or os.getenv("OPENAI_MODEL")
            or default_model
        ).strip()
        return cls(
            base_url=base_url,
            api_key=api_key,
            model=model,
            temperature=float(os.getenv("NURSE_LLM_TEMPERATURE", "0.2")),
            top_p=float(os.getenv("NURSE_LLM_TOP_P", "0.9")),
            max_output_tokens=int(os.getenv("NURSE_LLM_MAX_TOKENS", "2048")),
            timeout_s=float(os.getenv("NURSE_LLM_TIMEOUT_S", "90")),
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
        self.config = config or NursingLLMConfig.from_env()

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
        """Goi LLM co cau truc, bat buoc di qua Airlock PII truoc khi gui di."""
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

        messages: list[dict[str, str]] = []
        if clean_system:
            messages.append({"role": "system", "content": clean_system})
        messages.append({"role": "user", "content": clean_prompt})

        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "temperature": self.config.temperature if temperature is None else temperature,
            "top_p": self.config.top_p,
            "max_tokens": self.config.max_output_tokens if max_output_tokens is None else max_output_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        if self.config.disable_reasoning and "openrouter.ai" in self.config.base_url:
            payload["reasoning"] = {"enabled": False}

        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://carepulse.local/nursing",
            "X-Title": "CarePulse Nursing CP03",
        }
        url = f"{self.config.base_url}/chat/completions"

        last_err = ""
        for attempt in range(self.config.max_retries + 1):
            try:
                with httpx.Client(timeout=self.config.timeout_s) as client:
                    resp = client.post(url, headers=headers, json=payload)

                if resp.status_code == 400 and ("reasoning" in payload or "response_format" in payload):
                    # Mot so model bat buoc reasoning hoac khong ho tro response_format
                    payload.pop("reasoning", None)
                    payload.pop("response_format", None)
                    continue

                if resp.status_code in (429, 502, 503, 504) and attempt < self.config.max_retries:
                    time.sleep(min(2.0 * (attempt + 1), 6.0))
                    continue

                resp.raise_for_status()
                data = resp.json()
                choice = (data.get("choices") or [{}])[0]
                msg = choice.get("message") or {}
                content = (msg.get("content") or "").strip()
                return NursingLLMResponse(
                    content=content,
                    model=data.get("model") or self.config.model,
                    usage=data.get("usage") or {},
                    degraded=not bool(content),
                    error="" if content else "Model tra ve noi dung rong.",
                )
            except Exception as exc:
                last_err = str(exc)
                logger.warning("NursingLLMGateway lan thu %d that bai: %s", attempt + 1, exc)
                if attempt < self.config.max_retries:
                    time.sleep(1.5 * (attempt + 1))

        return NursingLLMResponse(
            content="",
            model=self.config.model,
            usage={},
            degraded=True,
            error=last_err,
        )
