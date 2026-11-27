"""
Deterministic Maternal (Pregnancy/Lactation) & R1-Side-Chain Allergy Checkers.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple


def _drug_token_in(needle: str, haystack: str) -> bool:
    n = (needle or "").strip().lower()
    if not n:
        return False
    return re.search(rf"(?<!\w){re.escape(n)}(?!\w)", haystack) is not None

_PREGNANCY_ABSOLUTE_BLOCKS: Dict[str, str] = {
    "warfarin": "Nguy cơ dị tật thai nhi, xuất huyết nội sọ bào thai (Hội chứng Warfarin bào thai).",
    "methotrexate": "Gây độc tế bào, sảy thai và quái thai nghiêm trọng.",
    "enalapril": "Thuốc ức chế men chuyển (ACEi): gây thiểu ối, vô niệu, suy thận và dị tật sọ mặt bào thai.",
    "losartan": "Thuốc chẹn thụ thể AT1 (ARB): gây độc thận và dị tật bào thai tương tự ACEi.",
    "valsartan": "Thuốc chẹn thụ thể AT1 (ARB): chống chỉ định tuyệt đối thai kỳ.",
    "candesartan": "Thuốc chẹn thụ thể AT1 (ARB): chống chỉ định tuyệt đối thai kỳ.",
    "levofloxacin": "Quinolone: nguy cơ thoái hóa sụn khớp phát triển ở thai nhi.",
    "ciprofloxacin": "Quinolone: nguy cơ thoái hóa sụn khớp ở thai nhi.",
    "doxycycline": "Tetracycline: đổi màu răng vĩnh viễn và giảm phát triển xương ở thai nhi.",
    "phenytoin": "Hội chứng Hydantoin bào thai.",
    "valproic acid": "Nguy cơ dị tật ống thần kinh cao (Spina bifida).",
}
_PREG_NSAIDS = ("ibuprofen", "celecoxib", "naproxen", "meloxicam", "diclofenac", "ketorolac")


def check_pregnancy_and_lactation_safety(
    lactmed_rules: Dict[str, Dict[str, Any]],
    proposed_drug: str,
    is_pregnant: bool = False,
    is_lactating: bool = False,
    trimester: Optional[int] = None,
) -> Dict[str, Any]:
    """Kiểm tra an toàn thai kỳ (FDA/BYT) và an toàn nuôi con bằng sữa mẹ (LactMed)."""
    blocks: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []
    proposed_clean = proposed_drug.lower()

    if is_pregnant:
        for b_drug, b_msg in _PREGNANCY_ABSOLUTE_BLOCKS.items():
            if _drug_token_in(b_drug, proposed_clean):
                blocks.append({
                    "type": "PREGNANCY_CONTRAINDICATION_HARD_BLOCK",
                    "drug": proposed_drug,
                    "source_id": "SRC_BYT_OBSTETRICS_SAFETY",
                    "message": f"Chống chỉ định tuyệt đối trong thai kỳ: {b_msg}",
                })
        if (trimester == 3 or trimester is None) and any(_drug_token_in(ns, proposed_clean) for ns in _PREG_NSAIDS):
            blocks.append({
                "type": "PREGNANCY_NSAID_THIRD_TRIMESTER_BLOCK",
                "drug": proposed_drug,
                "source_id": "SRC_FDA_NSAID_PREGNANCY",
                "message": "Chống chỉ định NSAID từ tuần 20/quý 3 thai kỳ do nguy cơ đóng sớm ống động mạch và thiểu ối.",
            })

    if is_lactating:
        matched_lact = next(
            (lact_info for lact_drug, lact_info in lactmed_rules.items() if _drug_token_in(lact_drug, proposed_clean) or _drug_token_in(proposed_clean, lact_drug.lower())),
            None,
        )
        if matched_lact:
            risk = matched_lact.get("risk_level", "COMPATIBLE")
            if risk == "CONTRAINDICATED":
                blocks.append({
                    "type": "LACTATION_CONTRAINDICATION_HARD_BLOCK",
                    "drug": proposed_drug,
                    "risk_level": "CONTRAINDICATED",
                    "source_id": "SRC_NCBI_LACTMED_2023",
                    "message": f"Chống chỉ định trong thời kỳ cho con bú theo LactMed: {matched_lact.get('summary', '')[:180]}...",
                })
            elif risk == "CAUTION":
                warnings.append({
                    "type": "LACTATION_CAUTION_WARNING",
                    "drug": proposed_drug,
                    "risk_level": "CAUTION",
                    "source_id": "SRC_NCBI_LACTMED_2023",
                    "message": f"Thận trọng khi cho con bú theo LactMed: {matched_lact.get('summary', '')[:180]}...",
                })

    return {"blocks": blocks, "warnings": warnings, "safe": len(blocks) == 0}


def resolve_drug_class_and_r1(
    allergy_classes: Dict[str, str],
    allergy_r1_groups: Dict[str, str],
    name: str,
) -> Tuple[Optional[str], Optional[str]]:
    clean = name.lower()
    d_cls = allergy_classes.get(clean)
    r1_grp = allergy_r1_groups.get(clean)
    if not d_cls:
        for d, c in allergy_classes.items():
            if d in clean or clean in d:
                d_cls = c
                r1_grp = allergy_r1_groups.get(d)
                break
    return d_cls, r1_grp


def check_allergy(
    allergy_classes: Dict[str, str],
    allergy_r1_groups: Dict[str, str],
    allergy_mechanism_rules: Dict[str, Any],
    cross_reactions: List[Dict[str, Any]],
    drug: str,
    allergies: List[str],
    allergy_details: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Kiểm tra dị ứng dựa trên chuỗi nhánh R1 và cơ chế phản ứng (IgE_immediate vs severe_delayed_SCAR)."""
    warnings: List[Dict[str, Any]] = []
    blocks: List[Dict[str, Any]] = []
    drug_clean = drug.lower()
    drug_class, drug_r1 = resolve_drug_class_and_r1(allergy_classes, allergy_r1_groups, drug)

    scar_keywords = (
        allergy_mechanism_rules.get("severe_delayed_SCAR", {}).get("keywords")
        or ["sjs", "ten", "dress", "agep", "stevens-johnson", "scar"]
    )
    scar_allergens: set[str] = set()
    for det in (allergy_details or []):
        blob = f"{det.get('reaction', '')} {det.get('mechanism', '')} {det.get('severity', '')}".lower()
        if any(kw in blob for kw in scar_keywords):
            allergen_name = str(det.get("allergen") or det.get("drug") or "").lower()
            if allergen_name:
                scar_allergens.add(allergen_name)

    for allergy in allergies:
        allergy_clean = allergy.lower()
        allergy_class, allergy_r1 = resolve_drug_class_and_r1(allergy_classes, allergy_r1_groups, allergy)
        if not allergy_class:
            allergy_class = allergy_clean

        is_scar = any(sa in allergy_clean or allergy_clean in sa for sa in scar_allergens)
        if is_scar and drug_class and allergy_class and drug_class == allergy_class:
            blocks.append({
                "type": "ALLERGY_SEVERE_DELAYED_SCAR",
                "allergy": allergy,
                "drug": drug,
                "mechanism": "severe_delayed_SCAR",
                "escalate_to": "Immunology / Allergy Consult",
                "risk": "CRITICAL",
                "message": f"CHỐNG CHỈ ĐỊNH TUYỆT ĐỐI (SCAR - SJS/TEN/DRESS): Tiền sử phản ứng da nặng với {allergy}; cấm toàn bộ nhóm {drug_class}, cần hội chẩn Dị ứng - Miễn dịch lâm sàng.",
            })
            continue

        if allergy_clean in drug_clean or (len(drug_clean) >= 4 and drug_clean in allergy_clean):
            blocks.append({
                "type": "ALLERGY_DIRECT",
                "allergy": allergy,
                "drug": drug,
                "risk": "100%",
                "message": f"Trùng trực tiếp hoạt chất dị ứng {allergy}. Nguy cơ sốc phản vệ cao.",
            })
            continue

        if drug_class == "cephalosporin" and allergy_class == "cephalosporin" and drug_r1 and allergy_r1:
            if drug_r1 == allergy_r1:
                blocks.append({
                    "type": "ALLERGY_SAME_R1_SIDE_CHAIN",
                    "allergy": allergy,
                    "drug": drug,
                    "r1_group": drug_r1,
                    "risk": "40%",
                    "message": f"CHẶN DỊ ỨNG CHÉO R1: {drug} và {allergy} dùng chung chuỗi nhánh R1 ({drug_r1}) — nguy cơ phản ứng chéo cao.",
                })
            else:
                warnings.append({
                    "type": "CROSS_ALLERGY_DIFFERENT_R1_LOW_RISK",
                    "allergy": allergy,
                    "drug": drug,
                    "r1_group_drug": drug_r1,
                    "r1_group_allergy": allergy_r1,
                    "risk_percentage": 0.01,
                    "severity": "INFO",
                    "message": f"Khác chuỗi nhánh R1 ({allergy_r1} vs {drug_r1}): Nguy cơ dị ứng chéo giữa {allergy} và {drug} rất thấp (<1%). Không chặn cứng.",
                    "nursing_task": "Theo dõi dấu hiệu quá mẫn trong 30 phút đầu sau truyền.",
                })
            continue

        if drug_class and allergy_class and drug_class == allergy_class:
            blocks.append({
                "type": "ALLERGY_DIRECT",
                "allergy": allergy,
                "drug": drug,
                "risk": "100%",
                "message": f"Trùng nhóm {allergy_class}. Nguy cơ sốc phản vệ cao.",
            })
            continue

        matched_cross = next(
            (
                cr for cr in cross_reactions
                if {cr.get("source_class", "").lower(), cr.get("target_class", "").lower()} == {allergy_class, drug_class}
            ),
            None,
        )
        if matched_cross:
            if matched_cross.get("severity", "WARNING") == "CRITICAL":
                blocks.append({
                    "type": "ALLERGY_DIRECT",
                    "allergy": allergy,
                    "drug": drug,
                    "risk": f"{int(matched_cross.get('risk_percentage', 1.0) * 100)}%",
                    "message": matched_cross.get("clinical_note", "Dị ứng nhóm nghiêm trọng."),
                })
            else:
                warnings.append({
                    "type": "CROSS_ALLERGY_WARNING",
                    "allergy": allergy,
                    "drug": drug,
                    "risk_percentage": float(matched_cross.get("risk_percentage", 0.02)),
                    "severity": "WARNING",
                    "message": matched_cross.get("clinical_note", "Nguy cơ dị ứng chéo thấp."),
                    "nursing_task": "Theo dõi sát dấu hiệu dị ứng trong 30 phút đầu sau khi truyền thuốc.",
                })
        elif "penicillin" in allergy_clean and ("ceftriaxone" in drug_clean or "cef" in drug_clean):
            warnings.append({
                "type": "CROSS_ALLERGY_WARNING",
                "allergy": allergy,
                "drug": drug,
                "risk_percentage": 0.02,
                "severity": "WARNING",
                "message": "Nguy cơ dị ứng chéo giữa Penicillin và Cephalosporin thế hệ 3 khác chuỗi R1 là rất thấp (~2%).",
                "nursing_task": "Theo dõi sát dấu hiệu dị ứng trong 30 phút đầu sau khi truyền thuốc.",
            })

    return {"blocks": blocks, "warnings": warnings, "safe": len(blocks) == 0}

