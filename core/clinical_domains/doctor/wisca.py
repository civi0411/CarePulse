"""
WISCA (Weighted-Incidence Syndromic Combination Antibiogram) Engine (v4.1).
Tính xác suất bao phủ kinh nghiệm bằng công thức tổng có trọng số (KHÔNG dùng tích xác suất):
    P(cover) = sum_i (p_i * s_i)
Kèm khoảng tin cậy Wilson 95% theo cỡ mẫu n phân lập tại bệnh viện.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml


def wilson_confidence_interval(p: float, n: int, z: float = 1.96) -> tuple[float, float]:
    """Tính khoảng tin cậy Wilson 95% cho tỷ lệ p với cỡ mẫu n."""
    if n <= 0:
        return (0.0, 1.0)
    p = max(0.0, min(1.0, p))
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


class WISCAEngine:
    """Tính toán xác suất bao phủ kháng sinh kinh nghiệm theo hội chứng & kháng sinh đồ nội viện."""

    def __init__(self, tenants_root: Optional[Path] = None):
        root = Path(__file__).resolve().parents[3]
        self.tenants_root = tenants_root or (root / "knowledge" / "hospital_tenants")

    def load_tenant_antibiogram(self, tenant_id: str = "default_demo_hospital") -> Dict[str, Any]:
        path = self.tenants_root / tenant_id / "wisca_antibiogram.yaml"
        if not path.exists():
            path = self.tenants_root / "default_demo_hospital" / "wisca_antibiogram.yaml"
        if not path.exists():
            return {}
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}

    def compute_coverage(
        self,
        syndrome_id: str,
        regimen_drugs: List[str],
        tenant_id: str = "default_demo_hospital",
    ) -> Dict[str, Any]:
        """
        Tính P(cover) = sum_i (p_i * s_i) cho phác đồ đơn trị hoặc phối hợp.
        Với phác đồ phối hợp nhiều thuốc (A + B), độ nhạy trên tác nhân i:
            s_i_combo = 1 - prod_d (1 - s_{i,d})  (xấp xỉ độc lập giữa hai cơ chế kháng sinh khác nhau)
        Tổng trên các tác nhân i:
            P(cover) = sum_i (p_i * s_i_combo)
        """
        data = self.load_tenant_antibiogram(tenant_id)
        syndromes = data.get("syndromes", {})
        syn = syndromes.get(syndrome_id)
        if not syn:
            return {
                "syndrome_id": syndrome_id,
                "tenant_id": tenant_id,
                "regimen": regimen_drugs,
                "coverage_probability": None,
                "ci_95": None,
                "status": "NO_ANTIBIOGRAM_DATA",
                "warning": f"Chưa có dữ liệu kháng sinh đồ nội viện cho hội chứng '{syndrome_id}'.",
            }

        pathogens = syn.get("pathogens", [])
        total_n = int(syn.get("sample_size_n", 0))
        drugs_clean = [d.lower().strip() for d in regimen_drugs]

        total_p_weight = sum(float(p.get("incidence_weight", 0.0)) for p in pathogens) or 1.0
        weighted_cover = 0.0
        breakdown = []

        for path in pathogens:
            p_i = float(path.get("incidence_weight", 0.0)) / total_p_weight
            suscept_map = {k.lower(): float(v) for k, v in (path.get("susceptibility", {})).items()}
            # Xác suất bao phủ trên tác nhân i khi phối hợp các thuốc trong phác đồ
            miss_prob = 1.0
            matched_s = {}
            for d in drugs_clean:
                s_val = None
                for k, v in suscept_map.items():
                    if k in d or d in k:
                        s_val = v
                        break
                if s_val is not None:
                    matched_s[d] = s_val
                    miss_prob *= (1.0 - s_val)
            s_i = round(1.0 - miss_prob, 4) if matched_s else 0.0
            contrib = p_i * s_i
            weighted_cover += contrib
            breakdown.append({
                "pathogen": path.get("name"),
                "incidence_weight": round(p_i, 4),
                "susceptibility": s_i,
                "contribution": round(contrib, 4),
            })

        cov = round(weighted_cover, 4)
        ci_low, ci_high = wilson_confidence_interval(cov, total_n)

        return {
            "syndrome_id": syndrome_id,
            "tenant_id": tenant_id,
            "regimen": regimen_drugs,
            "coverage_probability": cov,
            "coverage_percent": round(cov * 100.0, 1),
            "ci_95": [ci_low, ci_high],
            "sample_size_n": total_n,
            "antibiogram_year": data.get("year"),
            "status": "COMPUTED",
            "pathogen_breakdown": breakdown,
        }


wisca_engine = WISCAEngine()

