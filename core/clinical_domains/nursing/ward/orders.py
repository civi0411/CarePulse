"""Phiếu y lệnh theo người bệnh: AI soạn nháp từ phác đồ → ba vai duyệt từng dòng → chính thức → xuất.

Quy tắc (PRD CP04 mục 5, đã chốt):
- Chỉ "Bác sĩ · viết y lệnh" sửa / thêm / bỏ dòng. Sửa dòng → xác nhận của hai vai kia trên dòng đó bị đặt lại,
  bác sĩ tự xác nhận, dòng gắn nhãn "Bác sĩ đã sửa" kèm lý do.
- "Dược sĩ lâm sàng" và "Điều dưỡng" chỉ góp ý; gửi góp ý đồng thời là xác nhận. Mỗi góp ý là một phiên bản.
- Y lệnh chính thức khi mọi dòng còn hiệu lực có đủ ba xác nhận và không dòng nào bị chặn.
- Ba xác nhận phải của ba người khác nhau: mỗi ô xác nhận lưu mã người dùng đã xác thực, một người không giữ hai ô trên cùng dòng.
- Không có tự động duyệt (Bất biến 2). Dòng bị chặn bởi luật an toàn không ai xác nhận được (Bất biến 1).
- Không có phác đồ / ngoài phạm vi phác đồ → AI không soạn (Safe Mode, Bất biến 7); bác sĩ tự kê, vẫn soát an toàn.

"AI soạn" ở đây là luật đọc phác đồ trong knowledge/doctor/, không có mô hình ngôn ngữ.
"""
from datetime import UTC, datetime
import os
from typing import Union

from core.domain.scoring import calculate_curb65
from core.domain.ports import Principal

from . import knowledge as kb
from .safety import check_line, mentions

ROLES = ("doctor_order", "doctor_drug", "nurse")
ROLE_LABEL = {"doctor_order": "Bác sĩ · viết y lệnh", "doctor_drug": "Dược sĩ · thẩm định an toàn", "nurse": "Điều dưỡng"}
DEFAULT_ORDER_MODE = os.environ.get("CAREPULSE_ORDER_MODE", "three_sign_legacy")


def resolve_order_mode(sheet: dict) -> str:
    """Xác định chế độ vận hành y lệnh kết hợp cờ Kill Switch an toàn."""
    try:
        from core.infrastructure.governance.kill_switch import kill_switch
        raw_mode = sheet.get("operating_mode") or os.environ.get("CAREPULSE_ORDER_MODE", "three_sign_legacy")
        if raw_mode == "two_lane" and not kill_switch.is_enabled("enable_two_lane_orders"):
            return "three_sign_legacy"
        return raw_mode
    except Exception:
        return sheet.get("operating_mode") or os.environ.get("CAREPULSE_ORDER_MODE", "three_sign_legacy")
OVERRIDE_REASON_CODES = (
    "BENEFIT_OUTWEIGHS_RISK",
    "NO_ALTERNATIVE_AVAILABLE",
    "PATIENT_TOLERATED_PREVIOUSLY",
    "SPECIALIST_CONSENSUS",
)


def normalize_role(role: str) -> str:
    """Chuẩn hóa vai trò người dùng về các khóa nội bộ hợp nhất."""
    mapping = {
        "doctor": "doctor_order",
        "attending_physician": "doctor_order",
        "pharmacist": "doctor_drug",
        "clinical_pharmacist": "doctor_drug",
        "drug_reviewing_physician": "doctor_drug",
        "nurse": "nurse",
        "charge_nurse": "nurse",
    }
    return mapping.get(role, role)
SRC_PATHWAY = ["src-by-cap-2020", "src-idsa-cap-2019"]
SRC_WARFARIN = "src-vn-warfarin-guide"
RECORD_CONFIRMER = "emr-record"  # ô xác nhận của dòng hồ sơ đã duyệt: không mang tên người kê
EDITABLE = ("drug", "dose", "route", "frequency", "duration", "text", "reason")
LOINC_UREA, LOINC_CRP, LOINC_EGFR, LOINC_INR = "3094-0", "1988-5", "33914-3", "6301-6"

IV_TO_PO_HARD_EXCLUSIONS = {
    "I33": "Viêm nội tâm mạc nhiễm khuẩn (Infective Endocarditis)",
    "G00": "Viêm màng não mủ / Hệ thần kinh trung ương (CNS Infection)",
    "G06": "Áp xe nội sọ / tủy sống (Intracranial/Intraspinal Abscess)",
    "M86": "Viêm xương tủy xương (Osteomyelitis)",
    "J86": "Mủ màng phổi / Áp xe sâu chưa dẫn lưu (Undrained Empyema/Abscess)",
    "T81.4": "Nhiễm khuẩn sâu liên quan đến mô ghép / cấy ghép dụng cụ nhân tạo (Deep Surgical/Device Infection)",
    "A41.9": "Nhiễm khuẩn huyết chưa kiểm soát ổ nhiễm (Uncontrolled Sepsis/Bacteremia)",
}


