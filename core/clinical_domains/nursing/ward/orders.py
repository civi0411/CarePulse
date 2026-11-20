"""Phiếu y lệnh theo người bệnh: AI soạn nháp từ phác đồ → ba vai duyệt từng dòng → chính thức → xuất.

Quy tắc (PRD CP04 mục 5, đã chốt):
- Chỉ "Bác sĩ · viết y lệnh" sửa / thêm / bỏ dòng. Sửa dòng → xác nhận của hai vai kia trên dòng đó bị đặt lại,
  bác sĩ tự xác nhận, dòng gắn nhãn "Bác sĩ đã sửa" kèm lý do.
- "Bác sĩ · kiểm định thuốc" và "Điều dưỡng" chỉ góp ý; gửi góp ý đồng thời là xác nhận. Mỗi góp ý là một phiên bản.
- Y lệnh chính thức khi mọi dòng còn hiệu lực có đủ ba xác nhận và không dòng nào bị chặn.
- Ba xác nhận phải của ba người khác nhau: mỗi ô xác nhận lưu mã người dùng đã xác thực, một người không giữ hai ô trên cùng dòng.
- Không có tự động duyệt (Bất biến 2). Dòng bị chặn bởi luật an toàn không ai xác nhận được (Bất biến 1).
- Không có phác đồ / ngoài phạm vi phác đồ → AI không soạn (Safe Mode, Bất biến 7); bác sĩ tự kê, vẫn soát an toàn.

"AI soạn" ở đây là luật đọc phác đồ trong knowledge/doctor/, không có mô hình ngôn ngữ.
"""
from datetime import UTC, datetime

from core.clinical_domains.doctor.scoring import calculate_curb65
from core.domain.ports import Principal

from . import knowledge as kb
from .safety import check_line, mentions

ROLES = ("doctor_order", "doctor_drug", "nurse")
ROLE_LABEL = {"doctor_order": "Bác sĩ · viết y lệnh", "doctor_drug": "Bác sĩ · kiểm định thuốc", "nurse": "Điều dưỡng"}
SRC_PATHWAY = ["src-by-cap-2020", "src-idsa-cap-2019"]
SRC_WARFARIN = "src-vn-warfarin-guide"
RECORD_CONFIRMER = "emr-record"  # ô xác nhận của dòng hồ sơ đã duyệt: không mang tên người kê
EDITABLE = ("drug", "dose", "route", "frequency", "duration", "text", "reason")
LOINC_UREA, LOINC_CRP, LOINC_EGFR, LOINC_INR = "3094-0", "1988-5", "33914-3", "6301-6"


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
    """Tiêu chuẩn chuyển kháng sinh tĩnh mạch sang uống (QĐ 4815, step_down_criteria)."""
    v, labs, prev = case["vitals"], case["labs"], case.get("previousLabs") or {}
    crp, crp0 = labs.get(LOINC_CRP), prev.get(LOINC_CRP)
    items = [
        ("Nhiệt độ ≤ 37,8 °C", v["temp"] <= 37.8),
        ("Mạch < 100 lần/phút, HA tâm thu ≥ 90 mmHg", v["hr"] < 100 and v["sbp"] >= 90),
        ("Nhịp thở ≤ 24 lần/phút, SpO₂ ≥ 90%", v["rr"] <= 24 and v["spo2"] >= 90),
        ("CRP giảm ≥ 50% so với lúc vào viện", bool(crp is not None and crp0 and crp <= crp0 * 0.5)),
    ]
    return {"met": all(ok for _, ok in items), "items": [{"label": lbl, "ok": ok} for lbl, ok in items], "sources": ["src-by-cap-2020"]}


def _primary(case: dict) -> str:
    return next((d["icd10"] for d in case["diagnoses"] if d.get("primary")), case["diagnoses"][0]["icd10"])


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
    }


