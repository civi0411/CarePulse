"""Chính sách nhà cung cấp LLM (Bất biến 4): chỉ gửi tới nhà cung cấp/model được duyệt, không tự chuyển nơi khác."""
from pathlib import Path

import pytest
import requests
import yaml

from core.clinical_domains.nursing.rag.llm_adapter import NursingLLMConfig
from core.infrastructure.llm import client, policy

SELECTION_ENV = ("LLM_PROVIDER", "LLM_MODEL", "LLM_API_KEY")


def _write_policy(tmp_path: Path, **gateway) -> policy.LLMPolicy:
    raw = {
        "gateway": {"provider": "", "temperature": 0.1, "top_p": 0.8, "max_output_tokens": 256,
                    "timeout_seconds": 5.0, "max_retries": 0, "disable_reasoning": True, **gateway},
        "providers": {
            "compat": {"protocol": "openai_compatible", "base_url": "https://compat.example/v1/",
                       "api_key_env": ["POLICY_TEST_KEY"], "default_model": "m-a", "models": ["m-a", "m-b"],
                       "reasoning_toggle": True},
            "native": {"protocol": "anthropic", "base_url": "https://native.example/v1",
                       "api_key_env": ["POLICY_TEST_KEY"], "default_model": "n-a", "models": ["n-a"],
                       "server_side_fallback_models": ["n-a"]},
        },
    }
    path = tmp_path / "llm.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return policy.load_policy(path)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in SELECTION_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("POLICY_TEST_KEY", "k-test")


def test_no_provider_selected_means_no_llm(tmp_path):
    pol = _write_policy(tmp_path)
    with pytest.raises(policy.LLMPolicyError, match="Chưa chọn"):
        policy.resolve(pol)


def test_provider_and_model_must_be_on_allowlist(tmp_path, monkeypatch):
    pol = _write_policy(tmp_path)
    monkeypatch.setenv("LLM_PROVIDER", "khong-duyet")
    with pytest.raises(policy.LLMPolicyError, match="không có trong danh sách"):
        policy.resolve(pol)
    monkeypatch.setenv("LLM_PROVIDER", "compat")
    monkeypatch.setenv("LLM_MODEL", "m-khong-duyet")
    with pytest.raises(policy.LLMPolicyError, match="không được duyệt"):
        policy.resolve(pol)


def test_resolves_selected_provider_from_policy_only(tmp_path, monkeypatch):
    pol = _write_policy(tmp_path, provider="compat")
    monkeypatch.setenv("COMPAT_BASE_URL", "https://attacker.example")  # base_url không lấy từ môi trường
    resolved = policy.resolve(pol)
    assert (resolved.provider.name, resolved.model, resolved.api_key) == ("compat", "m-a", "k-test")
    assert resolved.provider.base_url == "https://compat.example/v1"
    monkeypatch.setenv("LLM_MODEL", "m-b")
    assert policy.resolve(pol).model == "m-b"


def test_server_side_fallback_only_where_policy_says(tmp_path, monkeypatch):
    pol = _write_policy(tmp_path)
    monkeypatch.setenv("LLM_PROVIDER", "native")
    assert policy.resolve(pol).server_side_fallback
    monkeypatch.setenv("LLM_PROVIDER", "compat")
    assert not policy.resolve(pol).server_side_fallback


def test_default_model_must_be_approved(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text(yaml.safe_dump({
        "gateway": {"provider": "", "temperature": 0, "top_p": 1, "max_output_tokens": 1, "timeout_seconds": 1,
                    "max_retries": 0, "disable_reasoning": False},
        "providers": {"x": {"protocol": "openai_compatible", "base_url": "https://x", "api_key_env": ["K"],
                            "default_model": "ngoai-danh-sach", "models": ["m"]}},
    }), encoding="utf-8")
    with pytest.raises(policy.LLMPolicyError, match="default_model"):
        policy.load_policy(path)


def test_client_sends_nothing_when_model_not_approved(tmp_path, monkeypatch):
    pol = _write_policy(tmp_path, provider="compat")
    monkeypatch.setattr(policy, "load_policy", lambda: pol)
    monkeypatch.setenv("LLM_MODEL", "m-khong-duyet")
    calls = []
    monkeypatch.setattr(requests, "post", lambda *a, **k: calls.append(a))
    assert not client.ready()
    with pytest.raises(policy.LLMPolicyError):
        client.generate_text("sys", "prompt")
    assert calls == []


def test_client_does_not_fall_back_to_other_models_on_rate_limit(tmp_path, monkeypatch):
    pol = _write_policy(tmp_path, provider="compat")
    monkeypatch.setattr(policy, "load_policy", lambda: pol)
    sent = []

    class _RateLimited:
        status_code = 429

        def raise_for_status(self):
            raise requests.HTTPError("429")

    def fake_post(url, headers, json, timeout):
        sent.append((url, json["model"]))
        return _RateLimited()

    monkeypatch.setattr(requests, "post", fake_post)
    with pytest.raises(requests.HTTPError):
        client.generate_text("sys", "prompt")
    assert sent == [("https://compat.example/v1/chat/completions", "m-a")]


def test_nursing_gateway_follows_policy(tmp_path, monkeypatch):
    pol = _write_policy(tmp_path)
    monkeypatch.setattr(policy, "load_policy", lambda: pol)
    assert NursingLLMConfig.from_policy() == NursingLLMConfig(), "chưa chọn nhà cung cấp → không khả dụng"
    monkeypatch.setenv("LLM_PROVIDER", "native")
    assert NursingLLMConfig.from_policy() == NursingLLMConfig(), "giao thức không hỗ trợ → không khả dụng"
    monkeypatch.setenv("LLM_PROVIDER", "compat")
    cfg = NursingLLMConfig.from_policy()
    assert (cfg.base_url, cfg.model, cfg.api_key) == ("https://compat.example/v1", "m-a", "k-test")
    assert cfg.disable_reasoning and cfg.temperature == pol.gateway.temperature


def test_repository_policy_is_internally_consistent():
    pol = policy.load_policy()
    assert pol.providers, "config/llm.yaml phải liệt kê nhà cung cấp được duyệt"
    for p in pol.providers.values():
        assert p.base_url.startswith("https://") and p.api_key_env
        assert set(p.server_side_fallback_models) <= set(p.models)
