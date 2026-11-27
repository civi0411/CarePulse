"""
Deterministic Safety Grid (DDI, eGFR Renal Adjustment, Allergy Cross-reactivity).
100% Code thuần - Tuyệt đối không dùng LLM.
Tự động nạp toàn bộ quy tắc từ knowledge/pharmacist/ (hoặc Knowledge Graph).
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
import yaml

from core.domain.ports import DrugSafetyChecker
from core.clinical_domains.pharmacy.safety_checkers import (
    check_allergy as _check_allergy_fn,
    check_comorbidity_contraindications as _check_comorbidity_fn,
    check_ddi as _check_ddi_fn,
    check_hepatic_safety as _check_hepatic_fn,
    check_iv_compatibility as _check_iv_fn,
    check_pregnancy_and_lactation_safety as _check_maternal_fn,
    check_renal as _check_renal_fn,
    resolve_drug_class_and_r1 as _resolve_r1_fn,
)

logger = logging.getLogger("DeterministicSafetyGrid")

# Cache YAML đã parse theo đường dẫn tuyệt đối để khởi tạo lại DeterministicSafetyGrid tốn <0.1ms thay vì ~570ms
_PARSED_YAML_CACHE: Dict[str, Dict[str, Any]] = {}


class DeterministicSafetyGrid(DrugSafetyChecker):
    """Facade điều phối các cổng kiểm tra an toàn dược tiền định."""

    def __init__(self, knowledge_graph=None, base_path: str = "knowledge"):
        self.kg = knowledge_graph
        self.base_path = Path(base_path)
        if not self.base_path.exists():
            fallback = Path(__file__).resolve().parents[3] / "knowledge"
            if fallback.exists():
                self.base_path = fallback
        self.ddi_rules: List[Dict[str, Any]] = []
        self.renal_rules: List[Dict[str, Any]] = []
        self.allergy_classes: Dict[str, str] = {}
        self.allergy_r1_groups: Dict[str, str] = {}
        self.allergy_mechanism_rules: Dict[str, Any] = {}
        self.cross_reactions: List[Dict[str, Any]] = []
        self.iv_rules: List[Dict[str, Any]] = []
        self.primekg_contraindications: List[Dict[str, Any]] = []
        self.lactmed_rules: Dict[str, Dict[str, Any]] = {}
        self._load_knowledge_rules()

    def _load_yaml_first(self, *rel_paths: str) -> Dict[str, Any]:
        for rel in rel_paths:
            path = self.base_path / rel
            if path.exists():
                cache_key = str(path.resolve())
                if cache_key in _PARSED_YAML_CACHE:
                    return _PARSED_YAML_CACHE[cache_key]
                try:
                    with open(path, encoding="utf-8") as f:
                        loaded = yaml.safe_load(f) or {}
                        _PARSED_YAML_CACHE[cache_key] = loaded
                        return loaded
                except Exception as e:
                    logger.warning("Không thể đọc YAML %s: %s", path, e)
        return {}

    def _load_knowledge_rules(self) -> None:
        """Nạp các quy tắc DDI, Chỉnh liều thận, IV, Dị ứng, Bệnh nền và LactMed từ YAML."""
        self.ddi_rules = self._load_yaml_first("pharmacist/drug_interactions.yaml").get("interactions", [])
        self.renal_rules = self._load_yaml_first("pharmacist/renal_adjustments.yaml").get("adjustments", [])

        allergy_data = self._load_yaml_first("pharmacist/allergy_taxonomy.yaml")
        for c in allergy_data.get("classes", []):
            drug = c.get("drug", "").lower()
            d_class = c.get("drug_class", "").lower()
            r1_grp = (c.get("r1_group") or "").lower()
            if drug and d_class:
                self.allergy_classes[drug] = d_class
            if drug and r1_grp:
                self.allergy_r1_groups[drug] = r1_grp
        self.allergy_mechanism_rules = allergy_data.get("mechanism_rules", {})
        self.cross_reactions = allergy_data.get("cross_reactions", [])

        self.iv_rules = self._load_yaml_first("pharmacist/iv_compatibility.yaml").get("iv_rules", [])
        self.primekg_contraindications = self._load_yaml_first(
            "shared_standards/disease_contraindications.yaml",
            "shared_standards/primekg_disease_contraindications.yaml",
        ).get("disease_contraindications", [])

        lact_data = self._load_yaml_first(
            "shared_standards/lactation_safety.yaml",
            "shared_standards/lactation_safety_rules.yaml",
        )
        for r in lact_data.get("lactation_safety_rules", []):
            d_name = r.get("drug_name", "").lower()
            if d_name:
                self.lactmed_rules[d_name] = r

    def check_drug_safety(
        self,
        proposed_drug: str,
        active_meds: List[str],
        egfr: float | None = None,
        comorbidities: Optional[List[str]] = None,
        is_pregnant: bool = False,
        is_lactating: bool = False,
        trimester: Optional[int] = None,
        age_days: Optional[int] = None,
        max_non_critical_alerts: Optional[int] = None,
        labs: Optional[Dict[str, float]] = None,
        dose_str: str = "",
        daily_dose_g: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Kiểm tra DDI, chỉnh liều thận, tương kỵ IV, bệnh nền, thai kỳ/sữa mẹ và HepaticGuard."""
        ddi_blocks, ddi_warns = _check_ddi_fn(self.ddi_rules, proposed_drug, active_meds)
        renal_blocks, renal_warns = _check_renal_fn(self.renal_rules, proposed_drug, egfr)
        iv_res = self.check_iv_compatibility(proposed_drug, active_meds, age_days=age_days)

        hard_blocks: List[Dict[str, Any]] = ddi_blocks + renal_blocks + iv_res.get("blocks", [])
        warnings: List[Dict[str, Any]] = ddi_warns + renal_warns + iv_res.get("warnings", [])

        if comorbidities:
            comorb_res = self.check_comorbidity_contraindications(proposed_drug, comorbidities)
            hard_blocks.extend(comorb_res.get("blocks", []))
            warnings.extend(comorb_res.get("warnings", []))

        hep_res = self.check_hepatic_safety(
            proposed_drug=proposed_drug,
            comorbidities=comorbidities,
            labs=labs,
            dose_str=dose_str,
            daily_dose_g=daily_dose_g,
        )
        hard_blocks.extend(hep_res.get("blocks", []))
        warnings.extend(hep_res.get("warnings", []))

        if is_pregnant or is_lactating:
            maternal_res = self.check_pregnancy_and_lactation_safety(
                proposed_drug=proposed_drug,
                is_pregnant=is_pregnant,
                is_lactating=is_lactating,
                trimester=trimester,
            )
            hard_blocks.extend(maternal_res.get("blocks", []))
            warnings.extend(maternal_res.get("warnings", []))

        suppressed_count = 0
        if max_non_critical_alerts is not None and len(warnings) > max_non_critical_alerts:
            warnings, suppressed_count = self.apply_alert_budget(warnings, max_non_critical=max_non_critical_alerts)

        rejected_options = self._build_rejected_options(proposed_drug, hard_blocks, egfr, comorbidities)
        return {
            "hard_blocks": hard_blocks,
            "warnings": warnings,
            "suppressed_low_alerts_count": suppressed_count,
            "safe": len(hard_blocks) == 0,
            "rejected_options": rejected_options,
        }

    @staticmethod
    def _build_rejected_options(
        proposed_drug: str,
        hard_blocks: List[Dict[str, Any]],
        egfr: Optional[float],
        comorbidities: Optional[List[str]],
    ) -> List[Dict[str, Any]]:
        rejected = []
        for hb in hard_blocks:
            c_type = hb.get("type", "CONTRAINDICATION_RULE")
            reason = hb.get("mechanism") or hb.get("message") or hb.get("management") or "Hard safety block"
            trigger_vals: Dict[str, Any] = {}
            if "RENAL" in c_type and egfr is not None:
                trigger_vals = {"egfr": egfr, "threshold": hb.get("threshold", 30.0)}
            elif "DDI" in c_type:
                trigger_vals = {"interacting_drugs": hb.get("drug_pair", [])}
            elif "COMORBIDITY" in c_type:
                trigger_vals = {"comorbidity": hb.get("comorbidity")}
            elif "HEPATIC" in c_type:
                trigger_vals = {"comorbidities": comorbidities, "daily_dose_g": hb.get("daily_dose_g")}
            rejected.append({
                "candidate_name": proposed_drug,
                "candidate_type": "drug",
                "reason": reason,
                "contraindication_code": c_type,
                "trigger_values": trigger_vals,
                "source_id": hb.get("source_id", "S-BYT-2147-2026"),
                "alternative_suggested": hb.get("management"),
            })
        return rejected

    @staticmethod
    def apply_alert_budget(warnings: List[Dict[str, Any]], max_non_critical: int = 3) -> tuple[List[Dict[str, Any]], int]:
        """Alert Budget: ưu tiên cảnh báo MAJOR/IV/Renal/Allergy trước, cắt bớt cảnh báo thấp gây mệt mỏi."""
        sev_rank = {"CRITICAL": 0, "MAJOR": 1, "WARNING": 2, "MODERATE": 3, "MINOR": 4, "INFO": 5}
        ordered = sorted(warnings, key=lambda w: sev_rank.get(str(w.get("severity", "WARNING")).upper(), 3))
        if len(ordered) <= max_non_critical:
            return ordered, 0
        return ordered[:max_non_critical], len(ordered) - max_non_critical

    def check_iv_compatibility(
        self,
        proposed_drug: str,
        active_meds: List[str],
        age_days: Optional[int] = None,
    ) -> Dict[str, Any]:
        return _check_iv_fn(self.iv_rules, proposed_drug, active_meds, age_days=age_days)

    def check_bhyt_coverage(self, proposed_drug: str) -> Optional[Dict[str, Any]]:
        """Tra cứu nhanh phạm vi thanh toán BHYT Thông tư 20/2022/TT-BYT (1.037 hoạt chất)."""
        try:
            from core.clinical_domains.pharmacy.rag import bhyt as bhyt_mod, drugs
            d_keys = drugs.detect(proposed_drug)
            if not d_keys:
                return None
            return bhyt_mod.lookup(d_keys, f"bhyt {proposed_drug}")
        except Exception as e:
            logger.debug("BHYT lookup failed for %s: %s", proposed_drug, e)
            return None

    def check_comorbidity_contraindications(self, proposed_drug: str, comorbidities: List[str]) -> Dict[str, Any]:
        return _check_comorbidity_fn(self.primekg_contraindications, proposed_drug, comorbidities)

    def check_hepatic_safety(
        self,
        proposed_drug: str,
        comorbidities: Optional[List[str]] = None,
        labs: Optional[Dict[str, float]] = None,
        dose_str: str = "",
        daily_dose_g: Optional[float] = None,
    ) -> Dict[str, Any]:
        return _check_hepatic_fn(proposed_drug, comorbidities, labs, dose_str, daily_dose_g)

    def check_pregnancy_and_lactation_safety(
        self,
        proposed_drug: str,
        is_pregnant: bool = False,
        is_lactating: bool = False,
        trimester: Optional[int] = None,
    ) -> Dict[str, Any]:
        return _check_maternal_fn(self.lactmed_rules, proposed_drug, is_pregnant, is_lactating, trimester)

    def _resolve_drug_class_and_r1(self, name: str) -> tuple[Optional[str], Optional[str]]:
        return _resolve_r1_fn(self.allergy_classes, self.allergy_r1_groups, name)

    def check_allergy(
        self,
        drug: str,
        allergies: List[str],
        allergy_details: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        return _check_allergy_fn(
            self.allergy_classes,
            self.allergy_r1_groups,
            self.allergy_mechanism_rules,
            self.cross_reactions,
            drug,
            allergies,
            allergy_details,
        )


safety_grid = DeterministicSafetyGrid()

# Đăng ký instance vào domain ports cho Clean Architecture (tránh lateral coupling)
try:
    from core.domain.ports import register_drug_safety_checker
    register_drug_safety_checker(safety_grid)
except Exception as e:
    logger.debug("register_drug_safety_checker skipped: %s", e)
