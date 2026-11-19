"""Lớp bọc gọi model. MỌI vai gọi LLM qua đây, không gọi SDK trực tiếp.

Lý do: đổi nhà cung cấp hoặc chuyển sang model chạy nội bộ chỉ sửa một chỗ.
THUỘC: module dược sĩ (core/pharmacist).

Nhà cung cấp (biến môi trường, file .env ở gốc repo CarePulse):
  LLM_PROVIDER=nim        NVIDIA NIM, API chat completions kiểu OpenAI. Khoá: LLM_API_KEY hoặc NVIDIA_API_KEY.
                          Model: LLM_MODEL (mặc định deepseek-ai/deepseek-v4.1-flash). NIM_BASE_URL đổi được.
  LLM_PROVIDER=anthropic  Claude. Khoá: LLM_API_KEY hoặc ANTHROPIC_API_KEY. Model: LLM_MODEL (mặc định claude-sonnet-5-5).
  Để trống: có khoá NVIDIA mà không có khoá Anthropic thì dùng NIM.

Nhật ký chỉ ghi dữ liệu kỹ thuật (nhà cung cấp, model, thời gian, mã lỗi). KHÔNG ghi nội dung prompt hay đầu ra
(docs/PRIVACY.md). Nội dung gửi vào đây phải đã qua shared/privacy/redact.
LƯU Ý DỮ LIỆU: chỉ gửi dữ liệu hư cấu hoặc đã khử định danh tới API bên ngoài, cho tới khi Vinmec đồng ý bằng văn bản.
"""
from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from core.clinical_domains.pharmacy.common import env

T = TypeVar("T", bound=BaseModel)
log = logging.getLogger("llm")

_NIM_KEYS = ("NVIDIA_API_KEY", "NIM_API_KEY", "NVIDIA_NIM_API_KEY", "NGC_API_KEY")
# Model nhận tham số fallbacks="default" (chuyển model khác khi bị phân loại an toàn từ chối).
_FALLBACK_MODELS = {"claude-sonnet-5-5", "claude-opus-5-5", "claude-opus-5", "claude-fable-5-1"}
_THINK = re.compile(r"<think>.*?</think>", re.S)   # model suy luận trên NIM có thể trả phần nháp trong thẻ này


@dataclass(frozen=True)
class LLMConfig:
    provider: str   # "nim" | "anthropic"
    model: str
    api_key: str
    base_url: str


@dataclass(frozen=True)
class LLMResult:
    text: str
    stop: str       # "end_turn" | "max_tokens" | "refusal"


