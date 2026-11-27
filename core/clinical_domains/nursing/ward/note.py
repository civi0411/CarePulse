"""Nháp một dòng PHIẾU CHĂM SÓC theo bố cục MS: 09/BV-01 (knowledge/nurse/care_plans/mau_phieu_cham_soc_gia.md).

Hai cột chính: "Theo dõi diễn biến" (dựng từ hồ sơ ca) và "Thực hiện y lệnh/ chăm sóc" (từ y lệnh chính thức,
ghi chú thực hiện của từng dòng, hoạt động NIC trong kế hoạch đã lưu). Chỉ ghi điều có trong dữ liệu, không suy diễn;
điều dưỡng rà soát, sửa và ký trước khi ghi vào hồ sơ. Không có trường định danh.
"""
from datetime import datetime, timedelta, timezone

from .cases import VITALS
from .orders import active

VN_TZ = timezone(timedelta(hours=7))  # Windows không kèm tzdata: dùng múi giờ cố định UTC+7
FORM = {
    "title": "PHIẾU THEO DÕI VÀ CHĂM SÓC",
    "code": "TT 32/2023/TT-BYT (Mẫu 37/BV2 – 38/BV2 · MS: 09/BV-01)",
    "circular_32_form": "Mẫu 37/BV2 (Cấp 1) / Mẫu 38/BV2 (Cấp 2)",
    "circular": "Thông tư 32/2023/TT-BYT",
    "writer": "Điều dưỡng ghi",
    "template": "data/nurse/templates/phieu_09bv01_template.md",
}



def _num(v: float) -> str:
    return f"{v:g}".replace(".", ",")


def care_note(case: dict, sheet: dict, plan: dict | None, now: datetime | None = None) -> dict:
    t = now or datetime.now(VN_TZ)
    v = case["vitals"]
    n = case.get("nursing") or {}
    bad = [x["label"] for x in VITALS if x["key"] in v and x["bad"](v[x["key"]])]

    follow = [
        "NB lú lẫn" if case.get("confused") else "NB tỉnh, không ghi nhận lú lẫn",
        (f"DHST: mạch {_num(v['hr'])} lần/phút, HA {_num(v['sbp'])}/{_num(v['dbp'])} mmHg, nhịp thở {_num(v['rr'])} lần/phút, "
         f"nhiệt độ {_num(v['temp'])} °C, SpO₂ {_num(v['spo2'])}%"),
    ]
    if bad:
        follow.append("Ngoài ngưỡng ổn định: " + ", ".join(b.lower() for b in bad))
    follow.append(case["chiefComplaint"])
    scores = [f"Braden {n['braden']}" if n.get("braden") is not None else "", f"Morse {n['morse']}" if n.get("morse") is not None else ""]
    if any(scores):
        follow.append("Thang điểm: " + ", ".join(s for s in scores if s))
    follow.append(f"NB dị ứng {', '.join(case['allergies'])}" if case["allergies"] else "NB chưa ghi nhận dị ứng")

    do = ["Đo DHST"]
    live = active(sheet)
    if sheet["status"] == "official":
        drugs = [ln for ln in live if ln["kind"] == "drug"]
        if drugs:
            do.append("Thực hiện y lệnh thuốc:")
            do += [f"+ {ln['drug']}: {' · '.join(x for x in (ln['dose'], ln['route'], ln['frequency']) if x)}" for ln in drugs]
        do += [f"+ {ln['text']}" for ln in live if ln["kind"] != "drug"]
        notes: list[str] = []
        for ln in live:
            for x in ln["safety"]["nurseNotes"]:
                if x["text"] not in notes:
                    notes.append(x["text"])
        do += [f"- {x}" for x in notes]
    else:
        do.append("Y lệnh chưa chính thức (chưa đủ xác nhận bác sĩ, dược sĩ): chưa ghi phần thực hiện y lệnh")
    links = []
    if plan:
        for d in plan["diagnoses"]:
            acts = [a["text"] for nic in d["nic"] for a in nic["acts"]][:3]
            do += [f"- {a}" for a in acts]
            links.append({"nanda": d["code"], "name": d["name"], "nic": [nic["code"] for nic in d["nic"]]})
        do += [f"- {c}" for c in plan["custom"]]
    else:
        do.append("Chưa có kế hoạch điều dưỡng đã lưu: chưa ghi hoạt động chăm sóc theo NIC")
    do.append("Theo dõi tiếp")

    return {"form": FORM, "patient": {"gender": case["sex"].capitalize(), "diagnosis": None},
            "rows": [{"date": t.strftime("%d/%m/%Y"), "time": t.strftime("%H:%M"), "follow": follow, "do": do, "sign": ""}],
            "links": links, "ordersOfficial": sheet["status"] == "official", "planVersion": plan["version"] if plan else None}


def note_text(note: dict) -> str:
    """Văn bản dán vào EMR, giữ thứ tự cột của phiếu."""
    r = note["rows"][0]
    return "\n".join([
        f"{note['form']['title']} ({note['form']['code']}) · bản nháp, điều dưỡng rà soát trước khi ghi",
        f"Ngày {r['date']} · {r['time']}", "", "THEO DÕI DIỄN BIẾN:", *[f"- {x}" for x in r["follow"]], "",
        "THỰC HIỆN Y LỆNH/ CHĂM SÓC:", *r["do"],
    ])
