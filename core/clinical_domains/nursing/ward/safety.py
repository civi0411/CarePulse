"""Soát an toàn từng dòng y lệnh bằng luật cố định (PRD F5). Không dùng mô hình ngôn ngữ.

Single Source of Truth v4.1: Ủy quyền toàn bộ kiểm tra DDI, chỉnh liều thận eGFR,
tương kỵ đường truyền IV và dị ứng chuỗi nhánh R1 cho DeterministicSafetyGrid
(`core/clinical_domains/pharmacy/safety_grid.py`), bổ sung ghi chú thực hiện thuốc
nguy cơ cao / LASA cho điều dưỡng.
"""
from core.clinical_domains.nursing.assistant.textnorm import fold
from core.domain.ports import get_drug_safety_checker
from core.infrastructure.kg.drug_normalizer import drug_normalizer

from . import knowledge as kb

SRC_DDI = "src-vn-duoc-thu-2022"
SRC_DDI_WARFARIN = "src-drug-ddi-warfarin"
SRC_RENAL = ["src-kdigo-ckd-2024", "src-vn-duoc-thu-2022"]
SRC_ALLERGY = ["src-vn-duoc-thu-2022"]
SRC_HIGH_ALERT = ["src-ismp-highalert-2024"]


def _key(name: str) -> str:
    return fold(name.replace("_", " ")).rstrip("e")


def mentions(text: str, drug: str) -> bool:
    k = _key(drug)
    if not k:
        return False
    if f" {k}" in f" {fold(text)}":
        return True
    norm = drug_normalizer.normalize(text)
    if (norm.get("is_mapped") or norm.get("is_brand_mapped")) and norm.get("generic_name"):
        if f" {k}" in f" {fold(norm['generic_name'])}":
            return True
    return False


def _canonical_drug_name(name: str) -> str:
    """Chuẩn hóa biệt dược / cách viết tiếng Việt sang hoạt chất quốc tế trước khi gọi safety_grid."""
    norm = drug_normalizer.normalize(name)
    if (norm.get("is_mapped") or norm.get("is_brand_mapped")) and norm.get("generic_name"):
        return str(norm["generic_name"])
    return name


def check_line(line: dict, others: list[str], egfr: float | None, allergies: list[str]) -> dict:
    """Soát một dòng thuốc qua DeterministicSafetyGrid (nguồn sự thật duy nhất) + ghi chú điều dưỡng."""
    if line.get("kind") != "drug":
        return {"status": "ok", "findings": [], "nurseNotes": []}
    name = line.get("drug") or ""
    canonical_name = _canonical_drug_name(name)
    canonical_others = [_canonical_drug_name(o) for o in others]

    findings: list[dict] = []
    notes: list[dict] = []

    # 1. Gọi Single Source of Truth: DeterministicSafetyGrid qua Domain Port
    grid = get_drug_safety_checker()
    grid_res = grid.check_drug_safety(
        proposed_drug=canonical_name,
        active_meds=canonical_others,
        egfr=egfr,
    ) if grid is not None else {}
    for hb in grid_res.get("hard_blocks", []):
        pair = hb.get("drug_pair", [])
        other_hit = pair[1] if len(pair) > 1 else ""
        src = [SRC_DDI_WARFARIN] if any("warfarin" in str(x).lower() for x in pair) else [hb.get("source_id") or SRC_DDI]
        findings.append({
            "level": "block",
            "kind": "iv" if "IV_" in hb.get("type", "") else "ddi",
            "severity": "CRITICAL",
            "title": f"Tương tác / Chống chỉ định với {other_hit}" if other_hit else hb.get("type", "CRITICAL"),
            "text": hb.get("mechanism", ""),
            "action": hb.get("management", ""),
            "sources": src,
        })

    for w in grid_res.get("warnings", []):
        w_type = w.get("type", "")
        if w_type == "RENAL_ADJUSTMENT_REQUIRED":
            findings.append({
                "level": "warning",
                "kind": "renal",
                "severity": "MAJOR",
                "title": f"eGFR {egfr:g} < {float(w.get('threshold', 50)):g} ml/phút" if egfr is not None else "Cần chỉnh liều thận",
                "text": w.get("action", ""),
                "action": f"{w.get('action', '')}. Liều gợi ý: {w.get('recommended_dose', '')}".strip(". "),
                "sources": SRC_RENAL,
            })
        elif "IV_" in w_type:
            pair = w.get("drug_pair", [])
            findings.append({
                "level": "warning",
                "kind": "iv",
                "severity": w.get("severity", "MAJOR"),
                "title": f"Tương kỵ đường truyền IV với {pair[1] if len(pair) > 1 else ''}".strip(),
                "text": w.get("mechanism", ""),
                "action": w.get("action", ""),
                "sources": [w.get("source_id") or SRC_DDI],
            })
            if w.get("action"):
                notes.append({"text": f"Tương kỵ đường truyền IV: {w['action']}", "sources": [w.get("source_id") or SRC_DDI]})
        else:
            pair = w.get("drug_pair", [])
            other_hit = pair[1] if len(pair) > 1 else ""
            sev = w.get("severity", "MODERATE")
            src = [SRC_DDI_WARFARIN] if any("warfarin" in str(x).lower() for x in pair) else [w.get("source_id") or SRC_DDI]
            findings.append({
                "level": "warning" if sev in ("MAJOR", "CRITICAL") else "info",
                "kind": "ddi",
                "severity": sev,
                "title": f"Tương tác với {other_hit}" if other_hit else "Cảnh báo tương tác thuốc",
                "text": w.get("mechanism", ""),
                "action": w.get("management", ""),
                "sources": src,
            })

    # 2. Dị ứng & Chuỗi nhánh R1 qua DeterministicSafetyGrid
    allergy_res = grid.check_allergy(drug=canonical_name, allergies=allergies) if grid is not None else {}
    for b in allergy_res.get("blocks", []):
        findings.append({
            "level": "block",
            "kind": "allergy",
            "severity": "CRITICAL",
            "title": f"Trùng tiền sử dị ứng / R1 với {b.get('allergy', '')}",
            "text": b.get("message", "Chống chỉ định do tiền sử dị ứng."),
            "action": "Chống chỉ định. Đổi thuốc khác nhóm/khác chuỗi nhánh R1.",
            "sources": SRC_ALLERGY,
        })
    for w in allergy_res.get("warnings", []):
        pct = float(w.get("risk_percentage", 0.02)) * 100
        sev = w.get("severity", "WARNING")
        findings.append({
            "level": "info" if sev == "INFO" else "warning",
            "kind": "allergy",
            "severity": sev,
            "title": f"Dị ứng chéo với {w.get('allergy', '')} (~{pct:g}%)",
            "text": w.get("message", ""),
            "action": w.get("nursing_task", ""),
            "sources": SRC_ALLERGY,
        })
        notes.append({
            "text": f"Theo dõi sát dấu hiệu dị ứng (nổi mẩn, khó thở, tụt huyết áp) trong lần dùng đầu tiên: {w.get('nursing_task', '')}",
            "sources": SRC_ALLERGY,
        })

    # 3. Thuốc nguy cơ cao (High-Alert), thuốc dễ nhầm (LASA): ghi chú thực hiện cho điều dưỡng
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
