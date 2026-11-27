"""
Deterministic DDI, Renal eGFR, and IV Y-Site Compatibility Checkers.
"""
from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger("DeterministicSafetyGrid")


def _drug_in_text(drug: str, text: str) -> bool:
    """So khớp tên hoạt chất theo ranh giới từ để tránh khớp nhầm chuỗi con."""
    d = (drug or "").strip().lower()
    if not d:
        return False
    return re.search(rf"(?<!\w){re.escape(d)}(?!\w)", text) is not None


def check_ddi(
    ddi_rules: List[Dict[str, Any]],
    proposed_drug: str,
    active_meds: List[str],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Kiểm tra tương tác thuốc 3 thuốc (Triple Whammy) + cặp thuốc (YAML + QĐ 5948 + DDInter 2.0)."""
    hard_blocks: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []
    proposed_clean = proposed_drug.lower()

    # 1a. Triple Whammy (3-drug interaction)
    all_meds_clean = [proposed_clean] + [m.lower() for m in active_meds]
    for rule in ddi_rules:
        third = rule.get("third_drug")
        if not third:
            continue
        d_a = rule.get("drug_a", "").lower()
        d_b = rule.get("drug_b", "").lower()
        d_c = third.lower()
        if (
            any(_drug_in_text(d_a, x) for x in all_meds_clean)
            and any(_drug_in_text(d_b, x) for x in all_meds_clean)
            and any(_drug_in_text(d_c, x) for x in all_meds_clean)
        ) and rule.get("severity", "CRITICAL") == "CRITICAL":
            hard_blocks.append({
                "type": "DDI_TRIPLE_WHAMMY_CRITICAL",
                "drug_pair": [d_a, d_b, d_c],
                "severity": "CRITICAL",
                "mechanism": rule.get("mechanism", "Hội chứng Triple Whammy gây suy thận cấp vô niệu."),
                "management": rule.get("management_advice", "CHỐNG CHỈ ĐỊNH PHỐI HỢP 3 THUỐC. Dừng ngay nhóm NSAID."),
            })

    # 1b. Pairwise DDI
    for med in active_meds:
        med_clean = med.lower()
        matched_rule = next(
            (
                r for r in ddi_rules
                if not r.get("third_drug") and (
                    (_drug_in_text(r.get("drug_a", ""), proposed_clean) and _drug_in_text(r.get("drug_b", ""), med_clean))
                    or (_drug_in_text(r.get("drug_b", ""), proposed_clean) and _drug_in_text(r.get("drug_a", ""), med_clean))
                )
            ),
            None,
        )

        if matched_rule:
            sev = matched_rule.get("severity", "MAJOR")
            if sev == "CRITICAL":
                hard_blocks.append({
                    "type": "DDI_CRITICAL",
                    "drug_pair": [proposed_drug, med],
                    "severity": "CRITICAL",
                    "mechanism": matched_rule.get("mechanism", ""),
                    "management": matched_rule.get("management_advice", "Chống chỉ định phối hợp."),
                })
            else:
                warnings.append({
                    "type": "DDI_WARNING",
                    "drug_pair": [proposed_drug, med],
                    "severity": sev,
                    "mechanism": matched_rule.get("mechanism", ""),
                    "management": matched_rule.get("management_advice", "Theo dõi sát tương tác thuốc."),
                })
            continue

        _check_qd5948_and_ddinter(proposed_drug, med, hard_blocks, warnings)

    return hard_blocks, warnings


def _check_qd5948_and_ddinter(
    proposed_drug: str,
    med: str,
    hard_blocks: List[Dict[str, Any]],
    warnings: List[Dict[str, Any]],
) -> None:
    try:
        from core.clinical_domains.pharmacy.rag import contraindicated, drugs, interactions as ddinter_mod

        pair_text = f"{proposed_drug}\n{med}"
        detected_keys = drugs.detect(pair_text)
        contra = contraindicated.lookup(detected_keys, pair_text)
        matched_qd5948 = False
        if contra:
            matched_qd5948 = True
            for p in contra.get("pairs", []):
                hard_blocks.append({
                    "type": "DDI_CRITICAL",
                    "drug_pair": [proposed_drug, med],
                    "severity": "CRITICAL",
                    "source_id": contra.get("source_id", "S-BYT-5948-2021"),
                    "mechanism": f"{p.get('mechanism', '')} {p.get('consequence', '')}".strip(),
                    "management": p.get("management", "Chống chỉ định phối hợp theo QĐ 5948/QĐ-BYT."),
                })
        if not matched_qd5948 and len(detected_keys) >= 2:
            for h in ddinter_mod.check(detected_keys):
                lvl = h.get("level", "Moderate")
                if lvl in ("Major", "Moderate"):
                    mech = h.get("mechanism") or f"Tương tác mức {h.get('level_vi', lvl)} giữa {h.get('part_a')} và {h.get('part_b')} (DDInter 2.0)."
                    mgmt = h.get("management") or "Cần dược sĩ lâm sàng đánh giá cặp phối hợp và theo dõi sát."
                    warnings.append({
                        "type": "DDI_TIER2_DDINTER",
                        "drug_pair": [proposed_drug, med],
                        "severity": "MAJOR" if lvl == "Major" else "MODERATE",
                        "source_id": "DDInter-2.0",
                        "mechanism": mech,
                        "management": mgmt,
                    })
                    break
    except Exception as e:
        logger.warning("QĐ 5948 / DDInter lookup failed for (%s, %s): %s", proposed_drug, med, e)
        warnings.append({
            "type": "DDI_LOOKUP_UNAVAILABLE",
            "drug_pair": [proposed_drug, med],
            "severity": "MAJOR",
            "mechanism": "Không thể truy cập cơ sở dữ liệu tương tác QĐ 5948 / DDInter.",
            "management": "Dược sĩ cần tra cứu tương tác thủ công trước khi cấp phát.",
        })


def check_renal(
    renal_rules: List[Dict[str, Any]],
    proposed_drug: str,
    egfr: Optional[float],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Kiểm tra hiệu chỉnh liều theo chức năng thận (eGFR: Tier 1 YAML + Tier 2 QĐ 2147)."""
    hard_blocks: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []
    if egfr is None:
        return hard_blocks, warnings

    proposed_clean = proposed_drug.lower()
    matched_renal = next(
        (r for r in renal_rules if r.get("drug", "").lower() in proposed_clean and egfr < float(r.get("threshold", 0.0))),
        None,
    )

    if matched_renal:
        act_str = (matched_renal.get("action") or "").lower()
        dose_str = (matched_renal.get("new_dose") or "").lower()
        if "chống chỉ định" in act_str or "chống chỉ định" in dose_str:
            hard_blocks.append({
                "type": "RENAL_CONTRAINDICATION_HARD_BLOCK",
                "drug": proposed_drug,
                "metric": "eGFR",
                "current_value": egfr,
                "threshold": float(matched_renal.get("threshold", 50.0)),
                "severity": "CRITICAL",
                "action": matched_renal.get("action", "CHỐNG CHỈ ĐỊNH TUYỆT ĐỐI"),
                "recommended_dose": matched_renal.get("new_dose", ""),
            })
        else:
            warnings.append({
                "type": "RENAL_ADJUSTMENT_REQUIRED",
                "drug": proposed_drug,
                "metric": "eGFR",
                "current_value": egfr,
                "threshold": float(matched_renal.get("threshold", 50.0)),
                "severity": "MAJOR",
                "action": matched_renal.get("action", "Cần hiệu chỉnh liều."),
                "recommended_dose": matched_renal.get("new_dose", ""),
            })
    elif egfr < 50.0:
        _check_qd2147_renal(proposed_drug, egfr, warnings)

    return hard_blocks, warnings


def _check_qd2147_renal(proposed_drug: str, egfr: float, warnings: List[Dict[str, Any]]) -> None:
    try:
        from core.clinical_domains.pharmacy.rag import drugs, renal as renal_mod

        d_keys = drugs.detect(proposed_drug)
        if not d_keys:
            return
        r_hit = renal_mod.lookup(d_keys, f"Clcr {egfr} ml/phút")
        if not r_hit or not r_hit.get("rows"):
            return
        row = r_hit["rows"][0]
        col = "clcr_lt10" if egfr < 10 else "clcr_10_50"
        dose_str = (row.get(col) or "").strip()
        usual_str = (row.get("usual") or "").strip()
        dose_lower = dose_str.lower()
        no_adj = (
            not dose_str
            or dose_str == usual_str
            or any(
                phrase in dose_lower
                for phrase in ("không cần hiệu chỉnh", "không cần chỉnh", "không hiệu chỉnh", "không chỉnh", "giữ nguyên", "như liều thường")
            )
        )
        if not no_adj:
            warnings.append({
                "type": "RENAL_ADJUSTMENT_REQUIRED",
                "drug": proposed_drug,
                "metric": "eGFR/Clcr",
                "current_value": egfr,
                "threshold": 50.0,
                "severity": "MAJOR",
                "source_id": r_hit.get("source_id", "S-BYT-2147-2026"),
                "action": f"Hiệu chỉnh liều theo QĐ 2147/QĐ-BYT (cột Clcr {'<10' if egfr < 10 else '10-50'} ml/phút; lưu ý eGFR không thay thế hoàn toàn Clcr).",
                "recommended_dose": dose_str,
            })
    except Exception as e:
        logger.warning("QĐ 2147 renal lookup failed for %s (eGFR=%.1f): %s", proposed_drug, egfr, e)
        warnings.append({
            "type": "RENAL_LOOKUP_UNAVAILABLE",
            "drug": proposed_drug,
            "metric": "eGFR/Clcr",
            "current_value": egfr,
            "severity": "MAJOR",
            "action": "Không truy xuất được bảng chỉnh liều QĐ 2147; cần dược sĩ đối chiếu liều thận thủ công.",
        })


def check_iv_compatibility(
    iv_rules: List[Dict[str, Any]],
    proposed_drug: str,
    active_meds: List[str],
    age_days: Optional[int] = None,
) -> Dict[str, Any]:
    """Kiểm tra tương kỵ đường truyền tĩnh mạch (IV Y-Site), đặc biệt quy tắc theo tuổi Ceftriaxone + Calci."""
    blocks: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []
    proposed_clean = proposed_drug.lower()

    for med in active_meds:
        med_clean = med.lower()
        for rule in iv_rules:
            d_a = rule.get("drug_a", "").lower()
            b_kws = [k.lower() for k in rule.get("drug_b_keywords", [])]
            if not ((d_a in proposed_clean and any(kw in med_clean for kw in b_kws)) or (any(kw in proposed_clean for kw in b_kws) and d_a in med_clean)):
                continue

            is_neonate = (
                rule.get("age_dependent")
                and age_days is not None
                and age_days <= int(rule.get("neonate_cutoff_days", 28))
            )
            if is_neonate and rule.get("neonate_severity") == "CRITICAL":
                blocks.append({
                    "type": "IV_INCOMPATIBILITY_NEONATE_BLOCK",
                    "rule_id": rule.get("rule_id"),
                    "drug_pair": [proposed_drug, med],
                    "severity": "CRITICAL",
                    "mechanism": rule.get("neonate_message", ""),
                    "management": "Chống chỉ định tuyệt đối ở trẻ sơ sinh <= 28 ngày tuổi.",
                    "source_id": rule.get("source_id", "src-vn-duoc-thu-2022"),
                })
            elif rule.get("adult_severity") == "CRITICAL":
                blocks.append({
                    "type": "IV_INCOMPATIBILITY_CRITICAL",
                    "rule_id": rule.get("rule_id"),
                    "drug_pair": [proposed_drug, med],
                    "severity": "CRITICAL",
                    "mechanism": rule.get("adult_message", ""),
                    "management": rule.get("nursing_action", ""),
                    "source_id": rule.get("source_id", "src-vn-duoc-thu-2022"),
                })
            else:
                warnings.append({
                    "type": "IV_YSITE_INCOMPATIBILITY_WARNING",
                    "rule_id": rule.get("rule_id"),
                    "drug_pair": [proposed_drug, med],
                    "severity": "MAJOR",
                    "mechanism": rule.get("adult_message", ""),
                    "action": rule.get("nursing_action", ""),
                    "source_id": rule.get("source_id", "src-vn-duoc-thu-2022"),
                })
    return {"blocks": blocks, "warnings": warnings, "safe": len(blocks) == 0}