def config() -> LLMConfig:
    """Đọc cấu hình mỗi lần gọi để đổi .env không cần khởi động lại tiến trình kiểm thử."""
    import os
    if "PYTEST_CURRENT_TEST" not in os.environ:
        env.load_dotenv(override=True)
    nim_key = next((env.get(k) for k in _NIM_KEYS if env.get(k)), "")
    anthropic_key = env.get("ANTHROPIC_API_KEY")
    openrouter_key = env.get("OPENROUTER_API_KEY")
    gemini_key = env.get("GEMINI_API_KEY") or env.get("GOOGLE_API_KEY")
    openai_key = env.get("OPENAI_API_KEY")
    generic_key = env.get("LLM_API_KEY")

    any_key = generic_key or openrouter_key or nim_key or openai_key or gemini_key or anthropic_key
    provider = env.get("LLM_PROVIDER").lower()
    if not provider:
        if openrouter_key or (any_key and any_key.startswith("sk-or-") and not anthropic_key):
            provider = "openrouter"
        elif nim_key and not anthropic_key:
            provider = "nim"
        elif gemini_key and not anthropic_key:
            provider = "gemini"
        elif openai_key and not anthropic_key:
            provider = "openai"
        else:
            provider = "anthropic"

    if provider == "openrouter":
        model = env.get("OPENROUTER_MODEL") or env.get("LLM_MODEL") or "cohere/north-mini-code:free"
        return LLMConfig("openrouter", model, generic_key or openrouter_key or any_key,
                         env.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"))
    if provider == "nim":
        model = env.get("NIM_MODEL") or env.get("LLM_MODEL") or "deepseek-ai/deepseek-v4.1-flash"
        return LLMConfig("nim", model, generic_key or nim_key,
                         env.get("NIM_BASE_URL", "https://integrate.api.nvidia.com/v1"))
    if provider == "gemini":
        model = env.get("GEMINI_MODEL") or env.get("LLM_MODEL") or "gemini-2.5-flash"
        return LLMConfig("gemini", model, generic_key or gemini_key,
                         env.get("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai"))
    if provider == "openai":
        model = env.get("OPENAI_MODEL") or env.get("LLM_MODEL") or "gpt-4o-mini"
        return LLMConfig("openai", model, generic_key or openai_key,
                         env.get("OPENAI_BASE_URL", "https://api.openai.com/v1"))
    return LLMConfig("anthropic", env.get("LLM_MODEL") or "claude-sonnet-5-5", generic_key or anthropic_key, "")


def ready() -> bool:
    return bool(config().api_key)


def _anthropic(cfg: LLMConfig, system: str, prompt: str, max_tokens: int) -> LLMResult:
    import anthropic

    params = {
        "model": cfg.model,
        "max_tokens": max_tokens,          # có suy nghĩ thích ứng: chừa chỗ, không đặt quá thấp
        "output_config": {"effort": "medium"},
        "system": system,
        "messages": [{"role": "user", "content": prompt}],
    }
    client = anthropic.Anthropic(api_key=cfg.api_key)
    if cfg.model in _FALLBACK_MODELS:
        msg = client.beta.messages.create(**params, betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    else:
        msg = client.messages.create(**params)
    return LLMResult("".join(b.text for b in msg.content if b.type == "text"), msg.stop_reason)


def _nim(cfg: LLMConfig, system: str, prompt: str, max_tokens: int) -> LLMResult:
    import requests

    models_to_try = [cfg.model]
    if cfg.provider == "openrouter":
        for fb in ("cohere/north-mini-code:free", "baidu/ernie-5.5-flash-preview:free", "inclusionai/ling-3.2-flash:free"):
            if fb not in models_to_try:
                models_to_try.append(fb)

    resp = None
    for idx, m_name in enumerate(models_to_try):
        resp = requests.post(
            f"{cfg.base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {cfg.api_key}", "Accept": "application/json"},
            json={"model": m_name, "temperature": 0.2, "max_tokens": min(max_tokens, 8192), "stream": False,
                  "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]},
            timeout=300,
        )
        if getattr(resp, "status_code", 200) == 429 and idx + 1 < len(models_to_try):
            continue
        break
    resp.raise_for_status()
    choice = resp.json()["choices"][0]
    text = _THINK.sub("", choice["message"].get("content") or "").strip()
    stop = {"length": "max_tokens", "content_filter": "refusal"}.get(choice.get("finish_reason"), "end_turn")
    return LLMResult(text, stop)


def generate_text(system: str, prompt: str, max_tokens: int = 16000) -> LLMResult:
    """Gọi model, trả văn bản. `prompt` phải đã che định danh."""
    cfg = config()
    if not cfg.api_key:
        raise RuntimeError("Chưa cấu hình khoá LLM (LLM_API_KEY, NVIDIA_API_KEY hoặc ANTHROPIC_API_KEY)")
    start = time.time()
    try:
        result = (_anthropic if cfg.provider == "anthropic" else _nim)(cfg, system, prompt, max_tokens)
    except Exception as e:  # chỉ ghi loại lỗi, không ghi nội dung
        log.error("llm %s %s failed: %s", cfg.provider, cfg.model, e.__class__.__name__)
        raise
    log.info("llm %s %s %.1fs out_chars=%d stop=%s", cfg.provider, cfg.model, time.time() - start,
             len(result.text), result.stop)
    return result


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


is_available = ready

