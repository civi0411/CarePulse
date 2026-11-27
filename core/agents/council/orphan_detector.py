"""Deterministic Orphan Anomaly Detector, Double-Fault Orthogonal Guard & Unmasking Engine."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Set
import networkx as nx
from pydantic import BaseModel, Field

from core.domain.encounter import Encounter
from core.domain.timeline import DerivedTimeline


class DrugLabAttribution(BaseModel):
    """Giải thích bất thường CLS do thuốc, kèm trạng thái Chốt Trực Giao (Double-Fault Guard)."""

    lab_key: str
    drug_name: str
    is_artifact: bool
    interference_type: str
    orthogonal_guard_passed: bool
    guard_reason: str
    source_id: str = "src-clinical-kg"


class UnmaskingAlert(BaseModel):
    """Cảnh báo tình huống cấp cứu bị thuốc đang dùng che khuất triệu chứng."""

    masked_condition: str
    masking_drug: str
    evidence_summary: str
    recommended_action: str
    severity: str = "HIGH"


class AnomalyClassificationResult(BaseModel):
    """Kết quả phân hoạch bất thường lâm sàng 4 giỏ cho Blackboard & Virtual MDT."""

    explained_by_primary: List[str] = Field(default_factory=list)
    explained_by_comorbidity: List[str] = Field(default_factory=list)
    explained_by_drug: List[DrugLabAttribution] = Field(default_factory=list)
    orphan_anomalies: List[str] = Field(default_factory=list)
    unmasking_alerts: List[UnmaskingAlert] = Field(default_factory=list)


class DoubleFaultGuard:
    """Chốt Trực Giao ngăn Explain-Away che mất bệnh lý thật (vd: Corticoid+WBC vẫn phải kiểm PCT)."""

    # Quy tắc chốt trực giao: (drug_key, lab_key) -> (orthogonal_keys, safe_upper_bound, description)
    _ORTHOGONAL_RULES: Dict[tuple[str, str], tuple[tuple[str, ...], float, str]] = {
        ("methylprednisolone", "6690-2"): (("pct", "33959-8"), 0.5, "Corticoid tăng WBC nhưng phải kiểm Procalcitonin < 0.5 ng/mL"),
        ("prednisolone", "6690-2"): (("pct", "33959-8"), 0.5, "Corticoid tăng WBC nhưng phải kiểm Procalcitonin < 0.5 ng/mL"),
        ("sulfamethoxazole-trimethoprim", "2160-0"): (("urea", "bun", "3094-0", "cystatin_c"), 10.0, "Trimethoprim tăng Cr giả nhưng cần Urê/Cystatin C bình thường"),
    }

    @classmethod
    def check_orthogonal_safety(
        cls,
        drug_key: str,
        loinc: str,
        labs: Dict[str, Any],
    ) -> tuple[bool, str]:
        """Trả (True, lý do) chỉ khi có chỉ số trực giao âm tính xác nhận; ngược lại giữ cảnh báo."""
        rule = cls._ORTHOGONAL_RULES.get((drug_key.lower(), loinc))
        if rule is None:
            return True, "Không yêu cầu chốt trực giao bổ sung."

        orth_keys, upper, desc = rule
        for ok in orth_keys:
            raw = labs.get(ok)
            val = raw.get("value") if isinstance(raw, dict) else raw
            if isinstance(val, (int, float)):
                if float(val) < upper:
                    return True, f"Đạt chốt trực giao ({ok}={val} < {upper}): {desc}"
                return False, f"TRƯỢT chốt trực giao ({ok}={val} >= {upper}) — không được bỏ qua khả năng bệnh lý thực!"
        return False, f"Thiếu xét nghiệm trực giao ({'/'.join(orth_keys)}) — cần đặt XN kiểm chứng trước khi quy cho thuốc."


class UnmaskingDetector:
    """Phát hiện các cấp cứu bị thuốc đang dùng che mất triệu chứng kinh điển."""

    _BETA_BLOCKERS = ("bisoprolol", "metoprolol", "propranolol", "carvedilol", "atenolol", "nebivolol")
    _SGLT2I = ("dapagliflozin", "empagliflozin", "canagliflozin")
    _ANTIPYRETICS = ("paracetamol", "acetaminophen", "methylprednisolone", "prednisolone", "ibuprofen")

    @classmethod
    def detect(cls, encounter: Encounter, labs: Dict[str, float]) -> List[UnmaskingAlert]:
        alerts: List[UnmaskingAlert] = []
        meds = [m.lower() for m in getattr(encounter, "active_medications", [])]
        meds += [getattr(o, "item_name", "").lower() for o in getattr(encounter, "orders", [])]
        vitals = getattr(encounter, "vitals", {}) or {}

        sbp = vitals.get("sbp")
        hr = vitals.get("hr") or vitals.get("heart_rate")
        lactate = labs.get("lactate") or labs.get("2524-7")
        # 1. Beta-blocker che nhịp nhanh phản xạ trong sốc/tụt huyết áp
        if any(bb in m for m in meds for bb in cls._BETA_BLOCKERS):
            if (isinstance(sbp, (int, float)) and sbp < 100) and (isinstance(hr, (int, float)) and hr < 90):
                if lactate is not None and lactate >= 2.0:
                    alerts.append(UnmaskingAlert(
                        masked_condition="Sốc / Giảm tưới máu mô bị che nhịp nhanh",
                        masking_drug="Beta-blocker",
                        evidence_summary=f"SBP={sbp} mmHg, Lactate={lactate} mmol/L nhưng HR={hr} l/p do chẹn beta.",
                        recommended_action="Đánh giá tưới máu ngoại biên, siêu âm IVC/tim và cân nhắc tạm ngưng Beta-blocker.",
                    ))

        # 2. SGLT2i che đường huyết cao trong DKA (Euglycemic DKA)
        ph = labs.get("ph") or labs.get("2744-1")
        hco3 = labs.get("hco3") or labs.get("1960-4")
        glu = labs.get("glucose") or labs.get("2345-7")
        if any(s in m for m in meds for s in cls._SGLT2I):
            if ((ph is not None and ph < 7.30) or (hco3 is not None and hco3 < 18.0)) and (glu is None or glu < 13.9):
                alerts.append(UnmaskingAlert(
                    masked_condition="Nhiễm toan ceton đường huyết bình thường (Euglycemic DKA)",
                    masking_drug="SGLT2 inhibitor",
                    evidence_summary=f"Toan chuyển hóa (pH={ph}, HCO3-={hco3}) dù Glucose={glu} mmol/L không cao.",
                    recommended_action="Định lượng Beta-hydroxybutyrate/Ceton máu khẩn và ngưng SGLT2i ngay.",
                    severity="CRITICAL",
                ))

        # 3. Hạ sốt / Corticoid che sốt trong nhiễm khuẩn nặng
        temp = vitals.get("temp")
        pct = labs.get("pct") or labs.get("33959-8")
        crp = labs.get("crp") or labs.get("1988-5")
        if any(ap in m for m in meds for ap in cls._ANTIPYRETICS):
            if isinstance(temp, (int, float)) and temp < 37.5 and ((pct is not None and pct >= 0.5) or (crp is not None and crp >= 50.0)):
                alerts.append(UnmaskingAlert(
                    masked_condition="Nhiễm khuẩn nặng bị che dấu hiệu sốt",
                    masking_drug="Hạ sốt / Corticoid",
                    evidence_summary=f"Thân nhiệt {temp}°C nhưng CRP={crp} / PCT={pct} tăng cao.",
                    recommended_action="Không loại trừ nhiễm khuẩn tiến triển; đánh giá ổ nhiễm và cấy vi sinh.",
                    severity="MODERATE",
                ))

        return alerts


class OrphanAnomalyDetector:
    """Bộ phân hoạch bất thường 4 giỏ dùng KG + DrugNormalizer + DoubleFaultGuard + entity_resolver."""

    def __init__(self, kg: Optional[nx.MultiDiGraph] = None) -> None:
        self._kg = kg

    def _get_kg(self) -> nx.MultiDiGraph:
        if self._kg is None:
            from core.infrastructure.kg.service import ClinicalKnowledgeGraphService
            self._kg = ClinicalKnowledgeGraphService().graph
        return self._kg

    def _explained_loincs_for_icds(self, G: nx.MultiDiGraph, icds: List[str]) -> Set[str]:
        explained: Set[str] = set()
        for icd in icds:
            code = icd.strip().upper()
            if not G.has_node(code):
                continue
            for _, target, d in G.out_edges(code, data=True):
                if d.get("relation") in ("MONITORED_BY", "INDICATES_WORKUP", "REQUIRES_PREREQUISITE_WORKUP"):
                    explained.add(str(target))
        return explained

    def classify(
        self,
        encounter: Encounter,
        abnormal_lab_keys: List[str],
        timeline: Optional[DerivedTimeline] = None,
    ) -> AnomalyClassificationResult:
        """Phân hoạch danh sách bất thường CLS vào 4 giỏ (Primary / Comorbidity / Drug / ORPHAN)."""
        from core.infrastructure.kg.drug_normalizer import drug_normalizer

        G = self._get_kg()
        tl = timeline or DerivedTimeline.build(encounter)

        raw_labs = dict(encounter.labs or {})
        raw_labs.update(encounter.lab_results or {})
        numeric_labs: Dict[str, float] = {}
        for k, v in raw_labs.items():
            val = v.get("value") if isinstance(v, dict) else v
            if isinstance(val, (int, float)):
                numeric_labs[str(k).lower()] = float(val)

        prim_icds = [encounter.primary_diagnosis.icd10] if encounter.primary_diagnosis else []
        prim_explained = self._explained_loincs_for_icds(G, prim_icds)
        comorb_explained = self._explained_loincs_for_icds(G, list(getattr(encounter, "comorbidities", []) or []))

        active_meds = list(getattr(encounter, "active_medications", []) or [])
        active_meds += [getattr(o, "item_name", "") for o in getattr(encounter, "orders", []) if getattr(o, "status", "") == "active"]

        res = AnomalyClassificationResult(
            unmasking_alerts=UnmaskingDetector.detect(encounter, numeric_labs)
        )

        for key in abnormal_lab_keys:
            k_low = key.strip().lower()
            # Bỏ qua các lab đã bị vô hiệu hóa do can thiệp MAR (w < 0.35)
            fresh = (tl.lab_trends.get(key) or tl.lab_trends.get(k_low) or {}).get("freshness", {})
            if fresh.get("status") == "STALE_BY_INTERVENTION":
                continue

            from core.infrastructure.kg.entity_resolver import entity_resolver
            loinc = entity_resolver.resolve_loinc_code(key)
            if loinc in prim_explained:
                res.explained_by_primary.append(key)
                continue
            if loinc in comorb_explained:
                res.explained_by_comorbidity.append(key)
                continue

            # Kiểm tra giỏ 3: Drug -[ALTERS_LAB]-> LabTest + Chốt Trực Giao
            drug_matched = False
            for med in active_meds:
                if not med:
                    continue
                norm = drug_normalizer.normalize(med)
                d_key = str(norm["key"]).lower() if norm.get("is_mapped") and norm.get("key") else med.strip().lower()
                if not G.has_node(d_key):
                    continue
                for _, target, ed in G.out_edges(d_key, data=True):
                    if ed.get("relation") == "ALTERS_LAB" and str(target) == loinc:
                        ok, reason = DoubleFaultGuard.check_orthogonal_safety(d_key, loinc, raw_labs)
                        attr = DrugLabAttribution(
                            lab_key=key,
                            drug_name=d_key,
                            is_artifact=bool(ed.get("is_artifact", False)),
                            interference_type=ed.get("interference_type", ""),
                            orthogonal_guard_passed=ok,
                            guard_reason=reason,
                            source_id=ed.get("source_id", "src-clinical-kg"),
                        )
                        res.explained_by_drug.append(attr)
                        if ok:
                            drug_matched = True
                        break
                if drug_matched:
                    break

            if not drug_matched:
                res.orphan_anomalies.append(key)

        return res

