"""Chính sách nhà cung cấp LLM được duyệt (Bất biến 4): nguồn duy nhất là config/llm.yaml.

Mọi lời gọi LLM (dược sĩ qua client.py, điều dưỡng qua llm_adapter.py) phân giải cấu hình tại đây:
- nhà cung cấp phải được chọn tường minh (LLM_PROVIDER hoặc gateway.provider), không suy đoán theo khoá có sẵn;
- model chính là LLM_MODEL (mặc định default_model); `models` chỉ là danh sách dự phòng, thử theo thứ tự FIFO
  khi model chính không còn khả dụng (xem ResolvedLLM.models);
- base_url chỉ lấy từ file chính sách.
Vi phạm thì ném LLMPolicyError: bên gọi chuyển sang Safe Mode thay vì gửi dữ liệu đi nơi khác.
"""
from __future__ import annotations

import functools
from dataclasses import dataclass
from pathlib import Path

import yaml

from core.clinical_domains.pharmacy.common import env

POLICY_FILE = env.ROOT / "config" / "llm.yaml"
PROTOCOLS = ("anthropic", "openai_compatible")


class LLMPolicyError(RuntimeError):
    """Cấu hình LLM không thuộc chính sách được duyệt, hoặc chưa chọn nhà cung cấp."""


@dataclass(frozen=True)
class ProviderPolicy:
    name: str
    protocol: str
    base_url: str
    api_key_env: tuple[str, ...]
    default_model: str
    models: tuple[str, ...]                          # dự phòng FIFO, không giới hạn lựa chọn LLM_MODEL
    server_side_fallback_models: tuple[str, ...] = ()
    reasoning_toggle: bool = False


@dataclass(frozen=True)
class GatewaySettings:
    provider: str
    temperature: float
    top_p: float
    max_output_tokens: int
    timeout_seconds: float
    max_retries: int
    disable_reasoning: bool


@dataclass(frozen=True)
class LLMPolicy:
    gateway: GatewaySettings
    providers: dict[str, ProviderPolicy]


@dataclass(frozen=True)
class ResolvedLLM:
    """Nhà cung cấp đã đối chiếu chính sách, chuỗi model và khoá đọc từ môi trường (rỗng nếu chưa có).

    `models` là chuỗi FIFO không trùng lặp: [0] là model chính, phần sau là dự phòng theo thứ tự trong llm.yaml.
    Bên gọi chỉ chuyển sang model kế tiếp khi model hiện tại không khả dụng.
    """
    provider: ProviderPolicy
    models: tuple[str, ...]
    api_key: str

    @property
    def model(self) -> str:
        return self.models[0]


def _provider(name: str, raw: dict) -> ProviderPolicy:
    policy = ProviderPolicy(
        name=name,
        protocol=raw["protocol"],
        base_url=raw["base_url"].rstrip("/"),
        api_key_env=tuple(raw["api_key_env"]),
        default_model=raw["default_model"],
        models=tuple(raw["models"]),
        server_side_fallback_models=tuple(raw.get("server_side_fallback_models", ())),
        reasoning_toggle=bool(raw.get("reasoning_toggle", False)),
    )
    if policy.protocol not in PROTOCOLS:
        raise LLMPolicyError(f"{name}: protocol '{policy.protocol}' không được hỗ trợ")
    return policy


@functools.cache
def load_policy(path: Path = POLICY_FILE) -> LLMPolicy:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return LLMPolicy(
        gateway=GatewaySettings(**raw["gateway"]),
        providers={name.lower(): _provider(name.lower(), cfg) for name, cfg in raw["providers"].items()},
    )


def resolve(policy: LLMPolicy | None = None) -> ResolvedLLM:
    """Phân giải nhà cung cấp/model theo chính sách. Biến môi trường thật luôn thắng file .env."""
    policy = policy or load_policy()
    name = (env.get("LLM_PROVIDER") or policy.gateway.provider).strip().lower()
    if not name:
        raise LLMPolicyError("Chưa chọn nhà cung cấp LLM (LLM_PROVIDER hoặc gateway.provider trong config/llm.yaml)")
    provider = policy.providers.get(name)
    if provider is None:
        raise LLMPolicyError(f"Nhà cung cấp '{name}' không có trong danh sách được duyệt")
    primary = env.get("LLM_MODEL") or provider.default_model
    models = tuple(dict.fromkeys((primary, *provider.models)))   # giữ thứ tự, bỏ trùng với model chính
    api_key = next((env.get(k) for k in provider.api_key_env if env.get(k)), "")
    return ResolvedLLM(provider=provider, models=models, api_key=api_key)
