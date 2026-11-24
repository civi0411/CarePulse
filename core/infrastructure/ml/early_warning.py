"""
LightGBM Early Warning — Tier B Advisory (Chương 16 §16.4).

Output luôn là EarlyWarningResult với tier='TIER_B_ADVISORY'.
KHÔNG kích hoạt Safety Grid, KHÔNG auto-commit — chỉ tạo advisory card.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

import numpy as np

log = logging.getLogger(__name__)


@dataclass
class EarlyWarningResult:
    """
    Kết quả cảnh báo sớm từ ML model — TIER B ADVISORY.

    Không có trường auto_commit, safety_block hay tier_a_trigger.
    Những trường đó thuộc về Tier A certified facts từ LIS.
    """
    model_id: str
    prediction_label: str           # "AKI_48H_HIGH_RISK" | "SEPSIS_6H_ALERT" | ...
    probability: float              # 0.0 – 1.0
    shap_top_features: list[str] = field(default_factory=list)
    tier: str = "TIER_B_ADVISORY"  # Bất biến — không được override
    suggested_action: str = ""
    display_color: str = "YELLOW"  # Luôn vàng (không phải đỏ của phanh Tier A)


class LightGBMEarlyWarning:
    """
    Wrapper cho LightGBM ONNX AKI/Sepsis early warning model.

    Chạy trên CPU (< 15ms), trả EarlyWarningResult Tier B.
    Phải được bọc trong ModelCircuitBreaker khi gọi từ pipeline.
    """

    # Ngưỡng hiển thị advisory (thấp hơn → không hiện card)
    HIGH_RISK_THRESHOLD = 0.70
    MODERATE_THRESHOLD = 0.50

    def __init__(self, model_path: str) -> None:
        try:
            import onnxruntime as ort
            self._sess = ort.InferenceSession(
                model_path, providers=["CPUExecutionProvider"]
            )
            self._available = True
        except Exception as exc:
            log.warning("LightGBM ONNX không nạp được: %s — model unavailable", exc)
            self._sess = None
            self._available = False

    @property
    def available(self) -> bool:
        return self._available

    def predict(self, features: np.ndarray) -> Optional[EarlyWarningResult]:
        """
        Chạy inference. Trả None nếu model unavailable hoặc risk thấp.
        Caller phải bọc trong ModelCircuitBreaker.call() để xử lý timeout.
        """
        if not self._available or self._sess is None:
            return None

        raw = self._sess.run(None, {"X": features.astype(np.float32)})[1]
        proba_row = np.asarray(raw)
        prob = float(proba_row[0, 1])
        shap_feats = self._explain_shap(features)

        if prob >= self.HIGH_RISK_THRESHOLD:
            label = "AKI_48H_HIGH_RISK"
            action = "Kiểm tra Creatinine STAT & theo dõi nước tiểu?"
        elif prob >= self.MODERATE_THRESHOLD:
            label = "AKI_48H_MODERATE_RISK"
            action = "Theo dõi Input/Output nước tiểu (giờ)"
        else:
            return None  # Không hiển thị card risk thấp

        return EarlyWarningResult(
            model_id="lgbm_aki_v1",
            prediction_label=label,
            probability=prob,
            shap_top_features=shap_feats,
            tier="TIER_B_ADVISORY",
            suggested_action=action,
        )

    def _explain_shap(self, features: np.ndarray) -> list[str]:
        # shortcut: pre-computed feature names từ training; upgrade: shap.TreeExplainer
        return ["Creatinine tăng", "MAP thấp", "Nước tiểu giảm"][:3]
