"""
Deterministic Comorbidity Contraindication & Hepatic Safety Checkers.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

_NSAID_COMORBIDITY_KEYWORDS = (
    "ibuprofen", "celecoxib", "naproxen", "meloxicam",
    "diclofenac", "ketorolac", "piroxicam", "indomethacin",
)
_NSAID_HEPATIC_KEYWORDS = _NSAID_COMORBIDITY_KEYWORDS + (
    "etoricoxib", "aspirin", "mobic", "voltaren", "cataflam", "feldene",
)
_HEPATIC_COMORBIDITY_KEYWORDS = (
    "k74", "k70.3", "k72", "k70", "k71", "k76.6",
    "xơ gan", "cirrhosis", "suy gan", "suy tế bào gan",
    "child-pugh", "tăng áp lực tĩnh mạch cửa", "tăng áp cửa",
    "hepatic failure", "bệnh gan mất bù", "decompensated cirrhosis",
    "viêm gan cấp nặng", "acute liver failure",
)
_PARACETAMOL_KEYWORDS = (
    "paracetamol", "acetaminophen", "panadol", "efferalgan", "hapacol", "tylenol", "perfalgan",
)


def _match_drug(candidate: str, target: str) -> bool:
    cand = candidate.lower().strip()
    if not cand or not target:
        return False
    if cand == target:
        return True
    if re.search(rf"\b{re.escape(cand)}\b", target):
        return True
    target_words = [w for w in re.split(r"[\s\-_/]+", target) if len(w) >= 4]
    return any(w == cand for w in target_words)


def check_comorbidity_contraindications(
    primekg_contraindications: List[Dict[str, Any]],
    proposed_drug: str,
    comorbidities: List[str],
) -> Dict[str, Any]:
    """Kiểm tra chống chỉ định giữa thuốc và bệnh nền từ Dược thư Quốc gia Việt Nam & Hướng dẫn BYT."""
    blocks: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []
    proposed_clean = proposed_drug.lower().strip()

    for comorb in comorbidities:
        comorb_clean = comorb.lower()
        for grp in primekg_contraindications:
            grp_id = grp.get("group_id", "")
            grp_name_vi = grp.get("condition_name_vi", "")
            keywords = [k.lower() for k in grp.get("keywords", [])]
            icd_parts = [c.strip() for c in grp.get("condition_icd10", "").lower().replace("-", "/").split("/") if c.strip()]

            is_matched = (
                any(kw in comorb_clean for kw in keywords)
                or any(part in comorb_clean for part in icd_parts)
                or any(sub in comorb_clean for sub in grp_name_vi.lower().split("&"))
                or (grp_id == "copd_asthma" and any(x in comorb_clean for x in ("copd", "hen", "asthma", "phế quản")))
                or (grp_id == "heart_failure" and any(x in comorb_clean for x in ("suy tim", "heart failure", "tim sung huyết")))
                or (grp_id == "ckd_renal_failure" and any(x in comorb_clean for x in ("suy thận", "thận cấp", "thận mạn", "ckd", "aki")))
                or (grp_id == "peptic_ulcer_gi_bleed" and any(x in comorb_clean for x in ("loét", "dạ dày", "tá tràng", "xuất huyết tiêu hóa", "ulcer")))
            )
            if not is_matched:
                continue

            if grp_id in ("heart_failure", "ckd_renal_failure", "peptic_ulcer_gi_bleed") and any(
                ns in proposed_clean for ns in _NSAID_COMORBIDITY_KEYWORDS
            ):
                blocks.append({
                    "type": "COMORBIDITY_CONTRAINDICATION_HARD_BLOCK",
                    "drug": proposed_drug,
                    "comorbidity": comorb,
                    "matched_disease": grp_name_vi or grp_id,
                    "source_id": "SRC_BYT_ESC_HEART_FAILURE_2022",
                    "message": f"Chống chỉ định tuyệt đối nhóm NSAID ({proposed_drug}) trên bệnh nhân {grp_name_vi} do nguy cơ gây ứ dịch, suy tim cấp và hoại tử ống thận.",
                })
                break

            abs_drugs = grp.get("absolute_contraindications") or grp.get("contraindicated_drugs", [])
            matched_abs = False
            for cd in abs_drugs:
                if _match_drug(cd, proposed_clean):
                    blocks.append({
                        "type": "COMORBIDITY_CONTRAINDICATION_HARD_BLOCK",
                        "drug": proposed_drug,
                        "comorbidity": comorb,
                        "matched_disease": grp_name_vi or grp_id,
                        "source_id": "src-vn-duoc-thu-2022",
                        "message": f"Chống chỉ định tuyệt đối dùng {proposed_drug} trên bệnh nhân có tiền sử/bệnh nền {grp_name_vi} theo Dược thư Quốc gia Việt Nam.",
                    })
                    matched_abs = True
                    break
            if matched_abs:
                break

            for rd in grp.get("relative_precautions", []):
                if _match_drug(rd, proposed_clean):
                    warnings.append({
                        "type": "COMORBIDITY_PRECAUTION_WARNING",
                        "drug": proposed_drug,
                        "comorbidity": comorb,
                        "matched_disease": grp_name_vi or grp_id,
                        "source_id": "src-vn-duoc-thu-2022",
                        "message": f"Thận trọng khi dùng {proposed_drug} trên bệnh nhân {grp_name_vi}: cần theo dõi sát lâm sàng và chỉnh liều thích hợp theo Dược thư Quốc gia Việt Nam.",
                    })
                    break

    return {"blocks": blocks, "warnings": warnings, "safe": len(blocks) == 0}


def _to_float(val: Any) -> Optional[float]:
    if isinstance(val, dict):
        val = val.get("value")
    elif hasattr(val, "value"):
        val = val.value
    try:
        return float(val) if val is not None else None
    except (TypeError, ValueError):
        return None


def _detect_hepatic_impairment(
    comorbidities: Optional[List[str]],
    labs: Optional[Dict[str, float]],
) -> Optional[str]:
    if comorbidities:
        for c in comorbidities:
            c_clean = str(c).lower()
            if any(k in c_clean for k in _HEPATIC_COMORBIDITY_KEYWORDS):
                return f"Bệnh nền gan: {c}"
    if labs:
        ast = _to_float(labs.get("ast") if labs.get("ast") is not None else labs.get("got"))
        alt = _to_float(labs.get("alt") if labs.get("alt") is not None else labs.get("gpt"))
        bili = _to_float(labs.get("bilirubin") if labs.get("bilirubin") is not None else labs.get("total_bilirubin"))
        if (ast is not None and ast > 120.0) or (alt is not None and alt > 120.0):
            val_str = f"AST={ast}" if ast is not None else f"ALT={alt}"
            return f"Men gan tăng cao > 3 lần ULN ({val_str} U/L)"
        if bili is not None and bili > 50.0:
            return f"Bilirubin toàn phần tăng cao ({bili} µmol/L)"
    return None


def _estimate_paracetamol_daily_g(proposed_drug: str, dose_str: str, daily_dose_g: Optional[float]) -> Optional[float]:
    if daily_dose_g is not None:
        return daily_dose_g
    txt_to_parse = f"{proposed_drug} {dose_str}".lower()
    if m_g := re.search(r"(\d+(?:\.\d+)?)\s*(?:g|gam|gram)\s*(?:x|\*|\/)\s*(\d+)", txt_to_parse):
        return float(m_g.group(1)) * float(m_g.group(2))
    if m_mg := re.search(r"(\d+)\s*mg\s*(?:x|\*|\/)\s*(\d+)", txt_to_parse):
        return (float(m_mg.group(1)) / 1000.0) * float(m_mg.group(2))
    if m_single := re.search(r"(?:liều ngày|tổng liều|daily|tổng)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(?:g|gam|gram)", txt_to_parse):
        return float(m_single.group(1))
    if re.search(r"\b(?:1g\s*x\s*4|1000\s*mg\s*x\s*4|4\s*g|4000\s*mg)\b", txt_to_parse):
        return 4.0
    if re.search(r"\b(?:1g\s*x\s*3|1000\s*mg\s*x\s*3|3\s*g|3000\s*mg)\b", txt_to_parse):
        return 3.0
    if re.search(r"\b(?:500\s*mg\s*x\s*5|500\s*mg\s*x\s*6|2\.5\s*g|2500\s*mg)\b", txt_to_parse):
        return 2.5
    if re.search(r"\b(?:500\s*mg\s*x\s*4|2\s*g|2000\s*mg|1g\s*x\s*2)\b", txt_to_parse):
        return 2.0
    return None


def check_hepatic_safety(
    proposed_drug: str,
    comorbidities: Optional[List[str]] = None,
    labs: Optional[Dict[str, float]] = None,
    dose_str: str = "",
    daily_dose_g: Optional[float] = None,
) -> Dict[str, Any]:
    """HepaticGuard: Kiểm soát an toàn trên bệnh nhân xơ gan / suy gan."""
    blocks: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []
    hepatic_rationale = _detect_hepatic_impairment(comorbidities, labs)
    if not hepatic_rationale:
        return {"blocks": blocks, "warnings": warnings, "safe": True}

    proposed_clean = proposed_drug.lower()
    if any(p in proposed_clean for p in _PARACETAMOL_KEYWORDS):
        est_daily_g = _estimate_paracetamol_daily_g(proposed_drug, dose_str, daily_dose_g)
        if est_daily_g is not None and est_daily_g > 2.0:
            blocks.append({
                "type": "HEPATIC_PARACETAMOL_OVERDOSE_HARD_BLOCK",
                "drug": proposed_drug,
                "daily_dose_g": est_daily_g,
                "severity": "CRITICAL",
                "source_id": "src-vn-duoc-thu-2022",
                "mechanism": f"Liều Paracetamol đề xuất ({est_daily_g:.1f}g/ngày) vượt quá ngưỡng trần an toàn 2g/ngày trên bệnh nhân có tổn thương gan ({hepatic_rationale}).",
                "management": "Giảm tổng liều Paracetamol xuống tối đa <= 2g/ngày (hoặc <= 500mg mỗi 6-8 giờ) để tránh cạn kiệt Glutathione và hoại tử tế bào gan cấp theo Dược thư Quốc gia.",
            })
        else:
            warnings.append({
                "type": "HEPATIC_PARACETAMOL_CAUTION",
                "drug": proposed_drug,
                "daily_dose_g": est_daily_g,
                "severity": "MAJOR",
                "source_id": "src-vn-duoc-thu-2022",
                "mechanism": f"Bệnh nhân có bệnh lý gan/xơ gan ({hepatic_rationale}): Cần giới hạn trần liều Paracetamol tối đa không quá 2g/24h.",
                "action": "Duy trì tổng liều <= 2g/ngày, theo dõi men gan và chức năng đông máu.",
            })

    if any(ns in proposed_clean for ns in _NSAID_HEPATIC_KEYWORDS):
        blocks.append({
            "type": "HEPATIC_NSAID_CONTRAINDICATION_HARD_BLOCK",
            "drug": proposed_drug,
            "severity": "CRITICAL",
            "source_id": "src-vn-duoc-thu-2022",
            "mechanism": (
                f"NSAID ức chế prostaglandin tại thận gây co mạch thận nặng, kích hoạt hội chứng gan-thận "
                f"(Hepatorenal Syndrome - HRS) và ức chế tiểu cầu làm tăng nguy cơ xuất huyết tiêu hóa do vỡ giãn tĩnh mạch thực quản "
                f"trên bệnh nhân có bệnh lý gan ({hepatic_rationale})."
            ),
            "management": "Chống chỉ định tuyệt đối nhóm NSAID ở bệnh nhân xơ gan/suy gan. Đổi sang Paracetamol <= 2g/ngày hoặc phối hợp giảm đau đa mô thức không NSAID (CONF-HEPATIC-NSAID).",
        })

    return {"blocks": blocks, "warnings": warnings, "safe": len(blocks) == 0}

