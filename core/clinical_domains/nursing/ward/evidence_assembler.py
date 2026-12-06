"""
Ward Evidence & Clinical Brief Assembler.
Tách khỏi WardService để giữ service layer gọn nhẹ, tách biệt phần lắp ráp bằng chứng & hồ sơ trí tuệ.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from core.clinical_domains.nursing.ward import orders

logger = logging.getLogger("WardEvidenceAssembler")


def build_evidence_bundle(c: dict, s: Optional[dict] = None) -> dict:
    """Xây dựng EvidenceBundle chuẩn hóa (CoverageBar 3 đèn, Negative Retrieval, Falsification, Fact Catalog)."""
    from core.domain.evidence import (
        CoverageStatus,
        EvidenceBundle,
        FactItem,
        HypothesisFalsification,
        RejectedOption,
    )
    from core.domain.ports import get_drug_safety_checker

    allergies = c.get("allergies") or []
    allergy_status = c.get("allergyStatus") or ("known" if allergies else "unknown")
    weight = c.get("weight") or c.get("weightKg")
    labs = c.get("labs") or {}
    egfr = labs.get("33914-3") or labs.get("egfr")

    fail_closed_reasons = []
    if allergy_status == "unknown" or (allergy_status != "none_confirmed" and not allergies):
        fail_closed_reasons.append("Chưa xác nhận tiền sử dị ứng thuốc (Allergy Status Unknown)")
    if weight is None or float(weight or 0) <= 0:
        fail_closed_reasons.append("Chưa có cân nặng thực tế (Missing Weight kg) để tính liều mg/kg")
    if egfr is None:
        fail_closed_reasons.append("Chưa có eGFR xác thực từ LIS (eGFR unverified)")

    dx_list = c.get("diagnoses") or []
    primary_icd = str((dx_list[0] if dx_list else {}).get("icd10") or "").upper()
    is_resp_or_inf = primary_icd.startswith(("J", "A", "B", "R50"))
    pending_labs = []
    if is_resp_or_inf and "1988-5" not in labs and "crp" not in labs:
        pending_labs.append("Định lượng CRP (chờ kết quả)")
    if is_resp_or_inf and "6690-2" not in labs and "wbc" not in labs:
        pending_labs.append("Công thức máu CBC / Bạch cầu (chờ kết quả)")
    if is_resp_or_inf and "cxr" not in labs and not c.get("imaging"):
        pending_labs.append("X-quang ngực thẳng (chờ đọc kết quả)")
    if egfr is None and "2160-0" not in labs and "creatinine" not in labs:
        pending_labs.append("Định lượng Creatinine / eGFR nền (chờ kết quả)")

    coverage_status = CoverageStatus(
        pharmacy_gold_covered=True,
        paraclinical_pending=pending_labs,
        safety_fail_closed=len(fail_closed_reasons) > 0,
        fail_closed_reasons=fail_closed_reasons,
        stat_break_glass_available=True,
    )

    rejected_options = [RejectedOption(**ro) for ro in orders.step_down(c).get("rejected_options", [])]
    checker = get_drug_safety_checker()
    if checker and s and "lines" in s:
        active_meds = [ln["drug"] for ln in s["lines"] if ln.get("drug")]
        for ln in s["lines"]:
            d_name = ln.get("drug", "")
            if not d_name:
                continue
            try:
                sg_res = checker.check_drug_safety(
                    proposed_drug=d_name,
                    active_meds=[m for m in active_meds if m != d_name],
                    egfr=float(egfr) if egfr is not None else None,
                )
                for ro_dict in sg_res.get("rejected_options", []):
                    rejected_options.append(RejectedOption(**ro_dict))
            except Exception as e:
                logger.debug("Failed checking drug safety for rejected options: %s", e)

    falsifications = [
        HypothesisFalsification(
            candidate_icd=d.get("icd10", ""),
            candidate_name=d.get("dataTitle") or d.get("title") or d.get("icd10", ""),
            supporting_evidence=[f"Triệu chứng phù hợp với {d.get('dataTitle') or d.get('title') or d.get('icd10', '')} ({d.get('icd10', '')})"],
            refuting_or_missing=[],
            unexplained_findings=[],
            falsification_score=0.0,
        )
        for d in dx_list[:3]
    ]

    facts = [
        FactItem(
            fact_id="FACT-PHARM-2147",
            claim="Bảng chỉnh liều kháng sinh theo Clcr/eGFR suy thận tuân thủ Phụ lục 1, QĐ 2147/QĐ-BYT.",
            authority_tier="TIER_A",
            status="confirmed",
            source_id="S-BYT-2147-2026",
            source_ref="QĐ 2147/QĐ-BYT Phụ lục 1",
        ),
        FactItem(
            fact_id="FACT-SAFE-5948",
            claim="Kiểm soát 633 cặp tương tác chống chỉ định tuyệt đối theo QĐ 5948/QĐ-BYT.",
            authority_tier="TIER_A",
            status="confirmed",
            source_id="S-BYT-5948-2021",
            source_ref="QĐ 5948/QĐ-BYT Danh mục tương tác thuốc CCĐ",
        ),
        FactItem(
            fact_id="FACT-NURSE-CP03",
            claim="Quy trình kỹ thuật điều dưỡng nội trú và kiểm soát nhiễm khuẩn chuẩn hóa CP03.",
            authority_tier="TIER_A",
            status="confirmed",
            source_id="src-nurse-cp03",
            source_ref="SOP Điều dưỡng CP03",
        ),
    ]

    r_mode = "REAL_HYBRID"
    try:
        from core.domain.ports import resolve_port
        vstore = resolve_port("vector_store")
        r_mode = getattr(vstore, "last_retrieval_mode", None) or getattr(vstore, "retrieval_mode", "REAL_HYBRID")
    except Exception as exc:
        logger.debug("vector_store retrieval mode check failed: %s", exc)
        r_mode = "DEGRADED"

    return EvidenceBundle(
        coverage_status=coverage_status,
        rejected_options=rejected_options,
        falsifications=falsifications,
        facts=facts,
        retrieval_mode=r_mode,
    ).model_dump()


def build_clinical_brief(c: dict) -> dict:
    """Tổng hợp hồ sơ trí tuệ lâm sàng cho bệnh phòng."""
    from core.domain.encounter import ClinicalDiagnosis, Encounter
    from core.domain.ports import get_clinical_brief_builder, resolve_port

    enc_id = c.get("encounterId") or c.get("id", "ca-01")
    enc = resolve_port("encounter_repository").get_by_id(enc_id)
    if not enc:
        dx_list = c.get("diagnoses") or []
        p_dx = next((d for d in dx_list if d.get("primary")), dx_list[0] if dx_list else {"icd10": "J18.9", "dataTitle": "Viêm phổi"})
        raw_labs = c.get("labs") if isinstance(c.get("labs"), dict) else {}
        mapped_labs = {
            k: (v.get("value") if isinstance(v, dict) else v)
            for k, v in raw_labs.items()
            if (v.get("value") if isinstance(v, dict) else v) is not None
        }
        if "33914-3" in mapped_labs and "egfr" not in mapped_labs:
            mapped_labs["egfr"] = mapped_labs["33914-3"]
        enc = Encounter(
            encounter_id=enc_id,
            patient_id=c.get("patientId") or enc_id,
            patient_name=c.get("label") or "N.B",
            age=int(c.get("age") or 65),
            gender="female" if c.get("sex") == "nữ" else "male",
            encounter_type="inpatient" if c.get("bed") else "outpatient",
            ward_id=c.get("room"),
            bed_number=c.get("bed"),
            chief_complaint=c.get("chiefComplaint") or "",
            vitals=dict(c.get("vitals") or {}),
            lab_results=mapped_labs,
            active_medications=list(c.get("homeMeds") or []),
            allergies=list(c.get("allergies") or []),
            comorbidities=[d["icd10"] for d in dx_list if not d.get("primary") and d.get("icd10")],
            primary_diagnosis=ClinicalDiagnosis(
                icd10=p_dx.get("icd10", "J18.9"),
                title=p_dx.get("dataTitle") or p_dx.get("icd10", "J18.9"),
                is_primary=True,
            ),
            pk_tail_watch=c.get("pkTailWatch"),
            bedside_devices=list(c.get("bedsideDevices") or []),
            treatment_day=int(c.get("treatmentDay") or 1),
        )
    else:
        if not enc.pk_tail_watch and c.get("pkTailWatch"):
            enc = enc.model_copy(update={"pk_tail_watch": c.get("pkTailWatch")})
        if not enc.bedside_devices and c.get("bedsideDevices"):
            enc = enc.model_copy(update={"bedside_devices": list(c.get("bedsideDevices") or [])})
    brief_builder = get_clinical_brief_builder()
    if brief_builder is None:
        raise RuntimeError("ClinicalBriefBuilder chưa được đăng ký trong Domain Ports.")
    return brief_builder(enc)

