"""Lớp bọc gọi model. MỌI vai gọi LLM qua đây, không gọi SDK trực tiếp.

Lý do: đổi nhà cung cấp hoặc chuyển sang model chạy nội bộ chỉ sửa một chỗ.
THUỘC: module dược sĩ (core/pharmacist).

Nhà cung cấp, model, base_url và tên biến chứa khoá lấy từ chính sách duyệt config/llm.yaml (policy.py):
  LLM_PROVIDER  chọn nhà cung cấp trong danh sách duyệt (bắt buộc, không suy đoán theo khoá có sẵn).
  LLM_MODEL     chọn model trong danh sách duyệt của nhà cung cấp (mặc định default_model). Không tự chuyển model khác.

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

from core.infrastructure.llm import policy

T = TypeVar("T", bound=BaseModel)
log = logging.getLogger("llm")

_THINK = re.compile(r"<think>.*?</think>", re.S)   # model suy luận kiểu OpenAI có thể trả phần nháp trong thẻ này


@dataclass(frozen=True)
class LLMConfig:
    provider: str
    protocol: str   # "anthropic" | "openai_compatible"
    model: str
    api_key: str
    base_url: str
    server_side_fallback: bool = False


@dataclass(frozen=True)
class LLMResult:
    text: str
    stop: str       # "end_turn" | "max_tokens" | "refusal"


def config() -> LLMConfig:
    """Cấu hình đã đối chiếu chính sách duyệt. Ném LLMPolicyError nếu chưa chọn hoặc ngoài danh sách duyệt."""
    resolved = policy.resolve()
    return LLMConfig(
        provider=resolved.provider.name,
        protocol=resolved.provider.protocol,
        model=resolved.model,
        api_key=resolved.api_key,
        base_url=resolved.provider.base_url,
        server_side_fallback=resolved.server_side_fallback,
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
        "max_tokens": max_tokens,          # có suy nghĩ thích ứng: chừa chỗ, không đặt quá thấp
        "output_config": {"effort": "medium"},
        "system": system,
        "messages": [{"role": "user", "content": prompt}],
    }
    client = anthropic.Anthropic(api_key=cfg.api_key)
    if cfg.server_side_fallback:
        msg = client.beta.messages.create(**params, betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    else:
        msg = client.messages.create(**params)
    return LLMResult("".join(b.text for b in msg.content if b.type == "text"), msg.stop_reason)


def _openai_compatible(cfg: LLMConfig, system: str, prompt: str, max_tokens: int) -> LLMResult:
    import requests

    resp = requests.post(
        f"{cfg.base_url}/chat/completions",
        headers={"Authorization": f"Bearer {cfg.api_key}", "Accept": "application/json"},
        json={"model": cfg.model, "temperature": 0.2, "max_tokens": min(max_tokens, 8192), "stream": False,
              "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]},
        timeout=300,
    )
    resp.raise_for_status()
    choice = resp.json()["choices"][0]
    text = _THINK.sub("", choice["message"].get("content") or "").strip()
    stop = {"length": "max_tokens", "content_filter": "refusal"}.get(choice.get("finish_reason"), "end_turn")
    return LLMResult(text, stop)


_CALLERS = {"anthropic": _anthropic, "openai_compatible": _openai_compatible}


def generate_text(system: str, prompt: str, max_tokens: int = 16000) -> LLMResult:
    """Gọi model, trả văn bản. `prompt` phải đã che định danh."""
    cfg = config()
    if not cfg.api_key:
        raise RuntimeError(f"Chưa có khoá LLM cho '{cfg.provider}' (tên biến xem api_key_env trong config/llm.yaml)")
    start = time.time()
    try:
        result = _CALLERS[cfg.protocol](cfg, system, prompt, max_tokens)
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

