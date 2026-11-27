"""Hierarchical Mondrian Conformal Abstention Gate for Lane-2 Diagnostic Suggestions.

- Phân tầng Mondrian theo (syndrome_cluster, age_group, severity_tier).
- Tự động gộp phân cấp (Hierarchical Pooling) lên tầng cha / toàn cục khi cỡ mẫu nhóm n_g < 30.
- ABSTAIN chỉ gắn cho nhãn chẩn đoán Làn 2, TUYỆT ĐỐI KHÔNG tắt Phanh an toàn Làn 1.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple
from pydantic import BaseModel, Field


class ConformalDecision(BaseModel):
    """Kết quả kiểm định Conformal Prediction cho gợi ý chẩn đoán Làn 2."""

    prediction_set: List[str] = Field(default_factory=list)
    abstain_diagnosis: bool = False
    stratum_used: str = "global"
    calibration_n: int = 0
    pooled_to_parent: bool = False
    q_hat: float = 1.0
    lane1_safety_untouched: bool = True
    clinician_notice: str = ""


class HierarchicalMondrianConformalGate:
    """Bộ kiểm định độ phủ Conformal phân cấp có tự động gộp nhóm n_g < 30."""

    MIN_STRATUM_SIZE = 30

    def __init__(self, alpha: float = 0.10) -> None:
        self.alpha = max(0.01, min(0.5, float(alpha)))
        # Lưu non-conformity scores s_i = 1 - p(y_true | x_i) theo tầng
        self._strata_scores: Dict[str, List[float]] = {}

    def fit_calibration(
        self,
        calibration_records: List[Dict[str, object]],
    ) -> None:
        """Nạp dữ liệu hiệu chuẩn gồm {syndrome_cluster, age_group, severity_tier, true_prob}."""
        self._strata_scores.clear()
        for rec in calibration_records:
            syn = str(rec.get("syndrome_cluster") or "GENERAL")
            age_g = str(rec.get("age_group") or "ADULT")
            sev = str(rec.get("severity_tier") or "MODERATE")
            p_true = max(0.0, min(1.0, float(rec.get("true_prob", 0.5))))
            score = round(1.0 - p_true, 6)

            keys = (
                f"{syn}|{age_g}|{sev}",
                f"{syn}|{age_g}",
                syn,
                "global",
            )
            for k in keys:
                self._strata_scores.setdefault(k, []).append(score)

    @staticmethod
    def _conformal_quantile(scores: List[float], alpha: float) -> float:
        if not scores:
            return 1.0
        sorted_s = sorted(scores)
        n = len(sorted_s)
        idx = math.ceil((n + 1) * (1.0 - alpha)) - 1
        idx = max(0, min(n - 1, idx))
        return float(sorted_s[idx])

    def select_stratum_with_pooling(
        self,
        syndrome_cluster: str,
        age_group: str = "ADULT",
        severity_tier: str = "MODERATE",
    ) -> Tuple[str, List[float], bool]:
        """Chọn nhóm cụ thể nếu n_g >= 30; ngược lại gộp dần lên tầng cha -> global."""
        candidates = (
            f"{syndrome_cluster}|{age_group}|{severity_tier}",
            f"{syndrome_cluster}|{age_group}",
            syndrome_cluster,
            "global",
        )
        for idx, key in enumerate(candidates):
            scores = self._strata_scores.get(key, [])
            if len(scores) >= self.MIN_STRATUM_SIZE:
                return key, scores, idx > 0
        global_scores = self._strata_scores.get("global", [])
        return "global", global_scores, True

    def evaluate(
        self,
        candidate_probs: Dict[str, float],
        *,
        syndrome_cluster: str = "GENERAL",
        age_group: str = "ADULT",
        severity_tier: str = "MODERATE",
    ) -> ConformalDecision:
        """Tính tập dự đoán C(x) và cờ ABSTAIN Làn 2 (giữ nguyên 100% Phanh an toàn Làn 1)."""
        stratum, scores, pooled = self.select_stratum_with_pooling(
            syndrome_cluster=syndrome_cluster,
            age_group=age_group,
            severity_tier=severity_tier,
        )
        q_hat = self._conformal_quantile(scores, self.alpha) if scores else 0.85

        pred_set = [
            label
            for label, prob in sorted(candidate_probs.items(), key=lambda kv: kv[1], reverse=True)
            if (1.0 - float(prob)) <= q_hat
        ]
        abstain = len(pred_set) != 1
        notice = (
            "Độ bất định cao trên gợi ý chẩn đoán — Cần Bác sĩ hội chẩn chuyên khoa / bổ sung CLS phân biệt (Phanh an toàn Làn 1 vẫn hoạt động bình thường)."
            if abstain
            else f"Nhãn gợi ý đơn nhất trong tập tin cậy {(1 - self.alpha)*100:.0f}%."
        )
        return ConformalDecision(
            prediction_set=pred_set,
            abstain_diagnosis=abstain,
            stratum_used=stratum,
            calibration_n=len(scores),
            pooled_to_parent=pooled,
            q_hat=round(q_hat, 4),
            lane1_safety_untouched=True,
            clinician_notice=notice,
        )

