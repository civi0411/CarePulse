"""Soát an toàn từng dòng y lệnh bằng luật cố định (PRD F5). Không dùng mô hình ngôn ngữ.

Đọc bảng tương tác, chỉnh liều theo eGFR, phả hệ dị ứng, danh mục thuốc nguy cơ cao và thuốc dễ nhầm
trong knowledge/pharmacist/. Mức CRITICAL → chặn (Bất biến 1): dòng bị chặn không ai xác nhận được,
bác sĩ phải sửa hoặc bỏ dòng.
"""
from core.clinical_domains.nursing.assistant.textnorm import fold
from core.infrastructure.kg.drug_normalizer import drug_normalizer

from . import knowledge as kb

SRC_DDI = "src-vn-duoc-thu-2022"
SRC_DDI_WARFARIN = "src-drug-ddi-warfarin"
SRC_RENAL = ["src-kdigo-ckd-2024", "src-vn-duoc-thu-2022"]
SRC_ALLERGY = ["src-vn-duoc-thu-2022"]
SRC_HIGH_ALERT = ["src-ismp-highalert-2024"]


def _key(name: str) -> str:
    # "ceftriaxone" và cách viết Việt "ceftriaxon" phải khớp nhau; "_" trong khóa YAML = khoảng trắng
    return fold(name.replace("_", " ")).rstrip("e")


def mentions(text: str, drug: str) -> bool:
    k = _key(drug)
    if not k:
        return False
    if f" {k}" in f" {fold(text)}":
        return True
    # Chuẩn hóa biệt dược sang hoạt chất chuẩn nếu có
    norm = drug_normalizer.normalize(text)
    if norm.get("is_brand_mapped") and norm.get("generic_name"):
        if f" {k}" in f" {fold(norm['generic_name'])}":
            return True
    return False


def _drug_class(name: str) -> str | None:
    classes, _ = kb.allergy_taxonomy()
    for drug, cls in classes.items():
        if mentions(name, drug):
            return cls
    return None


def _allergy_class(allergy: str) -> str | None:
    classes, _ = kb.allergy_taxonomy()
    if cls := _drug_class(allergy):
        return cls
    folded = fold(allergy)
    return next((c for c in set(classes.values()) if c in folded), None)


def check_line(line: dict, others: list[str], egfr: float | None, allergies: list[str]) -> dict:
    """Soát một dòng thuốc với: thuốc đang dùng + các dòng thuốc khác trên phiếu, eGFR, dị ứng."""
    if line.get("kind") != "drug":
        return {"status": "ok", "findings": [], "nurseNotes": []}
    name = line.get("drug") or ""
    findings: list[dict] = []
    notes: list[dict] = []

    # 1. Tương tác thuốc
    seen: set[tuple[str, str]] = set()
    for it in kb.interactions():
        for a, b in ((it["drug_a"], it["drug_b"]), (it["drug_b"], it["drug_a"])):
            if not mentions(name, a):
                continue
            hit = next((o for o in others if mentions(o, b)), None)
            pair = tuple(sorted((a, b)))
            if not hit or pair in seen:
                continue
            seen.add(pair)
            sev = it.get("severity", "MODERATE")
            findings.append({
                "level": "block" if sev == "CRITICAL" else "warning" if sev == "MAJOR" else "info",
                "kind": "ddi", "severity": sev,
                "title": f"Tương tác với {hit}",
                "text": f"{it.get('mechanism', '')} {it.get('clinical_effect', '')}".strip(),
                "action": it.get("management_advice", ""),
                "sources": [SRC_DDI_WARFARIN] if "warfarin" in pair else [SRC_DDI],
            })

    # 2. Chỉnh liều theo chức năng thận
    if egfr is not None:
        for r in kb.renal_rules():
            if r.get("metric") == "egfr" and mentions(name, r["drug"]) and egfr < float(r["threshold"]):
                findings.append({
                    "level": "warning", "kind": "renal", "severity": "MAJOR",
                    "title": f"eGFR {egfr:g} < {float(r['threshold']):g} {r.get('unit', '')}".strip(),
                    "text": r.get("clinical_note", ""),
                    "action": f"{r.get('action', '')}. Liều gợi ý: {r.get('new_dose', '')}".strip(". "),
                    "sources": SRC_RENAL,
                })

    # 3. Dị ứng: trùng hoạt chất, trùng nhóm, dị ứng chéo
    _, cross = kb.allergy_taxonomy()
    line_cls = _drug_class(name)
    for allergy in allergies:
        if mentions(name, allergy):
            findings.append({"level": "block", "kind": "allergy", "severity": "CRITICAL", "title": f"Trùng tiền sử dị ứng {allergy}",
                             "text": "Hoạt chất trùng với dị ứng đã ghi nhận.", "action": "Chống chỉ định. Đổi thuốc khác nhóm.",
                             "sources": SRC_ALLERGY})
            continue
        a_cls = _allergy_class(allergy)
        rule = next((c for c in cross if c["source_class"] == a_cls and c["target_class"] == line_cls), None) if a_cls and line_cls else None
        if not rule:
            continue
        block = rule.get("severity") == "CRITICAL"
        findings.append({
            "level": "block" if block else "warning", "kind": "allergy", "severity": rule.get("severity"),
            "title": f"{'Trùng nhóm' if block else 'Dị ứng chéo'} với tiền sử dị ứng {allergy} (~{rule.get('risk_percentage', 0) * 100:g}%)",
            "text": rule.get("clinical_note", ""), "action": rule.get("advice", ""), "sources": SRC_ALLERGY,
        })
        if not block:
            notes.append({"text": f"Theo dõi sát dấu hiệu dị ứng (nổi mẩn, khó thở, tụt huyết áp) trong lần dùng đầu tiên: {rule.get('advice', '')}",
                          "sources": SRC_ALLERGY})

    # 4. Thuốc nguy cơ cao, thuốc dễ nhầm: ghi chú thực hiện cho điều dưỡng
    for row in kb.high_alert():
        if mentions(name, row["hoat_chat"]):
            findings.append({"level": "info", "kind": "high_alert", "severity": "INFO", "title": f"Thuốc nguy cơ cao ({row['nhom']})",
                             "text": row.get("ly_do_nguy_co_cao", ""), "action": row.get("luu_y_dieu_duong", ""), "sources": SRC_HIGH_ALERT})
            notes.append({"text": f"Thuốc nguy cơ cao: {row.get('luu_y_dieu_duong', '')}", "sources": SRC_HIGH_ALERT})
            break
    for row in kb.look_alike():
        for a, b in ((row["ten_a"], row["ten_b"]), (row["ten_b"], row["ten_a"])):
            if mentions(name, a):
                notes.append({"text": f"Dễ nhầm với {b}: {row.get('luu_y', '')}", "sources": SRC_HIGH_ALERT})

    status = "blocked" if any(f["level"] == "block" for f in findings) else "warning" if any(f["level"] == "warning" for f in findings) else "ok"
    return {"status": status, "findings": findings, "nurseNotes": notes}
