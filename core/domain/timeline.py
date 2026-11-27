"""
Derived Clinical Timeline Engine (v4.1 — Data Plane).
Dựng dòng thời gian dẫn xuất (Derived Timeline) trong RAM từ Encounter gốc:
- Truy vấn theo mốc thời gian `as_of` (Point-in-time reconstruction)
- Đối chiếu y lệnh kê (MedicationOrder) với thực tế đã dùng (MedicationAdministration / MAR)
- Tính Ngày điều trị kháng sinh thực tế (DOT - Days of Therapy) từ MAR
- Tính biến thiên cận lâm sàng (Delta Lab, tốc độ thay đổi, độ cũ dữ liệu)
Mọi mục dẫn xuất đều gắn `fact_id` trỏ ngược về sự kiện gốc.
"""
from __future__ import annotations

from datetime import datetime, timezone
import logging
import math
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

from core.domain.encounter import (
    AuthorityTier,
    BedsideDevice,
    Encounter,
    ImagingFinding,
    MedicationAdministration,
    PKTailEntry,
)


def _parse_iso(ts: Optional[str]) -> Optional[datetime]:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


_DECAY_RULES: tuple[float, Dict[str, Dict[str, Any]]] = (0.35, {})


def configure_decay_rules(data: Dict[str, Any]) -> None:
    """Nạp quy tắc bán rã LOINC & suy giảm theo MAR từ tầng Infrastructure."""
    global _DECAY_RULES
    if not isinstance(data, dict):
        return
    by_key: Dict[str, Dict[str, Any]] = {}
    threshold = float(data.get("stale_threshold", 0.35))
    for rule in data.get("loinc_decay_rules", []):
        loinc = str(rule.get("loinc", "")).lower().strip()
        if loinc:
            by_key[loinc] = rule
        for al in rule.get("aliases", []):
            by_key[str(al).lower().strip()] = rule
    _DECAY_RULES = (threshold, by_key)


def _load_decay_rules() -> tuple[float, Dict[str, Dict[str, Any]]]:
    """Trả về tham số bán rã LOINC và hệ số suy giảm theo can thiệp MAR (γ_drug,loinc)."""
    return _DECAY_RULES


def _compute_lab_freshness(
    lab_key: str,
    valid_time_str: Optional[str],
    ref_dt: datetime,
    mar_before: List[MedicationAdministration],
) -> Dict[str, Any]:
    """Tính trọng số sống w(Δt, E_MAR) = exp(-λ·Δt) × ∏γ_drug,loinc."""
    from core.domain.paraclinical import LOINCCanonicalResolver

    threshold, rules_by_key = _load_decay_rules()
    key_norm = lab_key.lower().strip()
    rule = rules_by_key.get(key_norm) or rules_by_key.get(LOINCCanonicalResolver.to_canonical(key_norm))
    if not rule:
        return {"weight": 1.0, "status": "FRESH", "invalidated_by_mar": []}

    lab_dt = _parse_iso(valid_time_str)
    delta_h = max(0.0, (ref_dt - lab_dt).total_seconds() / 3600.0) if lab_dt else 0.0
    half_life = float(rule.get("half_life_hours", 24.0))
    lam = math.log(2.0) / max(half_life, 0.1)
    time_factor = math.exp(-lam * delta_h)

    gamma_prod = 1.0
    invalidated_by: List[str] = []
    mod_drugs = rule.get("modifying_mar_drugs", {}) or {}
    for mar in mar_before:
        if str(getattr(mar, "status", "")).lower() not in ("completed", "given"):
            continue
        mar_dt = _parse_iso(mar.valid_time or mar.recorded_time)
        if mar_dt is None or mar_dt > ref_dt:
            continue
        # Chỉ vô hiệu hóa nếu y lệnh MAR thực hiện SAU thời điểm lấy mẫu xét nghiệm
        if lab_dt is not None and mar_dt <= lab_dt:
            continue
        med_low = mar.item_name.lower()
        for d_kw, gamma in mod_drugs.items():
            if d_kw in med_low:
                gamma_prod *= float(gamma)
                invalidated_by.append(mar.item_name)
                break

    w = round(time_factor * gamma_prod, 4)
    status = "STALE_BY_INTERVENTION" if (invalidated_by and w < threshold) else ("STALE_BY_AGE" if w < threshold else "FRESH")
    return {"weight": w, "status": status, "invalidated_by_mar": invalidated_by}