def build_draft(case: dict) -> dict:
    icd = _primary(case)
    dx = kb.icd10().get(icd, {})
    sheet = {"caseId": case["id"], "version": 1, "status": "draft", "mode": "pathway", "pathway": None, "degradedReason": "",
             "lines": [], "createdAt": now(), "officialAt": None, "officialVersion": None,
             "wasOfficial": False, "assessment": {}, "seq": 0, "homeMedsOutside": list(case["homeMeds"])}
    pw = kb.pathways().get(icd)
    if icd == "J18.9":
        sheet["assessment"]["curb65"] = curb65(case)
        if case["treatmentDay"] >= 3:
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
        ln["safety"] = res
        if res["status"] == "blocked":
            ln["confirm"] = _unconfirmed()
    refresh(sheet)


def refresh(sheet: dict) -> None:
    live = active(sheet)
    ready = bool(live) and all(all(ln["confirm"].values()) and ln["safety"]["status"] != "blocked" for ln in live)
    if ready and sheet["status"] != "official":
        sheet.update(status="official", officialAt=now(), officialVersion=sheet["version"], wasOfficial=True)
    elif not ready and sheet["status"] == "official":
        sheet.update(status="draft", officialAt=None, officialVersion=None)
    elif not ready and sheet["status"] == "degraded" and live:
        pass  # giữ nhãn Safe Mode cho tới khi chốt


def summary(sheet: dict) -> dict:
    live = active(sheet)
    return {
        "status": sheet["status"], "lines": len(live),
        "blocked": sum(ln["safety"]["status"] == "blocked" for ln in live),
        "warnings": sum(ln["safety"]["status"] == "warning" for ln in live),
        "confirmed": {r: sum(bool(ln["confirm"][r]) for ln in live) for r in ROLES},
        "fullyConfirmed": sum(all(ln["confirm"].values()) for ln in live),
    }


# ---------------------------------------------------------------- thao tác theo vai
def _get(sheet: dict, line_id: str) -> dict:
    ln = next((x for x in sheet["lines"] if x["id"] == line_id), None)
    if not ln:
        raise OrderError("Không có dòng y lệnh này", 404)
    if ln["removed"]:
        raise OrderError("Dòng đã bỏ, không thao tác được")
    return ln


def _need(role: str, *allowed: str) -> None:
    if role not in ROLES:
        raise OrderError("Vai không hợp lệ", 403)
    if role not in allowed:
        raise OrderError(f"{ROLE_LABEL[role]} không có quyền thao tác này", 403)


def _unconfirmed() -> dict:
    return {r: None for r in ROLES}


def _record_confirmation(ln: dict, who: Principal) -> None:
    """Ghi xác nhận của người đã xác thực vào ô vai của họ; một người không giữ hai vai trên cùng dòng."""
    if any(uid == who.user_id for role, uid in ln["confirm"].items() if role != who.role):
        raise OrderError("Một người không được xác nhận cùng một dòng ở hai vai", 403)
    ln["confirm"][who.role] = who.user_id


def _bump(sheet: dict) -> None:
    sheet["version"] += 1


def edit_line(sheet: dict, case: dict, line_id: str, who: Principal, changes: dict, reason: str) -> dict:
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
    _bump(sheet)
    recheck(sheet, case)
    ln["safetyChanged"] = False  # nhãn "Bác sĩ đã sửa" đã đủ báo cho hai vai kia
    if ln["safety"]["status"] != "blocked":
        _record_confirmation(ln, who)
    refresh(sheet)
    return ln


def add_line(sheet: dict, case: dict, who: Principal, fields: dict, origin: str = "doctor") -> dict:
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
    _bump(sheet)
    recheck(sheet, case)
    ln["safetyChanged"] = False
    return ln


def remove_line(sheet: dict, case: dict, line_id: str, who: Principal, reason: str) -> dict:
    _need(who.role, "doctor_order")
    ln = _get(sheet, line_id)
    if not reason.strip():
        raise OrderError("Cần ghi lý do bỏ dòng")
    ln.update(removed=True, removeReason=reason.strip())
    _bump(sheet)
    recheck(sheet, case)
    return ln


def confirm(sheet: dict, line_id: str, who: Principal, value: bool = True) -> dict:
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


def comment(sheet: dict, line_id: str, who: Principal, text: str) -> dict:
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
