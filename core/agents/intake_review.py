"""Soát an toàn hồ sơ ngoại trú đã duyệt từ khối thu nhận giọng nói (ClinLoop · VoiceForm → CarePulse).

Hợp đồng `ApprovedIntakeBundle v1` → `SafetyReview v1` (docs/PRD_COLLAB_CP04_CP02.md §7), bản gọn:
- Đầu vào chỉ gồm dữ kiện bác sĩ ĐÃ duyệt (Cổng A) và các gợi ý điều trị cần soát. Không nhận nguyên văn hội thoại.
- Toàn bộ quyết định chạy ở Làn 1 (lưới an toàn tất định, 0% LLM) qua `safety_facade`.
- Tri-state trung thực: dị ứng / thuốc đang dùng `unknown` hoặc thiếu eGFR → không bao giờ trả `OK` cho gợi ý thuốc.
- Không ghi log nội dung lâm sàng; kết quả chỉ chứa mã, mức cảnh báo và tên hoạt chất đã chuẩn hóa.
"""
from __future__ import annotations

import re
import time
from typing import Any, Literal

from core.agents.clinical_facades import safety_facade
from core.domain.ports import resolve_port

SCHEMA_VERSION = "1.0"
RULESET_VERSION = "carepulse-lane1-v5.0"

DRUG_SECTIONS = frozenset({"medication", ""})  # "" = nguồn không ghi mục: soát cho chắc (fail-closed)

TriState = Literal["present", "none_confirmed", "unknown"]
Verdict = Literal["BLOCKED", "CAUTION", "INSUFFICIENT_DATA", "OK", "NO_DRUG"]

# Tách câu gợi ý thành mệnh đề để bắt mọi hoạt chất được nêu (chuẩn hóa theo cụm dài nhất, không khớp mờ).
_CLAUSE_SPLIT = re.compile(r"[;,.:+/()\n]|\s(?:và|cùng|hoặc|hay|với|sau đó|rồi)\s", re.IGNORECASE)
_LAYER_BY_TYPE = (
    ("RENAL", "RENAL"),
    ("HEPATIC", "HEPATIC"),
    ("PREGNAN", "PREGNANCY"),
    ("LACTATION", "PREGNANCY"),
    ("IV", "IV_YSITE"),
    ("BHYT", "BHYT"),
    ("DDI", "DDI"),
)


def _normalizer() -> Any:
    return resolve_port("drug_normalizer")


def resolve_drugs(text: str) -> list[str]:
    """Trả về danh sách hoạt chất (tên chuẩn) xuất hiện trong một câu tự do, giữ thứ tự, không trùng."""
    found: list[str] = []
    for clause in _CLAUSE_SPLIT.split(text or ""):
        clause = clause.strip()
        if len(clause) < 3:
            continue
        info = _normalizer().normalize(clause)
        if info.get("is_mapped"):
            key = str(info.get("key") or info.get("generic_name")).lower()
            if key and key not in found:
                found.append(key)
    return found


def _layer(alert_type: str, fallback: str) -> str:
    upper = (alert_type or "").upper()
    for marker, layer in _LAYER_BY_TYPE:
        if marker in upper:
            return layer
    return fallback


def _alerts_from_check(drug: str, check: dict[str, Any]) -> list[dict[str, Any]]:
    """Chuyển kết quả lưới an toàn thành cảnh báo tiếng Việt có mức độ, lớp và nguồn."""
    alerts: list[dict[str, Any]] = []
    drug_safety = check.get("drug_safety") or {}
    allergy = check.get("allergy_safety") or {}
    for hb in drug_safety.get("hard_blocks", []):
        detail = hb.get("recommended_dose") or hb.get("management") or ""
        alerts.append({
            "severity": "CRITICAL",
            "layer": _layer(str(hb.get("type", "")), "DDI"),
            "drug": drug,
            "message_vi": hb.get("action") or hb.get("mechanism") or "Chống chỉ định theo lưới an toàn",
            "detail_vi": detail,
            "source_id": hb.get("source_id") or ("QD-2147-BYT" if "RENAL" in str(hb.get("type", "")) else "QD-5948-BYT"),
        })
    for w in drug_safety.get("warnings", []):
        alerts.append({
            "severity": str(w.get("severity") or "MODERATE").upper(),
            "layer": _layer(str(w.get("type", "")), "DDI"),
            "drug": drug,
            "message_vi": w.get("action") or w.get("mechanism") or "Cần theo dõi",
            "detail_vi": w.get("management") or w.get("recommended_dose") or "",
            "source_id": w.get("source_id") or "QD-5948-BYT",
        })
    for b in allergy.get("blocks", []):
        alerts.append({"severity": "CRITICAL", "layer": "ALLERGY", "drug": drug,
                       "message_vi": b.get("message") or "Dị ứng / phản ứng chéo", "detail_vi": "",
                       "source_id": "allergy_taxonomy"})
    for w in allergy.get("warnings", []):
        alerts.append({"severity": "MAJOR", "layer": "ALLERGY", "drug": drug,
                       "message_vi": w.get("message") or "Nguy cơ phản ứng chéo", "detail_vi": "",
                       "source_id": "allergy_taxonomy"})
    return alerts


