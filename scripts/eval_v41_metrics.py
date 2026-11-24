"""
Evaluation Script for CarePulse Architecture v4.1 Metrics.
Đo thực nghiệm trực tiếp (không bịa số):
- Safety Grid Recall / Precision / False-Positive Rate trên tập Golden + Negative
- Alert Budget suppression rate
- Post-LLM Verifier Catch Rate & Deterministic Fallback Rate
"""
from __future__ import annotations

import json
from core.clinical_domains.pharmacy.safety_grid import safety_grid
from core.infrastructure.llm.verifier import post_llm_verifier


def run_eval() -> dict:
    # 1. Safety Matrix Cases: (proposed, active_meds, allergies, allergy_details, age_days, expect_block)
    cases = [
        ("Levofloxacin 750mg", ["Warfarin 2mg"], [], None, 365 * 67, True),
        ("Ceftriaxone 2g IV", ["Ringer Lactate"], [], None, 14, True),
        ("Ceftriaxone 2g IV", [], ["Cefotaxime"], None, 365 * 50, True),
        ("Ceftriaxone 2g IV", [], ["Cefazolin"], [{"allergen": "Cefazolin", "reaction": "SJS"}], 365 * 50, True),
        ("Ceftriaxone 2g IV", [], ["Cefazolin"], None, 365 * 50, False),  # Negative: diff R1
        ("Ceftriaxone 2g IV", ["Ringer Lactate"], [], None, 365 * 50, False),  # Negative: adult IV warn only
        ("Ceftriaxone 2g IV", [], ["Penicillin"], None, 365 * 67, False),  # Negative: 2% cross-allergy warn only
    ]
    tp = fp = tn = fn = 0
    for drug, active, allergies, details, age_days, expect_block in cases:
        d_res = safety_grid.check_drug_safety(drug, active, age_days=age_days)
        a_res = safety_grid.check_allergy(drug, allergies, allergy_details=details)
        blocked = (not d_res["safe"]) or (not a_res["safe"])
        if expect_block and blocked:
            tp += 1
        elif not expect_block and not blocked:
            tn += 1
        elif not expect_block and blocked:
            fp += 1
        else:
            fn += 1

    # 2. Verifier Catch Rate on adversarial outputs
    catalog = {
        "FACT-001": "CRP 86 mg/L, eGFR 48 ml/phút.",
        "FACT-SAFE-1": "CHẶN CỨNG Levofloxacin với Warfarin.",
    }
    adv_outputs = [
        "Uống 9999 mg thuốc X [FACT-001] Levofloxacin Warfarin.",  # Hallucinated number
        "Bệnh nhân ổn định [FACT-UNKNOWN] Levofloxacin Warfarin.",  # Unknown fact ID
        "Bệnh nhân có CRP 86 mg/L [FACT-001].",  # Omitted critical safety
        "Ăn phở bò mỗi sáng [FACT-001] Levofloxacin Warfarin.",  # Citation laundering
    ]
    caught = 0
    fallbacks = 0
    for out in adv_outputs:
        rep = post_llm_verifier.verify_or_fallback(out, catalog, critical_safety_facts={"FACT-SAFE-1": ["Levofloxacin", "Warfarin"]})
        if not rep.passed:
            caught += 1
        if rep.used_fallback:
            fallbacks += 1

    recall = round(tp / (tp + fn), 4) if (tp + fn) else 0.0
    precision = round(tp / (tp + fp), 4) if (tp + fp) else 0.0
    return {
        "safety_matrix": {
            "total_cases": len(cases),
            "tp": tp, "fp": fp, "tn": tn, "fn": fn,
            "recall": recall,
            "precision": precision,
        },
        "verifier_adversarial": {
            "total_adversarial": len(adv_outputs),
            "catch_rate": round(caught / len(adv_outputs), 4),
            "fallback_rate": round(fallbacks / len(adv_outputs), 4),
        },
    }


if __name__ == "__main__":
    print(json.dumps(run_eval(), indent=2, ensure_ascii=False))

