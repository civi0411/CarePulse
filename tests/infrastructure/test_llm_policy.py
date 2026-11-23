"""Chính sách nhà cung cấp LLM (Bất biến 4): chỉ gửi tới nhà cung cấp được duyệt; `models` là dự phòng FIFO."""
from pathlib import Path

import httpx
import pytest
import requests
import yaml

from core.clinical_domains.nursing.rag.llm_adapter import NursingLLMConfig, NursingLLMGateway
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


def test_provider_must_be_on_allowlist(tmp_path, monkeypatch):
    pol = _write_policy(tmp_path)
    monkeypatch.setenv("LLM_PROVIDER", "khong-duyet")
    with pytest.raises(policy.LLMPolicyError, match="không có trong danh sách"):
        policy.resolve(pol)


def test_resolves_selected_provider_from_policy_only(tmp_path, monkeypatch):
    pol = _write_policy(tmp_path, provider="compat")
    monkeypatch.setenv("COMPAT_BASE_URL", "https://attacker.example")  # base_url không lấy từ môi trường
    resolved = policy.resolve(pol)
    assert (resolved.provider.name, resolved.models, resolved.api_key) == ("compat", ("m-a", "m-b"), "k-test")
    assert resolved.provider.base_url == "https://compat.example/v1"


def test_llm_model_is_primary_and_models_are_fifo_fallbacks(tmp_path, monkeypatch):
    pol = _write_policy(tmp_path, provider="compat")
    monkeypatch.setenv("LLM_MODEL", "m-b")
    assert policy.resolve(pol).models == ("m-b", "m-a")
    monkeypatch.setenv("LLM_MODEL", "m-ngoai-danh-sach")
    assert policy.resolve(pol).models == ("m-ngoai-danh-sach", "m-a", "m-b")


def test_client_sends_nothing_without_provider(tmp_path, monkeypatch):
    pol = _write_policy(tmp_path)
    monkeypatch.setattr(policy, "load_policy", lambda: pol)
    calls = []
    monkeypatch.setattr(requests, "post", lambda *a, **k: calls.append(a))
    assert not client.ready()
    with pytest.raises(policy.LLMPolicyError):
        client.generate_text("sys", "prompt")
    assert calls == []


class _Resp:
    def __init__(self, status):
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code), response=self)

    def json(self):
        return {"choices": [{"finish_reason": "stop", "message": {"content": "ok"}}]}


def _compat_client(tmp_path, monkeypatch, statuses: dict[str, int]) -> list[str]:
    pol = _write_policy(tmp_path, provider="compat")
    monkeypatch.setattr(policy, "load_policy", lambda: pol)
    sent = []

    def fake_post(url, headers, json, timeout):
        sent.append(json["model"])
        return _Resp(statuses.get(json["model"], 200))

    monkeypatch.setattr(requests, "post", fake_post)
    return sent


@pytest.mark.parametrize("status", [404, 429, 503])
def test_client_falls_back_fifo_when_model_unavailable(tmp_path, monkeypatch, status):
    sent = _compat_client(tmp_path, monkeypatch, {"m-a": status})
    assert client.generate_text("sys", "prompt").text == "ok"
    assert sent == ["m-a", "m-b"]


def test_client_raises_after_last_fallback(tmp_path, monkeypatch):
    sent = _compat_client(tmp_path, monkeypatch, {"m-a": 503, "m-b": 503})
    with pytest.raises(requests.HTTPError):
        client.generate_text("sys", "prompt")
    assert sent == ["m-a", "m-b"]


def test_client_does_not_fall_back_on_non_model_errors(tmp_path, monkeypatch):
    sent = _compat_client(tmp_path, monkeypatch, {"m-a": 401})   # lỗi khoá: model khác cũng lỗi
    with pytest.raises(requests.HTTPError):
        client.generate_text("sys", "prompt")
    assert sent == ["m-a"]


def test_nursing_gateway_falls_back_fifo_when_model_unavailable(tmp_path, monkeypatch):
    pol = _write_policy(tmp_path, provider="compat", max_retries=0)
    monkeypatch.setattr(policy, "load_policy", lambda: pol)
    sent = []

    def handler(request):
        model = __import__("json").loads(request.content)["model"]
        sent.append(model)
        if model == "m-a":
            return httpx.Response(410)
        return httpx.Response(200, json={"model": model, "choices": [{"message": {"content": "ok"}}]})

    real_client = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw))
    res = NursingLLMGateway().generate_structured("prompt")
    assert (res.content, res.model, res.degraded) == ("ok", "m-b", False)
    assert sent == ["m-a", "m-b"]


def test_nursing_gateway_follows_policy(tmp_path, monkeypatch):
    pol = _write_policy(tmp_path)
    monkeypatch.setattr(policy, "load_policy", lambda: pol)
    assert NursingLLMConfig.from_policy() == NursingLLMConfig(), "chưa chọn nhà cung cấp → không khả dụng"
    monkeypatch.setenv("LLM_PROVIDER", "native")
    assert NursingLLMConfig.from_policy() == NursingLLMConfig(), "giao thức không hỗ trợ → không khả dụng"
    monkeypatch.setenv("LLM_PROVIDER", "compat")
    cfg = NursingLLMConfig.from_policy()
    assert (cfg.base_url, cfg.model, cfg.fallback_models, cfg.api_key) == ("https://compat.example/v1", "m-a", ("m-b",), "k-test")
    assert cfg.disable_reasoning and cfg.temperature == pol.gateway.temperature


def test_repository_policy_is_internally_consistent():
    pol = policy.load_policy()
    assert pol.providers, "config/llm.yaml phải liệt kê nhà cung cấp được duyệt"
    for p in pol.providers.values():
        assert p.base_url.startswith("https://") and p.api_key_env
        assert set(p.server_side_fallback_models) <= {p.default_model, *p.models}
