"""Giai đoạn 2: kế hoạch điều dưỡng từ y lệnh chính thức (PRD F6, F7).

- Chỉ mở khi phiếu y lệnh đã chính thức. Y lệnh đổi sau khi chốt → kế hoạch khóa lại.
- AI chỉ đề xuất danh sách đầu mục NANDA-I · NOC · NIC (thư viện CP03 M2); điều dưỡng chọn và viết thêm.
- Đầu mục cần chỉ định y khoa (thuốc, truyền dịch, chế độ ăn, xét nghiệm...) là ORDER_REQUIRED (Bất biến 6):
  không nằm trong kế hoạch mà chuyển thành đề nghị gửi bác sĩ theo luồng y lệnh.
"""
import re
from functools import lru_cache
from pathlib import Path

import yaml

from core.clinical_domains.nursing.assistant.careplan import suggest
from core.clinical_domains.nursing.assistant.knowledge import cached_library
from core.clinical_domains.nursing.assistant.textnorm import fold

from .orders import active
from .safety import mentions


AUTHORITY_RULES = Path(__file__).resolve().parents[4] / "knowledge" / "nurse" / "protocols" / "authority_rules.yaml"
SRC_NNN = ["src-nanda-i-2023", "src-nic-noc-7th"]


@lru_cache(maxsize=1)
def order_required_rules() -> tuple[tuple[str, re.Pattern], ...]:
    """Từ khóa nhận ra đầu mục cần y lệnh bác sĩ (ORDER_REQUIRED, Bất biến 6), chỉ lấy từ authority_rules.yaml.

    Tệp thiếu, YAML hỏng, mục thiếu label/pattern, regex sai hoặc danh sách rỗng → RuntimeError: không phân định
    thẩm quyền bằng bộ luật nào khác.
    """
    try:
        data = yaml.safe_load(AUTHORITY_RULES.read_text(encoding="utf-8"))
        rules = tuple((str(it["label"]), re.compile(str(it["pattern"]))) for it in data["order_required_patterns"])
    except (OSError, yaml.YAMLError, KeyError, TypeError, re.error) as e:
        raise RuntimeError(f"Không nạp được luật thẩm quyền {AUTHORITY_RULES} ({type(e).__name__}: {e})") from e
    if not rules:
        raise RuntimeError(f"{AUTHORITY_RULES}: order_required_patterns rỗng")
    return rules


def authority(text: str) -> dict:
    t = fold(text)
    hits = [label for label, rx in order_required_rules() if rx.search(t)]
    return {"authority": "ORDER_REQUIRED" if hits else "AUTONOMOUS", "matched": hits}


def _describe(case: dict, sheet: dict) -> str:
    """Mô tả nội bộ để tái dùng bộ trích dữ kiện của Module 2. Không lưu, không ghi nhật ký."""
    v = case["vitals"]
    n = case.get("nursing") or {}
    meds = case["homeMeds"] + [ln["drug"] for ln in active(sheet) if ln["kind"] == "drug"]
    parts = [f"{case['sex']} {case['age']} tuổi", n.get("notes", ""), f"spo2 {v['spo2']}", f"nhiệt độ {v['temp']}"]
    if n.get("braden") is not None:
        parts.append(f"braden {n['braden']}")
    if n.get("morse") is not None:
        parts.append(f"morse {n['morse']}")
    if any(mentions(m, d) for m in meds for d in ("warfarin", "heparin", "enoxaparin", "clopidogrel", "aspirin")):
        parts.append("đang dùng thuốc chống đông")
    icds = {d["icd10"] for d in case["diagnoses"]}
    if any(c.startswith("J44") for c in icds):
        parts.append("copd đợt cấp")
    if any(c.startswith("I50") for c in icds):
        parts.append("suy tim")
    return ", ".join(p for p in parts if p)


def suggestions(case: dict, sheet: dict) -> dict:
    res = suggest(_describe(case, sheet))  # thứ tự chẩn đoán = thứ tự xếp hạng của Hybrid RAG
    follow = []
    for ln in active(sheet):
        label = ln["drug"] or ln["text"]
        for note in ln["safety"]["nurseNotes"] + ln["notes"]:
            follow.append({"lineId": ln["id"], "order": label, "text": note["text"], "sources": note["sources"]})
    return {"facts": res["facts"], "diagnoses": res["diagnoses"], "contexts": res["contexts"], "fromOrders": follow, "sources": SRC_NNN}


def build_plan(payload: dict) -> tuple[dict, list[str]]:
    """Kiểm tra kế hoạch điều dưỡng gửi lên. Trả (kế hoạch, các đầu mục bị chuyển thành đề nghị gửi bác sĩ)."""
    lib = {d["id"]: d for d in cached_library()}
    moved: list[str] = []
    items = []
    for it in payload.get("diagnoses", [])[:12]:
        d = lib.get(it.get("id"))
        if not d:
            continue  # chỉ nhận chẩn đoán có trong thư viện (không tự sinh mã NANDA-I)
        noc_ok = {n["code"]: n for n in d["noc"]}
        noc = [{"code": n["code"], "name": noc_ok[n["code"]]["name"], "target": max(1, min(5, int(n.get("target", 3)))),
                "time": str(n.get("time", ""))[:40]} for n in it.get("noc", []) if n.get("code") in noc_ok]
        nic_ok = {n["code"]: n for n in d["nic"]}
        nic = []
        for n in it.get("nic", []):
            base = nic_ok.get(n.get("code"))
            if not base:
                continue
            acts = []
            for a in n.get("acts", [])[:40]:
                a = str(a).strip()[:300]
                if not a:
                    continue
                if a not in base["activities"] and authority(a)["authority"] == "ORDER_REQUIRED":
                    moved.append(a)  # hoạt động tự viết cần y lệnh → đề nghị bác sĩ
                    continue
                acts.append({"text": a, "custom": a not in base["activities"]})
            nic.append({"code": base["code"], "name": base["name"], "acts": acts})
        items.append({"id": d["id"], "code": d["code"], "name": d["name"], "nameEn": d["nameEn"], "evidence": str(it.get("evidence", ""))[:200],
                      "noc": noc, "nic": nic})
    custom = []
    for c in payload.get("custom", [])[:20]:
        c = str(c).strip()[:300]
        if not c:
            continue
        if authority(c)["authority"] == "ORDER_REQUIRED":
            moved.append(c)
        else:
            custom.append(c)
    return {"diagnoses": items, "custom": custom, "reviewed": bool(payload.get("reviewed"))}, moved