def _coverage(bundle: dict[str, Any], unresolved: list[str]) -> dict[str, Any]:
    missing: list[str] = []
    if bundle.get("allergy_status", "unknown") == "unknown":
        missing.append("Dị ứng chưa được hỏi hoặc chưa duyệt")
    if bundle.get("medication_status", "unknown") == "unknown":
        missing.append("Thuốc đang dùng chưa được hỏi hoặc chưa duyệt")
    if bundle.get("egfr") is None:
        missing.append("Chưa có eGFR / creatinin")
    for name in unresolved:
        missing.append(f"Thuốc chưa chuẩn hóa được: {name}")
    return {"status": "INSUFFICIENT_DATA" if missing else "OK", "missing": missing}


def review_intake(bundle: dict[str, Any]) -> dict[str, Any]:
    """ApprovedIntakeBundle v1 → SafetyReview v1 (Làn 1, tất định)."""
    started = time.perf_counter()
    medications: list[str] = []
    unresolved: list[str] = []
    for spoken in bundle.get("medications") or []:
        drugs = resolve_drugs(str(spoken))
        if drugs:
            medications.extend(d for d in drugs if d not in medications)
        elif str(spoken).strip():
            unresolved.append(str(spoken).strip()[:60])
    allergies = [str(a).strip() for a in (bundle.get("allergies") or []) if str(a).strip()]
    egfr = bundle.get("egfr")
    coverage = _coverage(bundle, unresolved)

    proposals: list[dict[str, Any]] = []
    excluded: list[str] = []
    for item in bundle.get("proposals") or []:
        # Chỉ gợi ý thuộc mục thuốc mới là đề xuất kê thuốc; mục khác có thể nhắc tên thuốc làm ngữ cảnh
        # (ví dụ "nếu cân nhắc ibuprofen thì làm creatinin") và không được soát như một y lệnh thuốc.
        section = str(item.get("section") or "")
        drugs = resolve_drugs(str(item.get("text", ""))) if section in DRUG_SECTIONS else []
        alerts: list[dict[str, Any]] = []
        for drug in drugs:
            check = safety_facade.check(proposed_drug=drug, active_meds=medications, egfr=egfr, allergies=allergies)
            alerts.extend(_alerts_from_check(drug, check))
            if not check.get("is_safe_to_prescribe", True) and drug not in excluded:
                excluded.append(drug)
        verdict: Verdict
        if not drugs:
            verdict = "NO_DRUG"
        elif any(a["severity"] == "CRITICAL" for a in alerts):
            verdict = "BLOCKED"
        elif coverage["missing"]:
            verdict = "INSUFFICIENT_DATA"  # Fail-closed: thiếu dữ liệu nền thì không chấm xanh
        elif alerts:
            verdict = "CAUTION"
        else:
            verdict = "OK"
        proposals.append({"suggestion_id": str(item.get("suggestion_id", "")), "drugs": drugs,
                          "verdict": verdict, "alerts": alerts})

    return {
        "schema_version": SCHEMA_VERSION,
        "case_ref": str(bundle.get("case_ref", "")),
        "ruleset_version": RULESET_VERSION,
        "coverage": coverage,
        "active_medications": medications,
        "proposals": proposals,
        "drug_constraints": {"excluded_drugs": excluded},
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
    }


__all__ = ["review_intake", "resolve_drugs", "SCHEMA_VERSION", "RULESET_VERSION"]
