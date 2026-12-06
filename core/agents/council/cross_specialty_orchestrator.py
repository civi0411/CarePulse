"""Structured Cross-Specialty Virtual MDT Orchestrator (Zero Free-Form Multi-LLM Debate)."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional
import networkx as nx
from pydantic import BaseModel, Field

from core.agents.claim_plan import ClaimPlan, claim_plan_builder
from core.domain.encounter import Encounter
from core.domain.paraclinical import LOINCCanonicalResolver
from core.domain.timeline import DerivedTimeline


class SpecialtyTradeOffCard(BaseModel):
    """Thẻ giải quyết xung đột đa chuyên khoa có cấu trúc từ KG (không tranh luận văn xuôi tự do)."""

    conflict_id: str
    specialty_a: str
    specialty_b: str
    conflict_axis: str
    reconciled_strategy: str
    monitoring_thresholds: List[str] = Field(default_factory=list)
    source_id: str = "src-clinical-kg"


class CrossSpecialtyDecision(BaseModel):
    """Kết quả điều phối hội chẩn xuyên khoa kích hoạt theo 4 ngưỡng điều kiện."""

    mdt_triggered: bool
    trigger_reasons: List[str] = Field(default_factory=list)
    conflict_entropy: float = 0.0
    trade_offs: List[SpecialtyTradeOffCard] = Field(default_factory=list)
    claim_plan: Optional[ClaimPlan] = None
    free_form_debate_used: bool = False  # Bất biến: luôn False


_DEFAULT_CONFLICT_MATRIX: List[Dict[str, Any]] = [
    {
        "conflict_id": "CONF-CARDIO-RENAL",
        "axes": ("cardiovascular", "renal"),
        "specialty_a": "Tim mạch (Suy tim / Quá tải dịch)",
        "specialty_b": "Thận – Hồi sức (KDIGO AKI / Thiểu niệu)",
        "conflict_axis": "Bù dịch nhanh cho AKI vs Nguy cơ phù phổi cấp",
        "reconciled_strategy": "Đánh giá đáp ứng dịch động (Siêu âm IVC / Passive Leg Raise) từng bolus nhỏ 250 mL NaCl 0.9%, theo dõi SpO2 & nước tiểu mỗi giờ.",
        "monitoring_thresholds": ["Nước tiểu >= 0.5 mL/kg/giờ", "SpO2 >= 92%", "Creatinine 24h"],
        "source_id": "src-kdigo-ckd-2024",
    },
    {
        "conflict_id": "CONF-INFECT-HEME",
        "axes": ("acute", "renal"),
        "specialty_a": "Truyền nhiễm / Hô hấp (Nhiễm khuẩn nặng)",
        "specialty_b": "Dược – Thận / Huyết học (Giảm tiểu cầu hoặc eGFR < 50)",
        "conflict_axis": "Kháng sinh phổ rộng liều cao vs Độc tính thận / Xuất huyết",
        "reconciled_strategy": "Ưu tiên Beta-lactam ít độc thận chỉnh liều theo eGFR; tránh phối hợp Aminoglycoside + Vancomycin nếu không bắt buộc; kiểm INR/Tiểu cầu khi dùng cùng thuốc chống đông.",
        "monitoring_thresholds": ["eGFR / CrCl mỗi 24–48h", "Nồng độ đáy TDM", "Tiểu cầu / INR"],
        "source_id": "src-by-cap-2020",
    },
]


class CrossSpecialtyOrchestrator:
    """Điều phối hội chẩn liên chuyên khoa có cấu trúc dựa trên Conflict Entropy + KG."""

    ENTROPY_THRESHOLD = 0.45

    def __init__(self, kg: Optional[nx.MultiDiGraph] = None) -> None:
        self._kg = kg

    def _get_kg(self) -> Optional[nx.MultiDiGraph]:
        if self._kg is None:
            try:
                from core.infrastructure.kg.service import ClinicalKnowledgeGraphService
                self._kg = ClinicalKnowledgeGraphService().graph
            except Exception:
                self._kg = None
        return self._kg

    @staticmethod
    def compute_conflict_entropy(axis_weights: Dict[str, float]) -> float:
        """Tính Shannon entropy chuẩn hóa [0, 1] trên các trục chuyên khoa đang kích hoạt."""
        vals = [max(0.0, float(v)) for v in axis_weights.values() if v > 0]
        if len(vals) <= 1:
            return 0.0
        total = sum(vals)
        probs = [v / total for v in vals]
        raw_h = -sum(p * math.log2(p) for p in probs if p > 0)
        max_h = math.log2(len(vals))
        return round(raw_h / max_h, 4) if max_h > 0 else 0.0

    def _extract_kg_conflicts(self, axes_active: set[str], encounter: Optional[Encounter] = None) -> List[SpecialtyTradeOffCard]:
        cards: List[SpecialtyTradeOffCard] = []
        allowed_hubs: set[str] = set()
        if "cardiovascular" in axes_active:
            allowed_hubs.add("cardiology")
        if "acute" in axes_active:
            allowed_hubs.add("icu_critical_care")
        if "renal" in axes_active or "endocrine" in axes_active:
            allowed_hubs.add("internal_medicine")
        if encounter is not None:
            if getattr(encounter, "age", 50) >= 65:
                allowed_hubs.add("geriatrics")
            if getattr(encounter, "age", 50) < 16:
                allowed_hubs.add("pediatrics")
            if getattr(encounter, "is_pregnant", False):
                allowed_hubs.add("obgyn")
            if any(str(c).startswith(("K", "S", "T", "M51")) for c in getattr(encounter, "comorbidities", [])):
                allowed_hubs.add("surgery")

        G = self._get_kg()
        if G is not None:
            for u, v, d in G.edges(data=True):
                if d.get("relation") == "CONFLICT_RESOLUTION":
                    if allowed_hubs and str(u) not in allowed_hubs:
                        continue
                    sit = G.nodes.get(v, {}).get("clinical_situation") or d.get("conflict_axis") or "Xung đột điều trị đa chuyên khoa"
                    strat = d.get("reconciled_strategy") or d.get("rule") or d.get("action") or ""
                    cards.append(
                        SpecialtyTradeOffCard(
                            conflict_id=f"KG-{u}-{v}",
                            specialty_a=str(u),
                            specialty_b=str(v),
                            conflict_axis=str(sit),
                            reconciled_strategy=str(strat),
                            monitoring_thresholds=list(d.get("monitoring_thresholds") or []),
                            source_id=str(d.get("source_id") or "src-clinical-kg"),
                        )
                    )
        for item in _DEFAULT_CONFLICT_MATRIX:
            ax_a, ax_b = item["axes"]
            if ax_a in axes_active and ax_b in axes_active:
                cards.append(
                    SpecialtyTradeOffCard(
                        conflict_id=item["conflict_id"],
                        specialty_a=item["specialty_a"],
                        specialty_b=item["specialty_b"],
                        conflict_axis=item["conflict_axis"],
                        reconciled_strategy=item["reconciled_strategy"],
                        monitoring_thresholds=item["monitoring_thresholds"],
                        source_id=item["source_id"],
                    )
                )
        return cards

    def evaluate(
        self,
        encounter: Encounter,
        *,
        orphan_anomalies: Optional[List[str]] = None,
        early_warning_score: float = 0.0,
        timeline: Optional[DerivedTimeline] = None,
    ) -> CrossSpecialtyDecision:
        """Kích hoạt hội chẩn có cấu trúc khi thỏa 1 trong 4 điều kiện Adaptive MDT Trigger."""
        tl = timeline or DerivedTimeline.build(encounter)
        orphans = orphan_anomalies or []

        # Xác định trọng số trên các trục cơ quan từ bất thường sinh hiệu/xét nghiệm/bệnh nền
        axis_weights: Dict[str, float] = {}
        labs = dict(encounter.lab_results or {})
        vitals = dict(encounter.vitals or {})

        cr = LOINCCanonicalResolver.get_value(labs, "creatinine")
        egfr = LOINCCanonicalResolver.get_value(labs, "egfr")
        if (cr is not None and cr > 110) or (egfr is not None and egfr < 60) or tl.renal_stability == "AKI_SUSPECTED":
            axis_weights["renal"] = 1.0

        sbp = vitals.get("sbp")
        hr = vitals.get("hr")
        if (isinstance(sbp, (int, float)) and sbp < 95) or (isinstance(hr, (int, float)) and hr >= 110) or any(str(c).startswith("I50") for c in encounter.comorbidities):
            axis_weights["cardiovascular"] = 1.0

        crp = LOINCCanonicalResolver.get_value(labs, "crp")
        spo2 = vitals.get("spo2")
        if (isinstance(crp, (int, float)) and crp >= 50) or (isinstance(spo2, (int, float)) and spo2 < 92):
            axis_weights["acute"] = 1.0

        if any(str(c).startswith("E11") for c in encounter.comorbidities):
            axis_weights["endocrine"] = 0.7

        entropy = self.compute_conflict_entropy(axis_weights)
        deteriorating_axes = sum(1 for w in axis_weights.values() if w >= 1.0)

        reasons: List[str] = []
        if orphans:
            reasons.append(f"Có {len(orphans)} bất thường mồ côi chưa giải thích")
        if entropy >= self.ENTROPY_THRESHOLD and len(axis_weights) >= 2:
            reasons.append(f"Xung đột đa chuyên khoa (Conflict Entropy = {entropy:.2f})")
        if early_warning_score >= 0.50 or deteriorating_axes >= 2:
            reasons.append(f"Nguy cơ diễn tiến nặng ({deteriorating_axes} trục bất thường)")
        if len(encounter.comorbidities) >= 3 or encounter.department_id in ("icu", "cardiology"):
            reasons.append("Ca đa bệnh nền / CKM / Hồi sức tích cực")

        if not reasons:
            return CrossSpecialtyDecision(
                mdt_triggered=False,
                trigger_reasons=[],
                conflict_entropy=entropy,
                trade_offs=[],
                claim_plan=None,
                free_form_debate_used=False,
            )

        trade_offs = self._extract_kg_conflicts(set(axis_weights.keys()), encounter=encounter)
        fact_cat = {
            f"FACT-MDT-{i+1:02d}": f"{t.specialty_a} vs {t.specialty_b}: {t.reconciled_strategy}"
            for i, t in enumerate(trade_offs)
        }
        if not fact_cat:
            fact_cat["FACT-MDT-00"] = f"Hội chẩn đa chuyên khoa ({', '.join(reasons)}) trên mã bệnh {encounter.primary_diagnosis.icd10 if encounter.primary_diagnosis else '—'}"

        plan = claim_plan_builder.build_from_evidence_bundle(
            bundle={"encounterId": encounter.encounter_id, "fact_catalog": fact_cat},
            encounter_id=encounter.encounter_id,
            patient_name=encounter.patient_name,
        )
        return CrossSpecialtyDecision(
            mdt_triggered=True,
            trigger_reasons=reasons,
            conflict_entropy=entropy,
            trade_offs=trade_offs,
            claim_plan=plan,
            free_form_debate_used=False,
        )