class DerivedFact(BaseModel):
    """Một dữ kiện dẫn xuất có mã fact_id và truy xuất nguồn gốc."""
    fact_id: str
    category: str
    summary: str
    value: Any = None
    source_ref: str = ""
    valid_time: Optional[str] = None
    status: str = "final"
    authority_tier: AuthorityTier = "TIER_A"
    supersedes_fact_id: Optional[str] = None


class DerivedTimeline(BaseModel):
    """Dòng thời gian dẫn xuất toàn diện của một ca bệnh tại thời điểm as_of."""
    encounter_id: str
    patient_id: str
    as_of: str
    treatment_day: int
    allergy_status: str
    medication_history_status: str
    problem_list: List[DerivedFact] = Field(default_factory=list)
    medication_reconciliation: List[Dict[str, Any]] = Field(default_factory=list)
    days_of_therapy: Dict[str, int] = Field(default_factory=dict)
    lab_trends: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    vital_snapshot: Dict[str, Any] = Field(default_factory=dict)
    data_quality: Dict[str, Any] = Field(default_factory=dict)
    problem_axes: Dict[str, List[str]] = Field(
        default_factory=dict,
        description="6 trục bệnh lý cơ quan chính: cardiovascular, renal, endocrine, gi, neuro_geriatric, acute"
    )
    renal_stability: Literal["STABLE", "AKI_SUSPECTED", "UNSTABLE_HEMODYNAMICS"] = Field(
        default="STABLE",
        description="Đánh giá an toàn chức năng thận và huyết động"
    )
    active_pk_tails: List[PKTailEntry] = Field(
        default_factory=list,
        description="Danh sách thuốc có đuôi dược động học còn hiệu lực"
    )
    pending_workup_ids: List[str] = Field(
        default_factory=list,
        description="Danh sách chỉ định cận lâm sàng đang chờ kết quả"
    )
    fact_catalog: Dict[str, DerivedFact] = Field(default_factory=dict)

    @property
    def active_fact_catalog(self) -> Dict[str, DerivedFact]:
        """Tập hợp các facts còn hiệu lực (loại bỏ hoàn toàn các facts có status == 'superseded')."""
        return {
            fid: f for fid, f in self.fact_catalog.items()
            if getattr(f, "status", "") != "superseded"
        }

    def to_verifier_catalog(self) -> Dict[str, str]:
        """Tạo từ điển {fact_id: summary} chỉ chứa fact active để Post-LLM Verifier đối soát."""
        return {
            fid: f.summary
            for fid, f in self.fact_catalog.items()
            if getattr(f, "status", "") != "superseded"
        }

    def build_working_summary(self, max_labs: int = 12) -> Dict[str, Any]:
        """Nén 3 tầng (Raw -> Delta-Significant -> Working Layer) giữ ngữ cảnh gọn cho ca nằm viện dài ngày."""
        significant_labs: Dict[str, Dict[str, Any]] = {}
        omitted = 0
        for k, trend in self.lab_trends.items():
            fresh_status = (trend.get("freshness") or {}).get("status", "FRESH")
            d_pct = abs(float(trend.get("delta_pct") or 0.0))
            d_abs = abs(float(trend.get("delta_abs") or 0.0))
            flag = str(trend.get("flag") or "").lower()
            is_sig = (
                flag in ("high", "low", "critical")
                or fresh_status != "FRESH"
                or d_pct >= 15.0
                or d_abs >= 26.5
            )
            if is_sig and len(significant_labs) < max_labs:
                significant_labs[k] = trend
            else:
                omitted += 1
        return {
            "encounter_id": self.encounter_id,
            "treatment_day": self.treatment_day,
            "renal_stability": self.renal_stability,
            "vital_snapshot": self.vital_snapshot,
            "days_of_therapy": self.days_of_therapy,
            "active_pk_tails": [t.model_dump() for t in self.active_pk_tails],
            "pending_workup_ids": self.pending_workup_ids,
            "working_lab_trends": significant_labs,
            "omitted_stable_labs_count": omitted,
            "data_quality": self.data_quality,
        }

    @staticmethod
    def _new_fact(
        facts: Dict[str, DerivedFact],
        category: str,
        summary: str,
        value: Any,
        source_ref: str,
        valid_time: Optional[str] = None,
        status: str = "final",
        authority_tier: AuthorityTier = "TIER_A",
        supersedes_fact_id: Optional[str] = None,
    ) -> DerivedFact:
        fid = f"FACT-TL-{len(facts) + 1:03d}"
        f = DerivedFact(
            fact_id=fid,
            category=category,
            summary=summary,
            value=value,
            source_ref=source_ref,
            valid_time=valid_time,
            status=status,
            authority_tier=authority_tier,
            supersedes_fact_id=supersedes_fact_id,
        )
        facts[fid] = f
        if supersedes_fact_id and supersedes_fact_id in facts:
            facts[supersedes_fact_id].status = "superseded"
        return f

    @classmethod
    def _collect_problems(cls, encounter: Encounter, facts: Dict[str, DerivedFact]) -> List[DerivedFact]:
        problem_list: List[DerivedFact] = []
        if encounter.primary_diagnosis:
            pd = encounter.primary_diagnosis
            problem_list.append(
                cls._new_fact(
                    facts,
                    "problem",
                    f"Chẩn đoán chính: {pd.title} ({pd.icd10})",
                    {"icd10": pd.icd10, "title": pd.title, "is_primary": True},
                    source_ref=f"encounter:{encounter.encounter_id}:primary_diagnosis",
                )
            )
        for idx, cm in enumerate(encounter.comorbidities):
            problem_list.append(
                cls._new_fact(
                    facts,
                    "comorbidity",
                    f"Bệnh đồng mắc: {cm}",
                    {"code_or_name": cm},
                    source_ref=f"encounter:{encounter.encounter_id}:comorbidities[{idx}]",
                )
            )
        return problem_list

    @classmethod
    def _collect_med_reconciliation(
        cls, encounter: Encounter, ref_dt: datetime, facts: Dict[str, DerivedFact]
    ) -> tuple[List[Dict[str, Any]], Dict[str, int], List[MedicationAdministration]]:
        mar_before = [
            mar for mar in encounter.medication_administrations
            if (_parse_iso(mar.valid_time or mar.recorded_time) or ref_dt) <= ref_dt
        ]
        mar_by_drug: Dict[str, List[MedicationAdministration]] = {}
        for mar in mar_before:
            mar_by_drug.setdefault(mar.item_name.lower().strip(), []).append(mar)

        days_of_therapy: Dict[str, int] = {}
        for drug_key, entries in mar_by_drug.items():
            unique_days = set()
            for e in entries:
                if str(e.status).lower() in ("completed", "given"):
                    dt = _parse_iso(e.valid_time or e.recorded_time)
                    unique_days.add(dt.date().isoformat() if dt else f"dose-{e.administration_id}")
            days_of_therapy[drug_key] = len(unique_days)

        med_recon: List[Dict[str, Any]] = []
        for order in encounter.orders:
            if order.order_type != "medication":
                continue
            ot = _parse_iso(order.valid_time or order.recorded_time)
            if ot is not None and ot > ref_dt:
                continue
            d_key = order.item_name.lower().strip()
            admin_list = mar_by_drug.get(d_key, [])
            completed_count = sum(1 for a in admin_list if str(a.status).lower() in ("completed", "given"))
            held_count = sum(1 for a in admin_list if str(a.status).lower() in ("held", "refused", "not_done"))
            dot = days_of_therapy.get(d_key, 0)
            f = cls._new_fact(
                facts,
                "medication",
                f"{order.item_name} ({order.route or 'N/A'}): đã thực hiện {completed_count} liều, hoãn {held_count} liều, DOT={dot} ngày",
                {"order": order.item_name, "completed_doses": completed_count, "held_doses": held_count, "dot_days": dot},
                source_ref=f"order:{order.id or order.item_name}",
                valid_time=order.valid_time,
                status=order.status,
            )
            med_recon.append({
                "fact_id": f.fact_id,
                "item_name": order.item_name,
                "route": order.route,
                "dose": order.dose,
                "order_status": order.status,
                "completed_doses": completed_count,
                "held_doses": held_count,
                "dot_days": dot,
                "discrepancy": (order.status == "active" and completed_count == 0 and held_count > 0),
            })
        return med_recon, days_of_therapy, mar_before

    @classmethod
    def _collect_lab_trends(
        cls,
        encounter: Encounter,
        prev: Dict[str, Any],
        ref_dt: datetime,
        facts: Dict[str, DerivedFact],
    ) -> tuple[Dict[str, Dict[str, Any]], List[str]]:
        lab_trends: Dict[str, Dict[str, Any]] = {}
        preliminary_labs: List[str] = []
        for k, raw_val in encounter.lab_results.items():
            curr_num, unit, lab_status, valid_time = None, "", "final", None
            if isinstance(raw_val, (int, float)):
                curr_num = float(raw_val)
            elif isinstance(raw_val, dict):
                if raw_val.get("value") is not None:
                    curr_num = float(raw_val["value"])
                unit = str(raw_val.get("unit", ""))
                lab_status = str(raw_val.get("status", "final"))
                valid_time = raw_val.get("valid_time") or raw_val.get("recorded_at")
                vt = _parse_iso(valid_time)
                if vt is not None and vt > ref_dt:
                    continue
            if lab_status == "preliminary":
                preliminary_labs.append(k)
            if curr_num is None:
                continue

            prev_raw = prev.get(k)
            prev_num = float(prev_raw) if isinstance(prev_raw, (int, float)) else (
                float(prev_raw["value"]) if isinstance(prev_raw, dict) and prev_raw.get("value") is not None else None
            )
            delta_abs = round(curr_num - prev_num, 2) if prev_num is not None else None
            delta_pct = round(((curr_num - prev_num) / prev_num) * 100.0, 1) if (prev_num is not None and prev_num != 0) else None
            direction = (
                "decreased" if (delta_abs is not None and delta_abs < 0)
                else "increased" if (delta_abs is not None and delta_abs > 0)
                else "stable" if delta_abs == 0
                else "single_point"
            )
            summary = f"{k.upper()}: {curr_num} {unit}".strip()
            if delta_pct is not None:
                summary += f" (trước: {prev_num}, delta: {delta_pct}%)"
            f = cls._new_fact(
                facts,
                "lab_trend",
                summary,
                {"current": curr_num, "previous": prev_num, "delta_abs": delta_abs, "delta_pct": delta_pct, "direction": direction},
                source_ref=f"encounter:{encounter.encounter_id}:lab:{k}",
                valid_time=valid_time,
                status=lab_status,
            )
            lab_trends[k] = {
                "fact_id": f.fact_id,
                "current": curr_num,
                "previous": prev_num,
                "unit": unit,
                "delta_abs": delta_abs,
                "delta_pct": delta_pct,
                "direction": direction,
                "status": lab_status,
                "valid_time": valid_time,
            }
        return lab_trends, preliminary_labs

    @classmethod
    def _collect_vitals_snapshot(
        cls, encounter: Encounter, ref_dt: datetime, as_of_iso: str, facts: Dict[str, DerivedFact]
    ) -> Dict[str, Any]:
        vital_snapshot = dict(encounter.vitals)
        valid_series = [v for v in encounter.vitals_history if (_parse_iso(v.valid_time or v.recorded_at) or ref_dt) <= ref_dt]
        if valid_series:
            vital_snapshot = valid_series[-1].to_dict()
        if not vital_snapshot:
            return vital_snapshot

        v_sbp = vital_snapshot.get("sbp")
        v_hr = vital_snapshot.get("hr") or vital_snapshot.get("heart_rate")
        if v_sbp and v_hr:
            try:
                f_sbp, f_hr = float(v_sbp), float(v_hr)
                if f_sbp > 0:
                    si_val = round(f_hr / f_sbp, 2)
                    vital_snapshot["shock_index"] = si_val
                    if si_val >= 0.9:
                        cls._new_fact(
                            facts,
                            "hemodynamic_warning",
                            f"Cảnh báo chỉ số sốc: Shock Index = {si_val:.2f} (>= 0.9) - Nguy cơ sốc tiềm tàng hoặc sốc nặng!",
                            {"shock_index": si_val, "hr": f_hr, "sbp": f_sbp},
                            source_ref=f"encounter:{encounter.encounter_id}:shock_index",
                            valid_time=as_of_iso,
                        )
            except (ValueError, TypeError) as exc:
                logger.debug("Shock index calculation skipped: %s", exc)

        vitals_str = ", ".join(f"{k}={v}" for k, v in vital_snapshot.items() if k in ("temp", "hr", "sbp", "dbp", "rr", "spo2", "shock_index"))
        cls._new_fact(
            facts,
            "vitals",
            f"Sinh hiệu tại {as_of_iso}: {vitals_str}",
            vital_snapshot,
            source_ref=f"encounter:{encounter.encounter_id}:vitals",
            valid_time=vital_snapshot.get("valid_time") or vital_snapshot.get("recorded_at"),
        )
        return vital_snapshot

    @staticmethod
    def _classify_problem_axes(encounter: Encounter) -> Dict[str, List[str]]:
        axes: Dict[str, List[str]] = {"cardiovascular": [], "renal": [], "endocrine": [], "gi": [], "neuro_geriatric": [], "acute": []}
        axis_keywords = {
            "cardiovascular": ("i10", "i11", "i12", "i13", "i15", "i20", "i21", "i25", "i48", "i50", "tăng huyết áp", "tha", "suy tim", "rung nhĩ", "mạch vành", "cad", "hf", "af", "nhồi máu cơ tim"),
            "renal": ("n17", "n18", "n19", "suy thận", "ckd", "aki", "thận mạn", "thận hư", "nephrotic"),
            "endocrine": ("e10", "e11", "e12", "e13", "e14", "e03", "e05", "đái tháo đường", "tiểu đường", "đtđ", "diabetes", "dm", "t2dm", "suy giáp", "cường giáp"),
            "gi": ("k20", "k21", "k25", "k26", "k27", "k29", "k70", "k74", "k85", "k92", "dạ dày", "tiêu hóa", "xơ gan", "viêm gan", "viêm tụy", "xuất huyết tiêu hóa", "gerd", "loét"),
            "neuro_geriatric": ("g00", "g20", "g30", "g40", "i63", "i64", "f00", "f01", "f03", "đột quỵ", "tai biến", "stroke", "parkinson", "sa sút trí tuệ", "dementia", "alzheimer", "lão suy"),
            "acute": ("j09", "j10", "j11", "j12", "j13", "j14", "j15", "j16", "j17", "j18", "j80", "j96", "r57", "a40", "a41", "viêm phổi", "cap", "hap", "suy hô hấp", "ards", "sốc", "shock", "nhiễm trùng huyết", "sepsis"),
        }
        items: List[tuple[str, str]] = []
        if encounter.primary_diagnosis:
            items.append((encounter.primary_diagnosis.title, encounter.primary_diagnosis.icd10))
        items.extend((cm, "") for cm in encounter.comorbidities)
        items.extend((cl, "") for cl in getattr(encounter, "persistent_clusters", []))
        for txt, code in items:
            t_low = f"{txt} {code}".lower()
            for axis, kws in axis_keywords.items():
                if any(k in t_low for k in kws) and txt not in axes[axis]:
                    axes[axis].append(txt)
        return axes

    @staticmethod
    def _evaluate_renal_stability(
        encounter: Encounter, lab_trends: Dict[str, Dict[str, Any]], vital_snapshot: Dict[str, Any]
    ) -> Literal["STABLE", "AKI_SUSPECTED", "UNSTABLE_HEMODYNAMICS"]:
        is_aki = False
        creat_trend = lab_trends.get("creatinine") or lab_trends.get("creat")
        if creat_trend:
            delta_abs = creat_trend.get("delta_abs") or 0.0
            delta_pct = creat_trend.get("delta_pct") or 0.0
            curr_creat = creat_trend.get("current") or 0.0
            if delta_pct >= 50.0 or delta_abs >= 26.5 or (delta_abs >= 0.3 and curr_creat < 15):
                is_aki = True

        wt = getattr(encounter, "weight_kg", None)
        if not is_aki and wt and wt > 0:
            for dev in getattr(encounter, "bedside_devices", []):
                params = getattr(dev, "parameters", {}) or (dev.get("parameters", {}) if isinstance(dev, dict) else {})
                dev_type = str(getattr(dev, "device_type", "") or (dev.get("device_type", "") if isinstance(dev, dict) else "")).upper()
                u_out = (
                    getattr(dev, "urine_output_ml_per_hr", None)
                    or (dev.get("urine_output_ml_per_hr") if isinstance(dev, dict) else None)
                    or params.get("urine_output_ml_per_hr")
                    or params.get("urine_rate_ml_hr")
                )
                if ("FOLEY" in dev_type or "URINARY" in dev_type or u_out is not None) and u_out is not None:
                    try:
                        if float(u_out) < 0.5 * float(wt):
                            is_aki = True
                            break
                    except (ValueError, TypeError) as exc:
                        logger.debug("Urine output check skipped: %s", exc)

        if is_aki:
            return "AKI_SUSPECTED"
        sbp_val = vital_snapshot.get("sbp")
        si = vital_snapshot.get("shock_index")
        if (isinstance(sbp_val, (int, float)) and sbp_val < 90) or (si is not None and float(si) >= 1.2):
            return "UNSTABLE_HEMODYNAMICS"
        return "STABLE"

    @staticmethod
    def _extract_pk_tails(encounter: Encounter) -> List[PKTailEntry]:
        active_pk_tails: List[PKTailEntry] = []
        raw_tail = getattr(encounter, "pk_tail_watch", None)
        if not raw_tail:
            return active_pk_tails
        items = raw_tail if isinstance(raw_tail, list) else [raw_tail]
        for item in items:
            if isinstance(item, PKTailEntry):
                active_pk_tails.append(item)
            elif isinstance(item, dict):
                try:
                    active_pk_tails.append(PKTailEntry(**item))
                except (ValueError, TypeError) as e:
                    logger.debug("Failed parsing PKTailEntry: %s", e)
        return active_pk_tails

    @classmethod
    def build(
        cls,
        encounter: Encounter,
        previous_labs: Optional[Dict[str, Any]] = None,
        as_of: Optional[datetime] = None,
    ) -> "DerivedTimeline":
        ref_dt = as_of or datetime.now(timezone.utc)
        if ref_dt.tzinfo is None:
            ref_dt = ref_dt.replace(tzinfo=timezone.utc)
        as_of_iso = ref_dt.isoformat()

        facts: Dict[str, DerivedFact] = {}
        problem_list = cls._collect_problems(encounter, facts)
        med_recon, days_of_therapy, mar_before = cls._collect_med_reconciliation(encounter, ref_dt, facts)
        lab_trends, preliminary_labs = cls._collect_lab_trends(encounter, previous_labs or {}, ref_dt, facts)
        for k, trend in lab_trends.items():
            trend["freshness"] = _compute_lab_freshness(k, trend.get("valid_time"), ref_dt, mar_before)
        vital_snapshot = cls._collect_vitals_snapshot(encounter, ref_dt, as_of_iso, facts)

        for rep in getattr(encounter, "diagnostic_reports", []):
            rep_tier = getattr(rep, "authority_tier", "TIER_A")
            for finding in getattr(rep, "structured_findings", []):
                cls._new_fact(
                    facts,
                    "imaging_finding",
                    f"CĐHA ({rep.report_title}): {finding.finding_code} [{finding.severity}]" + (f", QTc={finding.qtc_ms}ms" if finding.qtc_ms else ""),
                    finding.model_dump(),
                    source_ref=f"report:{rep.report_id}:{finding.finding_code}",
                    valid_time=rep.reported_at,
                    authority_tier=getattr(finding, "authority_tier", rep_tier),
                    supersedes_fact_id=getattr(finding, "supersedes_fact_id", None),
                )

        problem_axes = cls._classify_problem_axes(encounter)
        renal_stability = cls._evaluate_renal_stability(encounter, lab_trends, vital_snapshot)
        active_pk_tails = cls._extract_pk_tails(encounter)
        pending_workup_ids = [
            req.request_id for req in getattr(encounter, "service_requests", [])
            if req.status in ("ORDERED", "COLLECTED", "PROCESSING")
        ]
        data_quality = {
            "allergy_status": encounter.allergy_status,
            "allergy_unverified": encounter.allergy_status == "unknown",
            "medication_history_status": encounter.medication_history_status,
            "preliminary_labs": preliminary_labs,
            "has_mar_records": any(str(getattr(m, "status", "")).lower() in ("completed", "given") for m in mar_before),
            "missing_vitals": [k for k in ("temp", "sbp", "spo2") if k not in vital_snapshot],
        }

        superseded_fids = {fid for fid, f in facts.items() if getattr(f, "status", "") == "superseded"}
        filtered_lab_trends = {
            k: v for k, v in lab_trends.items()
            if v.get("fact_id") not in superseded_fids and v.get("status") != "superseded"
        }

        return cls(
            encounter_id=encounter.encounter_id,
            patient_id=encounter.patient_id,
            as_of=as_of_iso,
            treatment_day=encounter.treatment_day,
            allergy_status=encounter.allergy_status,
            medication_history_status=encounter.medication_history_status,
            problem_list=problem_list,
            medication_reconciliation=med_recon,
            days_of_therapy=days_of_therapy,
            lab_trends=filtered_lab_trends,
            vital_snapshot=vital_snapshot,
            data_quality=data_quality,
            problem_axes=problem_axes,
            renal_stability=renal_stability,
            active_pk_tails=active_pk_tails,
            pending_workup_ids=pending_workup_ids,
            fact_catalog=facts,
        )

