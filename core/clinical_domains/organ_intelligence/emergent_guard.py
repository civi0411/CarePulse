"""Động cơ Cảnh báo Phát sinh, Xung đột Liên cơ quan & Cổng Thực thể vs Chức năng (Làn 1).

Đọc 100% quy tắc từ 3 tệp YAML khai báo trong `knowledge/shared_standards/`:
  1. `cross_organ_conflicts.yaml`
  2. `iatrogenic_and_cascades.yaml`
  3. `functional_organic_redflags.yaml`
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from pydantic import BaseModel, Field

from core.clinical_domains.organ_intelligence.organ_vector import OrganSystemStateVector
from core.domain.paraclinical import LOINCCanonicalResolver

logger = logging.getLogger(__name__)

_STANDARDS_DIR = Path(__file__).resolve().parents[3] / "knowledge" / "shared_standards"
_YAML_CACHE: Dict[str, Dict[str, Any]] = {}


def _load_yaml(filename: str) -> Dict[str, Any]:
    if filename in _YAML_CACHE:
        return _YAML_CACHE[filename]
    p = _STANDARDS_DIR / filename
    data: Dict[str, Any] = {}
    if p.exists():
        try:
            data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        except Exception as exc:
            logger.warning("Không thể đọc %s: %s", p, exc)
    _YAML_CACHE[filename] = data
    return data


class EmergentAlertItem(BaseModel):
    """Cảnh báo bệnh lý mới phát sinh / tổn thương do thuốc / che lấp triệu chứng."""

    rule_id: str
    category: str  # DOUBLE_FAULT | UNMASKING | MULTIMODAL_ORPHAN | CASCADE
    severity: str = "HIGH"
    title: str
    explanation: str
    source_id: str


class CrossOrganConflictItem(BaseModel):
    """Xung đột điều trị giữa hai hệ cơ quan kèm chiến lược dung hòa."""

    conflict_id: str
    organs: List[str] = Field(default_factory=list)
    severity: str = "HIGH"
    reconciled_strategy: str
    source_id: str


class RedFlagGateResult(BaseModel):
    """Cổng bắt buộc loại trừ thực thể nguy kịch trước khi kết luận chức năng."""

    gate_id: str
    severity: str = "CRITICAL"
    mandatory_exclusions: List[str] = Field(default_factory=list)
    missing_tests: List[str] = Field(default_factory=list)
    source_id: str


class CrossOrganConflictEngine:
    """So khớp `OrganSystemStateVector` với 10 quy tắc trong `cross_organ_conflicts.yaml`."""

    @staticmethod
    def evaluate(vector: OrganSystemStateVector) -> List[CrossOrganConflictItem]:
        rules = (_load_yaml("cross_organ_conflicts.yaml").get("conflicts") or [])
        stressed = set(vector.stressed_organs)
        conds = set(vector.triggered_conditions)
        matches: List[CrossOrganConflictItem] = []

        for r in rules:
            req_organs = set(r.get("organs") or [])
            req_conds = set(r.get("trigger_conditions") or [])
            if req_organs and not req_organs.issubset(stressed):
                # Cho phép kích hoạt nếu toàn bộ điều kiện cụ thể cùng thỏa mãn
                if not (req_conds and req_conds.issubset(conds)):
                    continue
            elif req_conds and not (req_conds & conds):
                continue
            matches.append(
                CrossOrganConflictItem(
                    conflict_id=str(r.get("id") or ""),
                    organs=list(r.get("organs") or []),
                    severity=str(r.get("severity") or "HIGH"),
                    reconciled_strategy=str(r.get("reconciled_strategy") or ""),
                    source_id=str(r.get("source_id") or "src-clinical-kg"),
                )
            )
        return matches


class MultimodalOrphanDetector:
    """Phát hiện Double-Fault, Unmasking và Cận lâm sàng Đa phương thức mồ côi."""

    @staticmethod
    def evaluate(
        *,
        active_medications: Optional[List[str]] = None,
        labs: Optional[Dict[str, Any]] = None,
        abnormal_lab_keys: Optional[List[str]] = None,
        coded_findings: Optional[List[Dict[str, Any]]] = None,
        icd10: str = "",
    ) -> List[EmergentAlertItem]:
        data = _load_yaml("iatrogenic_and_cascades.yaml")
        meds_low = " ".join(str(m).lower() for m in (active_medications or []))
        lab_map = labs or {}
        abn_low = {str(k).strip().lower() for k in (abnormal_lab_keys or [])}
        icd_up = (icd10 or "").upper()
        alerts: List[EmergentAlertItem] = []

        # 1. Declarative Double-Fault rules
        for r in data.get("double_fault_rules") or []:
            if not any(d in meds_low for d in (r.get("drugs") or [])):
                continue
            matched_lab = any(lk in abn_low or LOINCCanonicalResolver.get_value(lab_map, lk) is not None for lk in (r.get("lab_keys") or []))
            if matched_lab and abn_low & {str(x).lower() for x in (r.get("lab_keys") or [])}:
                alerts.append(
                    EmergentAlertItem(
                        rule_id=str(r.get("id") or ""),
                        category="DOUBLE_FAULT",
                        severity="CRITICAL",
                        title=str(r.get("risk_title") or ""),
                        explanation=f"Thuốc đang dùng ({', '.join(d for d in (r.get('drugs') or []) if d in meds_low)}) trùng với bất thường {', '.join(sorted(abn_low))}.",
                        source_id=str(r.get("source_id") or "src-clinical-kg"),
                    )
                )

        # 2. Declarative Unmasking rules
        ph = LOINCCanonicalResolver.get_value(lab_map, "ph")
        hco3 = LOINCCanonicalResolver.get_value(lab_map, "hco3")
        glu = LOINCCanonicalResolver.get_value(lab_map, "glucose")
        for r in data.get("unmasking_rules") or []:
            if not any(d in meds_low for d in (r.get("drugs") or [])):
                continue
            cond = str(r.get("condition") or "")
            if cond == "sglt2i_euglycemic_dka":
                acidotic = (ph is not None and float(ph) < 7.30) or (hco3 is not None and float(hco3) < 18.0)
                if not acidotic or (glu is not None and float(glu) > 25.0):
                    continue
            alerts.append(
                EmergentAlertItem(
                    rule_id=str(r.get("id") or ""),
                    category="UNMASKING",
                    severity="HIGH",
                    title=str(r.get("title") or ""),
                    explanation=str(r.get("explanation") or ""),
                    source_id=str(r.get("source_id") or "src-clinical-kg"),
                )
            )

        # 3. Multimodal critical findings mồ côi chưa nằm trong chẩn đoán chính
        for f in coded_findings or []:
            code = str(f.get("code") or "")
            sev = str(f.get("severity") or "").lower()
            if sev != "critical":
                continue
            if code == "FIND_PATH_MALIGNANCY" and not icd_up.startswith("C"):
                alerts.append(
                    EmergentAlertItem(
                        rule_id="ORPHAN_PATHOLOGY_MALIGNANCY",
                        category="MULTIMODAL_ORPHAN",
                        severity="CRITICAL",
                        title="Phát hiện Giải phẫu bệnh Ác tính chưa phản ánh ở ICD-10 chính",
                        explanation=f"Giải phẫu bệnh ghi nhận {f.get('label_vi') or code} nhưng chẩn đoán chính là '{icd_up or 'chưa gắn mã'}'.",
                        source_id="src-clinical-kg",
                    )
                )
            elif code == "FIND_PNEUMOPERITONEUM" and not any(k in icd_up for k in ("K25", "K26", "K27", "K35", "K63", "K65")):
                alerts.append(
                    EmergentAlertItem(
                        rule_id="ORPHAN_PACS_PNEUMOPERITONEUM",
                        category="MULTIMODAL_ORPHAN",
                        severity="CRITICAL",
                        title="CĐHA phát hiện thủng tạng rỗng (liềm hơi) ngoài chẩn đoán hiện tại",
                        explanation=f"Cần hội chẩn Ngoại tiêu hóa cấp cứu ngay ({code}).",
                        source_id="src-vn-byt-ngoai-khoa",
                    )
                )
        return alerts


class YamlCascadeEngine:
    """Phát hiện vòng xoắn kê đơn do tác dụng phụ thuốc (Làn 1 từ YAML)."""

    @staticmethod
    def detect(
        *,
        active_medications: Optional[List[str]] = None,
        proposed_drugs: Optional[List[str]] = None,
        symptoms_text: str = "",
    ) -> List[EmergentAlertItem]:
        rules = _load_yaml("iatrogenic_and_cascades.yaml").get("cascade_rules") or []
        all_meds_low = " ".join(str(m).lower() for m in (list(active_medications or []) + list(proposed_drugs or [])))
        sym_low = (symptoms_text or "").lower()
        out: List[EmergentAlertItem] = []

        for r in rules:
            culprits = [d for d in (r.get("culprit_drugs") or []) if d in all_meds_low]
            if not culprits:
                continue
            react_drugs = [d for d in (r.get("reaction_drugs") or []) if d in all_meds_low]
            react_syms = [s for s in (r.get("reaction_symptoms") or []) if s in sym_low]
            if react_drugs or react_syms:
                out.append(
                    EmergentAlertItem(
                        rule_id=str(r.get("id") or ""),
                        category="CASCADE",
                        severity=str(r.get("severity") or "HIGH"),
                        title=f"Nghi vòng xoắn kê đơn từ {', '.join(culprits)}",
                        explanation=str(r.get("recommendation") or ""),
                        source_id=str(r.get("source_id") or "src-vn-duoc-thu-2022"),
                    )
                )
        return out


class FunctionalOrganicRedFlagGate:
    """Chặn gắn nhãn 'chức năng / tâm căn' khi chưa loại trừ xong bệnh thực thể nguy kịch."""

    @staticmethod
    def evaluate(
        *,
        suspected_text: str = "",
        symptoms_text: str = "",
        labs: Optional[Dict[str, Any]] = None,
        vitals: Optional[Dict[str, Any]] = None,
        performed_modalities: Optional[List[str]] = None,
    ) -> List[RedFlagGateResult]:
        gates = _load_yaml("functional_organic_redflags.yaml").get("red_flag_gates") or []
        susp_low = (suspected_text or "").lower()
        sym_low = (symptoms_text or "").lower()
        available_keys = {str(k).lower() for k in (labs or {}).keys()} | {str(k).lower() for k in (vitals or {}).keys()} | {str(m).lower() for m in (performed_modalities or [])}
        results: List[RedFlagGateResult] = []

        for g in gates:
            hit_func = any(lbl in susp_low for lbl in (g.get("suspected_functional_labels") or []))
            hit_sym = any(cl in sym_low or cl in susp_low for cl in (g.get("presenting_clusters") or []))
            if not (hit_func or hit_sym):
                continue
            missing = [t for t in (g.get("required_tests") or []) if str(t).lower() not in available_keys]
            if hit_func or missing:
                results.append(
                    RedFlagGateResult(
                        gate_id=str(g.get("id") or ""),
                        severity=str(g.get("severity") or "CRITICAL"),
                        mandatory_exclusions=list(g.get("mandatory_exclusions") or []),
                        missing_tests=missing,
                        source_id=str(g.get("source_id") or "src-clinical-kg"),
                    )
                )
        return results

