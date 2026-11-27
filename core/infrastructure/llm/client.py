"""Lớp bọc gọi model. MỌI vai gọi LLM qua đây, không gọi SDK trực tiếp.

Lý do: đổi nhà cung cấp hoặc chuyển sang model chạy nội bộ chỉ sửa một chỗ.
THUỘC: module dược sĩ (core/pharmacist).

Nhà cung cấp, model, base_url và tên biến chứa khoá lấy từ chính sách duyệt config/llm.yaml (policy.py):
  LLM_PROVIDER  chọn nhà cung cấp trong danh sách duyệt (bắt buộc, không suy đoán theo khoá có sẵn).
  LLM_MODEL     model chính (mặc định default_model). Model chính không khả dụng thì thử `models` theo FIFO.

Nhật ký chỉ ghi dữ liệu kỹ thuật (nhà cung cấp, model, thời gian, mã lỗi). KHÔNG ghi nội dung prompt hay đầu ra
(docs/PRIVACY.md). Nội dung gửi vào đây phải đã qua shared/privacy/redact.
LƯU Ý DỮ LIỆU: chỉ gửi dữ liệu hư cấu hoặc đã khử định danh tới API bên ngoài, cho tới khi Vinmec đồng ý bằng văn bản.
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
from dataclasses import dataclass, replace
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from core.infrastructure.llm import policy

T = TypeVar("T", bound=BaseModel)
log = logging.getLogger("llm")

_THINK = re.compile(r"<think>.*?</think>", re.S)   # model suy luận kiểu OpenAI có thể trả phần nháp trong thẻ này
# Lỗi gắn với một model (bị gỡ, hết hạn mức, quá tải): chuyển model dự phòng. Lỗi khác (khoá, yêu cầu sai) ném ngay.
_UNAVAILABLE = frozenset({404, 410, 429, 500, 502, 503, 504})


@dataclass(frozen=True)
class LLMConfig:
    provider: str
    protocol: str   # "anthropic" | "openai_compatible"
    model: str                                       # model chính
    api_key: str
    base_url: str
    fallback_models: tuple[str, ...] = ()            # thử theo FIFO khi model chính không khả dụng
    server_side_fallback_models: tuple[str, ...] = ()
    temperature: float = 0.2
    top_p: float = 0.9
    max_output_tokens: int = 16000
    timeout_s: float = 25.0
    max_retries: int = 2
    disable_reasoning: bool = False


@dataclass(frozen=True)
class LLMResult:
    text: str
    stop: str       # "end_turn" | "max_tokens" | "refusal"


def config() -> LLMConfig:
    """Cấu hình đã đối chiếu chính sách duyệt. Ném LLMPolicyError nếu chưa chọn hoặc ngoài danh sách duyệt."""
    resolved = policy.resolve()
    gw = policy.load_policy().gateway
    env_timeout = os.getenv("CAREPULSE_LLM_TIMEOUT_SEC")
    timeout_s = float(env_timeout) if env_timeout else float(gw.timeout_seconds)
    return LLMConfig(
        provider=resolved.provider.name,
        protocol=resolved.provider.protocol,
        model=resolved.model,
        api_key=resolved.api_key,
        base_url=resolved.provider.base_url,
        fallback_models=resolved.models[1:],
        server_side_fallback_models=resolved.provider.server_side_fallback_models,
        temperature=gw.temperature,
        top_p=gw.top_p,
        max_output_tokens=gw.max_output_tokens,
        timeout_s=timeout_s,
        max_retries=gw.max_retries,
        disable_reasoning=gw.disable_reasoning and resolved.provider.reasoning_toggle,
    )


def ready() -> bool:
    try:
        return bool(config().api_key)
    except policy.LLMPolicyError:
        return False


def _anthropic(cfg: LLMConfig, system: str, prompt: str, max_tokens: int) -> LLMResult:
    import anthropic

    params = {
        "model": cfg.model,
        "max_tokens": min(max_tokens, cfg.max_output_tokens) if cfg.max_output_tokens else max_tokens,
        "output_config": {"effort": "medium"},
        "system": system,
        "messages": [{"role": "user", "content": prompt}],
    }
    client = anthropic.Anthropic(api_key=cfg.api_key, timeout=cfg.timeout_s)
    if cfg.model in cfg.server_side_fallback_models:
        msg = client.beta.messages.create(**params, betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    else:
        msg = client.messages.create(**params)
    return LLMResult("".join(b.text for b in msg.content if b.type == "text"), msg.stop_reason)


def _openai_compatible(cfg: LLMConfig, system: str, prompt: str, max_tokens: int) -> LLMResult:
    import requests

    eff_tokens = min(max_tokens, cfg.max_output_tokens, 8192) if cfg.max_output_tokens else min(max_tokens, 8192)
    payload: dict[str, object] = {
        "model": cfg.model,
        "temperature": cfg.temperature,
        "top_p": cfg.top_p,
        "max_tokens": eff_tokens,
        "stream": False,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
    }
    if cfg.disable_reasoning:
        payload["reasoning"] = {"enabled": False}
    resp = requests.post(
        f"{cfg.base_url}/chat/completions",
        headers={"Authorization": f"Bearer {cfg.api_key}", "Accept": "application/json"},
        json=payload,
        timeout=cfg.timeout_s,
    )
    resp.raise_for_status()
    choice = resp.json()["choices"][0]
    text = _THINK.sub("", choice["message"].get("content") or "").strip()
    stop = {"length": "max_tokens", "content_filter": "refusal"}.get(choice.get("finish_reason"), "end_turn")
    return LLMResult(text, stop)


_CALLERS = {"anthropic": _anthropic, "openai_compatible": _openai_compatible}


def _unavailable(e: Exception) -> bool:
    """Lỗi khả năng cung cấp tạm thời (status thuộc _UNAVAILABLE hoặc timeout/mất kết nối)."""
    status = getattr(e, "status_code", None) or getattr(getattr(e, "response", None), "status_code", None)
    if status in _UNAVAILABLE:
        return True
    if status is not None:
        return False
    name = e.__class__.__name__.lower()
    return isinstance(e, (TimeoutError, ConnectionError, OSError)) or "timeout" in name or "connect" in name


def generate_text(system: str, prompt: str, max_tokens: int = 16000) -> LLMResult:
    """Gọi model, trả văn bản. `prompt` phải đã che định danh.

    Thử model chính (kèm retry giới hạn khi 429/5xx/timeout) rồi tới từng model dự phòng (FIFO).
    """
    cfg = config()
    if not cfg.api_key:
        raise RuntimeError(f"Chưa có khoá LLM cho '{cfg.provider}' (tên biến xem api_key_env trong config/llm.yaml)")
    chain = (cfg.model, *cfg.fallback_models)
    for i, model in enumerate(chain):
        for attempt in range(max(0, cfg.max_retries) + 1):
            start = time.time()
            try:
                result = _CALLERS[cfg.protocol](replace(cfg, model=model), system, prompt, max_tokens)
                log.info("llm %s %s %.1fs out_chars=%d stop=%s", cfg.provider, model, time.time() - start,
                         len(result.text), result.stop)
                return result
            except Exception as e:  # chỉ ghi loại lỗi, không ghi nội dung
                status = getattr(e, "status_code", None) or getattr(getattr(e, "response", None), "status_code", None)
                log.error("llm %s %s attempt=%d failed: %s", cfg.provider, model, attempt + 1, e.__class__.__name__)
                is_transient = status in (429, 502, 503, 504) or (status is None and _unavailable(e))
                if is_transient and attempt < max(0, cfg.max_retries):
                    time.sleep(min(1.5 * (attempt + 1), 4.0))
                    continue
                if i + 1 < len(chain) and _unavailable(e):
                    break
                raise


def generate(system: str, prompt: str, schema: type[T]) -> T:
    """Gọi model, trả về đối tượng đúng `schema`. JSON sai thì thử lại một lần, kèm lỗi kiểm tra."""
    instruction = ("\n\nChỉ trả về một đối tượng JSON hợp lệ theo JSON Schema sau, không kèm chữ nào khác:\n"
                   + json.dumps(schema.model_json_schema(), ensure_ascii=False))
    error = ""
    for _ in range(2):
        text = generate_text(system + instruction, prompt + error).text
        body = text[text.find("{"): text.rfind("}") + 1]
        try:
            return schema.model_validate_json(body)
        except ValidationError as e:
            error = f"\n\nLần trước JSON không hợp lệ: {e.errors()[:3]}. Sửa lại."
    raise ValueError("Model không trả JSON đúng schema sau 2 lần")


def call_httpx_openai_compatible(
    *,
    base_url: str,
    api_key: str,
    models: tuple[str, ...],
    system: str,
    prompt: str,
    temperature: float = 0.2,
    top_p: float = 0.9,
    max_output_tokens: int = 2048,
    timeout_s: float = 90.0,
    max_retries: int = 2,
    disable_reasoning: bool = False,
    json_mode: bool = False,
    extra_headers: dict[str, str] | None = None,
) -> tuple[str, str, dict[str, object], str]:
    """Vận chuyển OpenAI-compatible hợp nhất qua httpx.Client (retry + FIFO fallback)."""
    import httpx

    messages: list[dict[str, str]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    payload: dict[str, object] = {
        "model": models[0] if models else "",
        "messages": messages,
        "temperature": temperature,
        "top_p": top_p,
        "max_tokens": max_output_tokens,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    if disable_reasoning:
        payload["reasoning"] = {"enabled": False}

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    if extra_headers:
        headers.update(extra_headers)
    url = f"{base_url}/chat/completions"

    last_err = ""
    for model in models:
        payload["model"] = model
        last_status = None
        for attempt in range(max(0, max_retries) + 1):
            try:
                with httpx.Client(timeout=timeout_s) as hclient:
                    resp = hclient.post(url, headers=headers, json=payload)

                if resp.status_code == 400 and ("reasoning" in payload or "response_format" in payload):
                    payload.pop("reasoning", None)
                    payload.pop("response_format", None)
                    continue

                last_status = resp.status_code
                if resp.status_code in (404, 410):
                    break
                if resp.status_code in (429, 502, 503, 504) and attempt < max_retries:
                    time.sleep(min(2.0 * (attempt + 1), 6.0))
                    continue

                resp.raise_for_status()
                data = resp.json()
                choice = (data.get("choices") or [{}])[0]
                msg = choice.get("message") or {}
                content = _THINK.sub("", (msg.get("content") or "")).strip()
                return content, str(data.get("model") or model), dict(data.get("usage") or {}), ""
            except Exception as exc:
                last_err = str(exc)
                log.warning("httpx openai_compatible %s attempt=%d failed: %s", model, attempt + 1, exc.__class__.__name__)
                if attempt < max_retries:
                    time.sleep(1.5 * (attempt + 1))
        if last_status not in _UNAVAILABLE:
            break
    return "", (models[0] if models else ""), {}, last_err


is_available = ready

