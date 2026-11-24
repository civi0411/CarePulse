"""
Tests cho Chương 16 — Phân Tầng Nguồn Quyết Định 3 Cấp ML/DL.

Đảm bảo:
1. LightGBM output KHÔNG bao giờ là TIER_A
2. Safety Grid không nhận input Tier B trực tiếp
3. Circuit breaker trả None khi timeout
4. SHADOW model không tạo advisory event
5. Registry guard đúng giữa SHADOW vs ACTIVE
"""

import time
import pytest
from unittest.mock import MagicMock, patch
from pathlib import Path

from core.infrastructure.ml.circuit_breaker import ModelCircuitBreaker, CircuitState
from core.infrastructure.ml.model_registry import ModelRegistry
from core.infrastructure.ml.early_warning import LightGBMEarlyWarning, EarlyWarningResult

# Đường dẫn registry thực trong project
_REGISTRY_PATH = Path(__file__).parent.parent.parent.parent / "models" / "registry.yaml"


# ---------------------------------------------------------------------------
# Test 1: LightGBM output KHÔNG được là TIER_A
# ---------------------------------------------------------------------------
def test_lightgbm_output_is_always_tier_b():
    """EarlyWarningResult.tier phải là 'TIER_B_ADVISORY', không được là 'TIER_A'."""
    import numpy as np

    model = LightGBMEarlyWarning.__new__(LightGBMEarlyWarning)
    model._available = True
    mock_sess = MagicMock()
    # Giả lập xác suất AKI cao = 0.82
    mock_sess.run.return_value = [None, [[0.18, 0.82]]]
    model._sess = mock_sess
    model._explain_shap = lambda f: ["Creatinine tăng", "MAP thấp"]

    result = model.predict(np.zeros((1, 10), dtype="float32"))

    assert result is not None, "Prob 0.82 phải sinh advisory card"
    assert result.tier == "TIER_B_ADVISORY", (
        f"Tier phải là TIER_B_ADVISORY, nhận được: {result.tier}"
    )
    assert result.display_color == "YELLOW", "Advisory card phải màu vàng (không phải đỏ)"
    # Đảm bảo không có trường auto_commit, safety_block
    result_fields = {f.name for f in result.__class__.__dataclass_fields__.values()}
    assert "auto_commit" not in result_fields
    assert "safety_block" not in result_fields


# ---------------------------------------------------------------------------
# Test 2: LightGBM prob thấp → trả None, không hiển thị card
# ---------------------------------------------------------------------------
def test_lightgbm_low_prob_returns_none():
    """Khi prob < 0.50 (LOW_RISK), predict() phải trả None — không hiện card."""
    import numpy as np

    model = LightGBMEarlyWarning.__new__(LightGBMEarlyWarning)
    model._available = True
    mock_sess = MagicMock()
    mock_sess.run.return_value = [None, [[0.72, 0.28]]]  # prob = 0.28 (thấp)
    model._sess = mock_sess
    model._explain_shap = lambda f: []

    result = model.predict(np.zeros((1, 10), dtype="float32"))
    assert result is None, "Prob thấp không được tạo advisory card"


# ---------------------------------------------------------------------------
# Test 3: Circuit breaker trả None khi model timeout
# ---------------------------------------------------------------------------
def test_circuit_breaker_returns_none_on_timeout():
    """CB phải trả None khi fn timeout — không raise exception ra clinical flow."""
    cb = ModelCircuitBreaker(model_id="test_slow_model", timeout_s=0.1, failure_threshold=1)

    def slow_fn():
        time.sleep(2.0)

    result = cb.call(slow_fn)

    assert result is None
    assert cb.state == CircuitState.OPEN


# ---------------------------------------------------------------------------
# Test 4: Sau failure_threshold lỗi → circuit OPEN → subsequent calls trả None ngay
# ---------------------------------------------------------------------------
def test_circuit_open_blocks_subsequent_calls():
    """Sau 3 lỗi liên tiếp, circuit OPEN phải chặn tất cả calls tiếp theo."""
    cb = ModelCircuitBreaker(
        model_id="test_broken", timeout_s=0.5, failure_threshold=3, recovery_timeout_s=3600
    )

    def failing_fn():
        raise RuntimeError("Model crashed")

    # 3 lỗi → OPEN
    for _ in range(3):
        cb.call(failing_fn)

    assert cb.state == CircuitState.OPEN

    # Call thứ 4 phải trả None ngay (không gọi fn)
    call_count = 0

    def counting_fn():
        nonlocal call_count
        call_count += 1

    cb.call(counting_fn)
    assert call_count == 0, "Circuit OPEN không được gọi fn"


# ---------------------------------------------------------------------------
# Test 5: SHADOW model không được tạo advisory event
# ---------------------------------------------------------------------------
def test_shadow_model_raises_error_on_create_advisory():
    """ModelRegistry.create_advisory_event phải raise ValueError cho SHADOW model."""
    registry = ModelRegistry(config_path=_REGISTRY_PATH)

    # VinDr-CXR hiện đang SHADOW
    with pytest.raises(ValueError, match="SHADOW model không được tạo advisory"):
        registry.create_advisory_event(
            model_id="vindrcxr_densenet_v2",
            payload={"finding": "CONSOLIDATION", "conf": 0.92},
        )


# ---------------------------------------------------------------------------
# Test 6: ACTIVE model có thể tạo advisory event với tier đúng
# ---------------------------------------------------------------------------
def test_active_model_creates_tier_b_advisory():
    """ACTIVE model (LightGBM) phải tạo advisory event với tier='TIER_B_ADVISORY'."""
    registry = ModelRegistry(config_path=_REGISTRY_PATH)

    event = registry.create_advisory_event(
        model_id="lgbm_aki_sepsis_v1",
        payload={"aki_48h_prob": 0.78, "shap": ["Creatinine", "MAP"]},
    )

    assert event["tier"] == "TIER_B_ADVISORY"
    assert event["status_pending"] == "PENDING_CLINICIAN_CONFIRM"
    assert event["model_id"] == "lgbm_aki_sepsis_v1"


# ---------------------------------------------------------------------------
# Test 7: CXR fallback đúng khi circuit OPEN
# ---------------------------------------------------------------------------
def test_cxr_fallback_uses_ris_text_when_circuit_open():
    """Khi VinDr-CXR circuit OPEN, get_cxr_finding phải trả RIS_TEXT_FALLBACK (Tier A)."""
    registry = ModelRegistry(config_path=_REGISTRY_PATH)
    ris_text = "X-quang ngực: Đông đặc thùy dưới phổi phải, phù hợp viêm phổi."

    with patch.object(registry, "_is_circuit_open", return_value=True):
        result = registry.get_cxr_finding(ris_text=ris_text, dicom_pixels=None)

    assert result["source"] == "RIS_TEXT_FALLBACK"
    assert result["tier"] == "TIER_A_CERTIFIED"  # RIS từ BS CĐHA ký = Tier A
    assert "đông đặc" in result["finding_text"].lower()


# ---------------------------------------------------------------------------
# Test 8: Registry không tìm thấy model → create_advisory_event raise ValueError
# ---------------------------------------------------------------------------
def test_unknown_model_raises_value_error():
    """Model không có trong registry phải raise ValueError rõ ràng."""
    registry = ModelRegistry(config_path=_REGISTRY_PATH)

    with pytest.raises(ValueError, match="không có trong registry"):
        registry.create_advisory_event(
            model_id="nonexistent_model_xyz",
            payload={},
        )
