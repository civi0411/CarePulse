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
import time
from dataclasses import dataclass
from typing import Any

import httpx

from core.infrastructure.governance.prompt_guard import prompt_guard, PromptInjectionDetectedError
from core.infrastructure.llm import policy
from core.infrastructure.llm.gateway import LLMGateway

logger = logging.getLogger("NursingLLMGateway")
SUPPORTED_PROTOCOL = "openai_compatible"
UNAVAILABLE = frozenset({404, 410, 429, 500, 502, 503, 504})   # loi gan voi model -> chuyen model du phong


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
        if self.config.disable_reasoning:
            payload["reasoning"] = {"enabled": False}

        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://carepulse.local/nursing",
            "X-Title": "CarePulse Nursing CP03",
        }
        url = f"{self.config.base_url}/chat/completions"

        last_err = ""
        for model in (self.config.model, *self.config.fallback_models):
            payload["model"] = model
            last_status = None
            for attempt in range(self.config.max_retries + 1):
                try:
                    with httpx.Client(timeout=self.config.timeout_s) as client:
                        resp = client.post(url, headers=headers, json=payload)

                    if resp.status_code == 400 and ("reasoning" in payload or "response_format" in payload):
                        # Mot so model bat buoc reasoning hoac khong ho tro response_format
                        payload.pop("reasoning", None)
                        payload.pop("response_format", None)
                        continue

                    last_status = resp.status_code
                    if resp.status_code in (404, 410):
                        break   # model da bi go: retry vo ich, sang model du phong ngay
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
                        model=data.get("model") or model,
                        usage=data.get("usage") or {},
                        degraded=not bool(content),
                        error="" if content else "Model tra ve noi dung rong.",
                    )
                except Exception as exc:
                    last_err = str(exc)
                    logger.warning("NursingLLMGateway lan thu %d that bai: %s", attempt + 1, exc)
                    if attempt < self.config.max_retries:
                        time.sleep(1.5 * (attempt + 1))
            if last_status not in UNAVAILABLE:
                break   # loi khong do model (khoa, mang, yeu cau sai): model khac cung se loi
            logger.warning("NursingLLMGateway: model %s khong kha dung (%s), thu model du phong", model, last_status)

        return NursingLLMResponse(
            content="",
            model=self.config.model,
            usage={},
            degraded=True,
            error=last_err,
        )