class OrderError(Exception):
    """Thao tác không hợp lệ theo quy tắc duyệt (trả 400/403 cho API)."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def now() -> str:
    return datetime.now(UTC).isoformat()


# ---------------------------------------------------------------- đánh giá đầu vào
def curb65(case: dict) -> dict:
    """CURB-65 lúc vào viện (tính toán chuẩn hóa qua core/clinical_domains/doctor/scoring.py)."""
    adm = case.get("admission") or {}
    v, labs = adm.get("vitals") or case["vitals"], adm.get("labs") or case["labs"]
    c_hit = bool(case.get("confused"))
    u_hit = (labs.get(LOINC_UREA) or 0) > 7
    r_hit = (v.get("rr") or 0) >= 30
    b_hit = (v.get("sbp") or 999) < 90 or (v.get("dbp") or 999) <= 60
    age_hit = case["age"] >= 65

    scoring_res = calculate_curb65(
        confusion=c_hit,
        urea_high=u_hit,
        rr_high=r_hit,
        bp_low=b_hit,
        age=case["age"]
    )
    items = [
        ("C", "Lú lẫn", c_hit),
        ("U", "Urê máu > 7 mmol/L", u_hit),
        ("R", "Nhịp thở ≥ 30 lần/phút", r_hit),
        ("B", "HA tâm thu < 90 hoặc tâm trương ≤ 60 mmHg", b_hit),
        ("65", "Tuổi ≥ 65", age_hit),
    ]
    return {
        "score": scoring_res["score"],
        "items": [{"code": c, "label": lbl, "hit": hit} for c, lbl, hit in items],
        "recommendation": scoring_res.get("recommendation"),
        "severity": scoring_res.get("severity"),
        "sources": ["src-by-cap-2020", "src-idsa-cap-2019"]
    }


def step_down(case: dict) -> dict:
    """Tiêu chuẩn chuyển kháng sinh tĩnh mạch sang uống (QĐ 4815, step_down_criteria) có 7 loại trừ cứng."""
    v = case.get("vitals") or {}
    labs = case.get("labs") or {}
    prev = case.get("previousLabs") or {}
    crp, crp0 = labs.get(LOINC_CRP), prev.get(LOINC_CRP)

    # 7 Loại trừ cứng (IV-to-PO Hard Exclusions)
    hard_exclusions: list[str] = []
    dx_codes = [str(d.get("icd10", "")).upper() for d in case.get("diagnoses", [])]
    for code, desc in IV_TO_PO_HARD_EXCLUSIONS.items():
        if any(c.startswith(code) for c in dx_codes):
            hard_exclusions.append(f"Chống chỉ định tuyệt đối chuyển PO: {desc} (ICD-10 {code})")

    anc = labs.get("ANC") or labs.get("anc") or labs.get("neutrophil_abs")
    if anc is not None and float(anc) < 0.5:
        hard_exclusions.append(f"Giảm bạch cầu trung tính nặng (ANC {anc} < 0.5 G/L)")

    if case.get("oral_tolerance") is False or case.get("npo") is True:
        hard_exclusions.append("Kém dung nạp đường uống / NPO / Liệt ruột")

    if case.get("s_aureus_bacteremia") or case.get("staph_aureus_bacteremia"):
        hard_exclusions.append("Nhiễm khuẩn huyết do Tụ cầu vàng (S. aureus bacteremia)")

    temp = v.get("temp", 37.0)
    hr = v.get("hr", 80)
    sbp = v.get("sbp", 120)
    rr = v.get("rr", 20)
    spo2 = v.get("spo2", 98)

    items = [
        ("Nhiệt độ ≤ 37,8 °C", temp <= 37.8),
        ("Mạch < 100 lần/phút, HA tâm thu ≥ 90 mmHg", hr < 100 and sbp >= 90),
        ("Nhịp thở ≤ 24 lần/phút, SpO₂ ≥ 90%", rr <= 24 and spo2 >= 90),
        ("CRP giảm ≥ 50% so với lúc vào viện", bool(crp is not None and crp0 and crp <= crp0 * 0.5)),
    ]
    for excl in hard_exclusions:
        items.append((excl, False))

    met = (len(hard_exclusions) == 0) and all(ok for _, ok in items)
    rejected_options = [
        {
            "candidate_name": "Chuyển kháng sinh IV sang PO",
            "candidate_type": "route",
            "reason": excl,
            "contraindication_code": "CI_IV_TO_PO_HARD_EXCLUSION",
            "trigger_values": {"hard_exclusion": excl},
            "source_id": "src-by-cap-2020",
            "alternative_suggested": "Duy trì kháng sinh tĩnh mạch qua GATE_6",
        }
        for excl in hard_exclusions
    ]
    return {
        "met": met,
        "items": [{"label": lbl, "ok": ok} for lbl, ok in items],
        "hard_exclusions": hard_exclusions,
        "rejected_options": rejected_options,
        "sources": ["src-by-cap-2020", "src-by-ams-2020"],
    }


# Bí danh tương thích ngược cho đánh giá chuyển đường uống (IV-to-PO Step-Down)
eval_iv_to_po = step_down


def _primary(case: dict) -> str:
    diags = case.get("diagnoses") or []
    if not diags:
        return "Z00"
    return next((d["icd10"] for d in diags if d.get("primary")), diags[0].get("icd10", "Z00"))


def _data_read(case: dict, drug: str) -> list[str]:
    labs = case["labs"]
    out = []
    if (e := labs.get(LOINC_EGFR)) is not None:
        out.append(f"eGFR {e:g} mL/min/1.73m²")
    out.append(f"Dị ứng: {', '.join(case['allergies']) or 'không ghi nhận'}")
    if case["homeMeds"]:
        out.append(f"Thuốc đang dùng: {'; '.join(case['homeMeds'])}")
    if mentions(drug, "warfarin") and (inr := labs.get(LOINC_INR)) is not None:
        out.append(f"INR {inr:g} (mục tiêu 2,0–3,0)")
    return out


def _is_chronic(order: dict) -> bool:
    d = (order.get("duration") or "").lower()
    return "duy trì" in d or "toa" in d


# ---------------------------------------------------------------- soạn nháp
def _line(id_: str, kind: str, origin: str, **f) -> dict:
    return {
        "id": id_, "kind": kind, "origin": origin, "rev": 1,
        "drug": f.get("drug", ""), "ingredient": f.get("ingredient", ""), "dose": f.get("dose", ""), "route": f.get("route", ""),
        "frequency": f.get("frequency", ""), "duration": f.get("duration", ""), "text": f.get("text", ""),
        "reason": f.get("reason", ""), "highAlert": bool(f.get("highAlert")), "sources": f.get("sources", []),
        "dataRead": f.get("dataRead", []), "notes": f.get("notes", []),
        "safety": {"status": "ok", "findings": [], "nurseNotes": []},
        "confirm": _unconfirmed(), "edited": False, "history": [], "comments": [],
        "removed": False, "removeReason": "", "safetyChanged": False,
        "overridden": False, "override_reason": "", "override_note": "", "overridden_by": "",
    }


def build_draft(case: dict) -> dict:
    icd = _primary(case)
    dx = kb.icd10().get(icd, {})
    is_inpatient = case.get("is_inpatient", case.get("encounter_type") not in ("outpatient",))
    encounter_type = case.get("encounter_type", "inpatient" if is_inpatient else "outpatient")
    sheet = {
        "caseId": case["id"],
        "version": 1,
        "safety_version": 1,
        "operating_mode": resolve_order_mode(case),
        "status": "draft",
        "mode": "pathway",
        "pathway": None,
        "degradedReason": "",
        "lines": [],
        "createdAt": now(),
        "officialAt": None,
        "officialVersion": None,
        "wasOfficial": False,
        "assessment": {},
        "seq": 0,
        "homeMedsOutside": list(case["homeMeds"]),
        "is_inpatient": is_inpatient,
        "is_outpatient": not is_inpatient,
        "encounter_type": encounter_type,
        "stat_break_the_glass": bool(case.get("stat_break_the_glass", False)),
        "post_audit_tickets": [],
    }
    pw = kb.pathways().get(icd)
    if icd == "J18.9":
        sheet["assessment"]["curb65"] = curb65(case)
        if case.get("treatmentDay", 1) >= 3:
            sheet["assessment"]["stepDown"] = step_down(case)
    if case.get("orders"):
        return _from_record(sheet, case)
    if not pw:
        return _degraded(sheet, f"Kho tri thức chưa có phác đồ cho {icd} · {dx.get('title', 'chẩn đoán này')}. "
                                "AI không soạn nháp; bác sĩ tự kê, hệ thống vẫn soát an toàn từng dòng.")
    score = sheet["assessment"].get("curb65", {}).get("score")
    target = pw.get("curb65_target") or []
    if score is not None and target and not (min(target) <= score <= max(target)):
        return _degraded(sheet, f"CURB-65 = {score}, ngoài phạm vi phác đồ ({min(target)}–{max(target)}). "
                                "AI không soạn nháp; bác sĩ tự kê và cân nhắc mức chăm sóc cao hơn.")
    day = next((d for d in pw["days"] if d["day"] == case["treatmentDay"]), None)
    if not day:
        return _degraded(sheet, f"Phác đồ không có ngày điều trị {case['treatmentDay']}. Bác sĩ tự kê.")

    sheet["pathway"] = {"id": pw["pathway_id"], "title": pw["title"], "day": day["day"], "phase": day["phase"],
                        "goals": day.get("goals", []), "sources": SRC_PATHWAY}
    covered: set[str] = set()
    for o in day.get("recommended_orders", []):
        drug = o["drug_name"]
        on_it = next((m for m in case["homeMeds"] if mentions(m, drug.split()[0])), None)
        if _is_chronic(o) and not on_it:
            continue  # thuốc duy trì trong phác đồ chỉ kê tiếp khi người bệnh đang dùng
        if on_it:
            covered.add(on_it)
        src = SRC_PATHWAY + ([SRC_WARFARIN] if mentions(drug, "warfarin") else [])
        sheet["lines"].append(_line(_next_id(sheet), "drug", "ai", drug=drug, ingredient=o.get("active_ingredient", ""),
                                    dose=o.get("dosage", ""), route=o.get("route", ""), frequency=o.get("frequency", ""),
                                    duration=o.get("duration", ""), reason=o.get("reason", ""), highAlert=o.get("is_high_alert"),
                                    sources=src, dataRead=_data_read(case, drug)))
    mon = day.get("monitoring_protocol") or {}
    if labs := mon.get("scheduled_labs"):
        sheet["lines"].append(_line(_next_id(sheet), "lab", "ai", text="Xét nghiệm: " + "; ".join(labs),
                                    reason=f"Theo dõi ngày {day['day']} của phác đồ", sources=SRC_PATHWAY))
    if mon.get("vitals_frequency"):
        sheet["lines"].append(_line(_next_id(sheet), "monitor", "ai",
                                    text=f"Theo dõi sinh hiệu: {mon['vitals_frequency']}. {mon.get('physical_exam', '')}".strip(),
                                    reason="Phát hiện sớm diễn biến xấu", sources=SRC_PATHWAY,
                                    notes=[{"text": "Báo bác sĩ ngay khi: " + "; ".join(mon.get("red_flags", [])), "sources": SRC_PATHWAY}]
                                    if mon.get("red_flags") else []))
    sheet["homeMedsOutside"] = [m for m in case["homeMeds"] if m not in covered]
    recheck(sheet, case, initial=True)
    return sheet


_KIND = {"medication": "drug", "lab": "lab", "laboratory": "lab", "monitoring": "monitor", "nursing": "monitor"}


def _from_record(sheet: dict, case: dict) -> dict:
    """Ca đã có y lệnh bác sĩ trong hồ sơ: nạp đúng các dòng đó (AI không soạn thêm), vẫn soát an toàn bằng luật.
    Dòng hồ sơ ghi đã duyệt (is_verified) tính là bác sĩ viết y lệnh đã xác nhận; hai vai còn lại xác nhận trên phiếu.
    Không mang tên người kê sang phiếu."""
    sheet.update(mode="manual", degradedReason=f"Phiếu nạp {len(case['orders'])} y lệnh bác sĩ đã kê trong hồ sơ; AI không soạn nháp thêm.")
    covered: set[str] = set()
    for o in case["orders"]:
        kind = _KIND.get(str(o.get("order_type", "")).lower(), "other")
        name = o.get("item_name", "")
        ln = _line(_next_id(sheet), kind, "doctor",
                   drug=name if kind == "drug" else "", text="" if kind == "drug" else name,
                   dose=o.get("dose", "") or "", route=o.get("route", "") or "", frequency=o.get("frequency", "") or "",
                   duration=o.get("duration", "") or "", reason=o.get("instructions", "") or "",
                   dataRead=_data_read(case, name) if kind == "drug" else [])
        ln["confirm"]["doctor_order"] = RECORD_CONFIRMER if o.get("is_verified") else None
        sheet["lines"].append(ln)
        covered.update(m for m in case["homeMeds"] if name and mentions(m, name.split()[0]))
    sheet["homeMedsOutside"] = [m for m in case["homeMeds"] if m not in covered]
    recheck(sheet, case, initial=True)
    return sheet


def _degraded(sheet: dict, reason: str) -> dict:
    sheet.update(status="degraded", mode="manual", degradedReason=reason)
    return sheet


def _next_id(sheet: dict) -> str:
    sheet["seq"] += 1
    return f"L{sheet['seq']}"


# ---------------------------------------------------------------- soát lại & trạng thái
def active(sheet: dict) -> list[dict]:
    return [ln for ln in sheet["lines"] if not ln["removed"]]


def _sig(safety: dict) -> tuple:
    return safety["status"], tuple(f["title"] for f in safety["findings"])


def recheck(sheet: dict, case: dict, initial: bool = False) -> None:
    """Soát lại mọi dòng thuốc (thêm/sửa/bỏ một dòng có thể làm phát sinh tương tác ở dòng khác)."""
    live = active(sheet)
    egfr = case["labs"].get(LOINC_EGFR)
    sd = sheet["assessment"].get("stepDown")
    for ln in live:
        others = case["homeMeds"] + [o["drug"] for o in live if o is not ln and o["kind"] == "drug"]
        res = check_line(ln, others, egfr, case["allergies"])
        if ln["kind"] == "drug" and sd and not sd["met"] and ln["route"].upper() == "PO" and "kháng sinh" in ln["reason"].lower():
            res["findings"].append({"level": "warning", "kind": "step_down", "severity": "MAJOR", "title": "Chưa đủ tiêu chuẩn chuyển đường uống",
                                    "text": "; ".join(i["label"] for i in sd["items"] if not i["ok"]),
                                    "action": "Cân nhắc giữ kháng sinh tĩnh mạch", "sources": sd["sources"]})
            if res["status"] == "ok":
                res["status"] = "warning"
        if not initial and _sig(res) != _sig(ln["safety"]):
            ln["safetyChanged"] = True  # kết quả soát đổi → điều họ đã xác nhận không còn như cũ
            ln["confirm"]["doctor_drug"] = ln["confirm"]["nurse"] = None
            sheet["safety_version"] = sheet.get("safety_version", 1) + 1
        ln["safety"] = res
        if res["status"] == "blocked":
            ln["confirm"] = _unconfirmed()
    refresh(sheet)


def refresh(sheet: dict) -> None:
    live = active(sheet)
    is_opd = sheet.get("is_inpatient") is False or sheet.get("encounter_type") == "outpatient"
    stat_break = bool(sheet.get("stat_break_the_glass", False))
    mode = resolve_order_mode(sheet)

    if is_opd:
        # Thông tư 52/2017/TT-BYT: Đơn ngoại trú chỉ cần 1 chữ ký Bác sĩ khám bệnh và 0 dòng bị chặn
        ready = bool(live) and all(
            bool(ln["confirm"].get("doctor_order")) and (ln["safety"]["status"] != "blocked" or ln.get("overridden"))
            for ln in live
        )
    elif stat_break:
        # STAT Break-the-Glass: Bác sĩ + Điều dưỡng thực thi tức thì (< 300ms, Giờ vàng cấp cứu / ca đêm)
        ready = bool(live) and all(
            bool(ln["confirm"].get("doctor_order")) and bool(ln["confirm"].get("nurse")) and (ln["safety"]["status"] != "blocked" or ln.get("overridden"))
            for ln in live
        )
        if ready and not sheet.get("post_audit_tickets"):
            # Tự động đẩy vé hậu kiểm cho Dược sĩ lâm sàng sáng hôm sau
            ticket = {
                "ticket_id": f"TICKET-STAT-{sheet.get('caseId', 'CASE')}-V{sheet.get('version', 1)}",
                "encounter_id": str(sheet.get("caseId", "")),
                "patient_id": str(sheet.get("patient_id", sheet.get("caseId", ""))),
                "created_at": now(),
                "priority": "HIGH",
                "reason": (
                    f"STAT Break-the-Glass: {sheet['stat_break_reason']}"
                    if sheet.get("stat_break_reason")
                    else "STAT Break-the-Glass: Cấp cứu khẩn cấp ca đêm, thực thi trước hậu kiểm sau."
                ),
                "drugs": [ln["drug"] for ln in live if ln.get("kind") == "drug" and ln.get("drug")],
                "status": "PENDING",
            }
            sheet["post_audit_tickets"] = [ticket]
    elif mode == "two_lane":
        # Chế độ 2 Làn "Cấm Nghẽn": Bác sĩ ký (hoặc Structured Override) là y lệnh thành OFFICIAL ngay để Điều dưỡng nhận MAR 24h
        ready = bool(live) and all(
            bool(ln["confirm"].get("doctor_order")) and (ln["safety"]["status"] != "blocked" or ln.get("overridden"))
            for ln in live
        )
    else:
        # three_sign_legacy: Đủ 3 xác nhận từ 3 vai và 0 dòng bị chặn
        ready = bool(live) and all(
            all(ln["confirm"].values()) and (ln["safety"]["status"] != "blocked" or ln.get("overridden"))
            for ln in live
        )

    if ready and sheet["status"] != "official":
        sheet.update(status="official", officialAt=now(), officialVersion=sheet["version"], wasOfficial=True)
    elif not ready and sheet["status"] == "official":
        sheet.update(status="draft", officialAt=None, officialVersion=None)
    elif not ready and sheet["status"] == "degraded" and live:
        pass  # giữ nhãn Safe Mode cho tới khi chốt


def execute_stat_break_the_glass(sheet: dict, doctor_id: str, nurse_id: str, reason: str = "") -> dict:
    """Kích hoạt khẩn cấp STAT Break-the-Glass: BS + ĐD thực thi ngay (< 300ms), tự tạo vé hậu kiểm Dược."""
    sheet["stat_break_the_glass"] = True
    sheet["stat_break_reason"] = reason or "Cấp cứu khẩn cấp / Giờ vàng (STAT Hour-1 Bundle)"
    live = active(sheet)
    for ln in live:
        if ln["safety"]["status"] != "blocked":
            ln["confirm"]["doctor_order"] = doctor_id
            ln["confirm"]["nurse"] = nurse_id
    refresh(sheet)
    return sheet


def summary(sheet: dict) -> dict:
    live = active(sheet)
    is_opd = sheet.get("is_inpatient") is False or sheet.get("encounter_type") == "outpatient"
    stat_break = bool(sheet.get("stat_break_the_glass", False))
    mode = resolve_order_mode(sheet)
    if is_opd or mode == "two_lane":
        fully_confirmed = sum(
            bool(ln["confirm"].get("doctor_order")) and (ln["safety"]["status"] != "blocked" or ln.get("overridden"))
            for ln in live
        )
    elif stat_break:
        fully_confirmed = sum(
            bool(ln["confirm"].get("doctor_order")) and bool(ln["confirm"].get("nurse")) and (ln["safety"]["status"] != "blocked" or ln.get("overridden"))
            for ln in live
        )
    else:
        fully_confirmed = sum(all(ln["confirm"].values()) and (ln["safety"]["status"] != "blocked" or ln.get("overridden")) for ln in live)

    return {
        "status": sheet["status"],
        "operating_mode": mode,
        "safety_version": sheet.get("safety_version", 1),
        "lines": len(live),
        "blocked": sum(ln["safety"]["status"] == "blocked" and not ln.get("overridden") for ln in live),
        "overridden": sum(bool(ln.get("overridden")) for ln in live),
        "warnings": sum(ln["safety"]["status"] == "warning" for ln in live),
        "confirmed": {r: sum(bool(ln["confirm"][r]) for ln in live) for r in ROLES},
        "fullyConfirmed": fully_confirmed,
        "is_inpatient": sheet.get("is_inpatient", True),
        "stat_break_the_glass": stat_break,
        "post_audit_tickets_count": len(sheet.get("post_audit_tickets", [])),
    }


def override_hard_stop(
    sheet: dict,
    line_id: str,
    who: Union[Principal, str],
    reason_code: str,
    note: str = "",
) -> dict:
    """Bác sĩ ghi đè 1 chạm (Structured Override) trên dòng bị khóa an toàn (blocked)."""
    who = _coerce_principal(who)
    _need(who.role, "doctor_order")
    if reason_code not in OVERRIDE_REASON_CODES:
        raise OrderError(f"Mã lý do ghi đè không hợp lệ: {reason_code}. Phải thuộc: {', '.join(OVERRIDE_REASON_CODES)}", 400)
    ln = _get(sheet, line_id)
    if ln["safety"]["status"] != "blocked" and not ln.get("overridden"):
        raise OrderError("Chỉ có thể ghi đè (Structured Override) trên dòng bị khóa an toàn (blocked)", 400)

    ln["overridden"] = True
    ln["override_reason"] = reason_code
    ln["override_note"] = note.strip()
    ln["overridden_by"] = who.user_id
    ln["confirm"]["doctor_order"] = who.user_id

    # Đẩy vé Dược sĩ lâm sàng hậu kiểm
    ticket = {
        "ticket_id": f"TICKET-OVERRIDE-{sheet.get('caseId', 'CASE')}-{line_id}",
        "ticket_type": "DOCTOR_HARD_STOP_OVERRIDE",
        "encounter_id": str(sheet.get("caseId", "")),
        "patient_id": str(sheet.get("patient_id", sheet.get("caseId", ""))),
        "drug_name": ln.get("drug", ln.get("text", "")),
        "created_at": now(),
        "priority": "HIGH",
        "reason_code": reason_code,
        "clinical_rationale": f"Bác sĩ ghi đè chốt an toàn ({reason_code}): {note or 'Lợi ích điều trị vượt trội nguy cơ'}",
        "suggested_action": "Dược sĩ lâm sàng thẩm định lại tương tác/chống chỉ định và giám sát phản ứng bất lợi.",
        "status": "PENDING",
    }
    sheet.setdefault("post_audit_tickets", []).append(ticket)

    # Tăng safety_version khi có sự kiện can thiệp an toàn
    sheet["safety_version"] = sheet.get("safety_version", 1) + 1
    _bump(sheet)
    refresh(sheet)
    return ln


# ---------------------------------------------------------------- thao tác theo vai
def _get(sheet: dict, line_id: str) -> dict:
    ln = next((x for x in sheet["lines"] if x["id"] == line_id), None)
    if not ln:
        raise OrderError("Không có dòng y lệnh này", 404)
    if ln["removed"]:
        raise OrderError("Dòng đã bỏ, không thao tác được")
    return ln


def _need(role: str, *allowed: str) -> None:
    norm_role = normalize_role(role)
    if norm_role not in ROLES:
        raise OrderError("Vai không hợp lệ", 403)
    norm_allowed = tuple(normalize_role(a) for a in allowed)
    if norm_role not in norm_allowed:
        raise OrderError(f"{ROLE_LABEL[norm_role]} không có quyền thao tác này", 403)


def _unconfirmed() -> dict:
    return {r: None for r in ROLES}


def _record_confirmation(ln: dict, who: Principal) -> None:
    """Ghi xác nhận của người đã xác thực vào ô vai của họ; một người không giữ hai vai trên cùng dòng."""
    if any(uid == who.user_id for role, uid in ln["confirm"].items() if role != who.role):
        raise OrderError("Một người không được xác nhận cùng một dòng ở hai vai", 403)
    ln["confirm"][who.role] = who.user_id


def _bump(sheet: dict) -> None:
    sheet["version"] += 1


def _coerce_principal(who: Union[Principal, str]) -> Principal:
    if isinstance(who, Principal):
        return Principal(user_id=who.user_id, role=normalize_role(who.role))
    role = normalize_role(str(who))
    return Principal(user_id=f"u-{role}", role=role)


def edit_line(sheet: dict, case: dict, line_id: str, who: Union[Principal, str], changes: dict, reason: str) -> dict:
    who = _coerce_principal(who)
    _need(who.role, "doctor_order")
    ln = _get(sheet, line_id)
    if not reason.strip():
        raise OrderError("Cần ghi lý do sửa")
    diff = {k: {"from": ln[k], "to": str(v).strip()} for k, v in changes.items() if k in EDITABLE and str(v).strip() != ln[k]}
    if not diff:
        raise OrderError("Không có thay đổi")
    if ln["kind"] == "drug" and "drug" in diff and not diff["drug"]["to"]:
        raise OrderError("Tên thuốc không được để trống")
    for k, d in diff.items():
        ln[k] = d["to"]
    ln["rev"] += 1
    ln["history"].append({"rev": ln["rev"], "at": now(), "reason": reason.strip(), "changes": diff})
    ln.update(edited=True, safetyChanged=False)
    ln["confirm"] = _unconfirmed()
    _record_confirmation(ln, who)
    if "drug" in diff:
        ln["dataRead"] = _data_read(case, ln["drug"])
    sheet["safety_version"] = sheet.get("safety_version", 1) + 1
    _bump(sheet)
    recheck(sheet, case)
    ln["safetyChanged"] = False  # nhãn "Bác sĩ đã sửa" đã đủ báo cho hai vai kia
    if ln["safety"]["status"] != "blocked":
        _record_confirmation(ln, who)
    refresh(sheet)
    return ln


def add_line(sheet: dict, case: dict, who: Union[Principal, str], fields: dict, origin: str = "doctor") -> dict:
    who = _coerce_principal(who)
    _need(who.role, "doctor_order")
    kind = fields.get("kind") if fields.get("kind") in ("drug", "lab", "monitor", "other") else "drug"
    if kind == "drug" and not str(fields.get("drug", "")).strip():
        raise OrderError("Cần tên thuốc")
    if kind != "drug" and not str(fields.get("text", "")).strip():
        raise OrderError("Cần nội dung y lệnh")
    clean = {k: str(fields.get(k, "")).strip() for k in EDITABLE}
    ln = _line(_next_id(sheet), kind, origin, **clean, dataRead=_data_read(case, clean["drug"]) if kind == "drug" else [])
    _record_confirmation(ln, who)  # bác sĩ tự kê = bác sĩ đã xác nhận
    sheet["lines"].append(ln)
    sheet["safety_version"] = sheet.get("safety_version", 1) + 1
    _bump(sheet)
    recheck(sheet, case)
    ln["safetyChanged"] = False
    return ln


def remove_line(sheet: dict, case: dict, line_id: str, who: Union[Principal, str], reason: str) -> dict:
    who = _coerce_principal(who)
    _need(who.role, "doctor_order")
    ln = _get(sheet, line_id)
    if not reason.strip():
        raise OrderError("Cần ghi lý do bỏ dòng")
    ln.update(removed=True, removeReason=reason.strip())
    sheet["safety_version"] = sheet.get("safety_version", 1) + 1
    _bump(sheet)
    recheck(sheet, case)
    return ln


def confirm(sheet: dict, line_id: str, who: Union[Principal, str], value: bool = True) -> dict:
    who = _coerce_principal(who)
    _need(who.role, *ROLES)
    ln = _get(sheet, line_id)
    if value and ln["safety"]["status"] == "blocked":
        raise OrderError("Dòng bị chặn bởi luật an toàn: bác sĩ phải sửa hoặc bỏ dòng, không xác nhận được")
    if value:
        _record_confirmation(ln, who)
    else:
        ln["confirm"][who.role] = None
    if value and all(ln["confirm"].values()):
        ln["safetyChanged"] = False
    _bump(sheet)
    refresh(sheet)
    return ln


def comment(sheet: dict, line_id: str, who: Union[Principal, str], text: str) -> dict:
    who = _coerce_principal(who)
    _need(who.role, "doctor_drug", "nurse")
    ln = _get(sheet, line_id)
    if not text.strip():
        raise OrderError("Góp ý trống")
    if ln["safety"]["status"] == "blocked":
        raise OrderError("Dòng bị chặn: góp ý không thay cho việc bác sĩ sửa dòng")
    _record_confirmation(ln, who)  # gửi góp ý đồng thời là xác nhận (PRD mục 5)
    n = sum(c["role"] == who.role for c in ln["comments"]) + 1
    ln["comments"].append({"role": who.role, "text": text.strip()[:1000], "rev": ln["rev"], "n": n, "at": now()})
    _bump(sheet)
    refresh(sheet)
    return ln


# ---------------------------------------------------------------- xuất
def to_fhir(sheet: dict, case: dict) -> dict:
    """Bundle FHIR R4 (collection). status=draft: CarePulse không ghi vào hệ thống bệnh viện (ngoài phạm vi PRD)."""
    if sheet["status"] != "official":
        raise OrderError("Chỉ xuất được khi y lệnh đã chính thức (mọi dòng đủ ba xác nhận)")
    pid, enc = f"Patient/{case['id']}", f"Encounter/{case['id']}-enc"
    tag = [{"system": "urn:carepulse:tag", "code": "demo", "display": "Dữ liệu minh họa · không dùng cho người bệnh thật"}]
    entries: list[dict] = [
        {"resource": {"resourceType": "Patient", "id": case["id"], "meta": {"tag": tag},
                      "gender": {"nam": "male", "nữ": "female"}.get(case["sex"], "unknown")}},
        {"resource": {"resourceType": "Encounter", "id": f"{case['id']}-enc", "status": "in-progress", "meta": {"tag": tag},
                      "class": {"system": "http://terminology.hl7.org/CodeSystem/v3-ActCode", "code": "IMP", "display": "inpatient encounter"},
                      "subject": {"reference": pid},
                      "reasonCode": [{"coding": [{"system": "http://hl7.org/fhir/sid/icd-10", "code": d["icd10"],
                                                  "display": kb.icd10().get(d["icd10"], {}).get("title", "")}]} for d in case["diagnoses"]]}},
    ]
    refs = []
    for ln in active(sheet):
        rid = f"{case['id']}-{ln['id']}-r{ln['rev']}"
        notes = [{"text": f"Lý do: {ln['reason']}"}] if ln["reason"] else []
        if ln["sources"]:
            notes.append({"text": "Nguồn: " + ", ".join(ln["sources"])})
        if ln["kind"] == "drug":
            res = {"resourceType": "MedicationRequest", "id": rid, "status": "draft", "intent": "order", "meta": {"tag": tag},
                   "medicationCodeableConcept": {"text": ln["drug"]}, "subject": {"reference": pid}, "encounter": {"reference": enc},
                   "dosageInstruction": [{"text": " · ".join(x for x in (ln["dose"], ln["route"], ln["frequency"], ln["duration"]) if x),
                                          "route": {"text": ln["route"]}, "doseAndRate": [{"doseQuantity": {"unit": ln["dose"]}}] if ln["dose"] else []}],
                   "note": notes}
        else:
            res = {"resourceType": "ServiceRequest", "id": rid, "status": "draft", "intent": "order", "meta": {"tag": tag},
                   "category": [{"text": {"lab": "Xét nghiệm", "monitor": "Theo dõi"}.get(ln["kind"], "Khác")}],
                   "code": {"text": ln["text"]}, "subject": {"reference": pid}, "encounter": {"reference": enc}, "note": notes}
        refs.append({"reference": f"{res['resourceType']}/{rid}"})
        entries.append({"resource": res})
    entries.append({"resource": {
        "resourceType": "Provenance", "id": f"{case['id']}-orders-v{sheet['version']}", "recorded": sheet["officialAt"] or now(),
        "target": refs, "meta": {"tag": tag},
        "agent": [{"type": {"text": ROLE_LABEL[r]}, "who": {"display": ROLE_LABEL[r]}} for r in ROLES],
        "reason": [{"text": "Mọi dòng đủ ba xác nhận trong CarePulse; chưa ghi vào hệ thống bệnh viện"}],
    }})
    return {"resourceType": "Bundle", "type": "collection", "timestamp": now(), "meta": {"tag": tag}, "entry": entries}
