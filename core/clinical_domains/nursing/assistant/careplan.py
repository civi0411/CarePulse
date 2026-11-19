"""Module 2: gợi ý chẩn đoán điều dưỡng từ mô tả bằng lời thường.

Chỉ trích xuất dữ kiện bằng luật và xếp hạng. Mã, tên, NOC, NIC luôn lấy từ thư viện CP03 M2.
Luật nối dấu hiệu → mã NANDA-I là MẪU (giống gp1), cần Phòng Điều dưỡng duyệt trước khi dùng thật.
"""
import re
from dataclasses import dataclass, field
from pathlib import Path
import yaml

from .knowledge import cached_library
from .textnorm import fold


@dataclass
class Facts:
    age: int | None = None
    sex: str | None = None
    pain: int | None = None
    pain_word: bool = False
    morse: int | None = None
    braden: int | None = None
    spo2: int | None = None
    temp: float | None = None
    postop: bool = False
    flags: set[str] = field(default_factory=set)
    chips: list[dict] = field(default_factory=list)


def _load_nanda_rules():
    """Tải cấu hình cờ dấu hiệu và bối cảnh quy trình từ knowledge/nurse/protocols/nanda_rules.yaml."""
    path = Path(__file__).resolve().parents[4] / "knowledge" / "nurse" / "protocols" / "nanda_rules.yaml"
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
        except Exception:
            pass
    return {}


_NANDA_CFG = _load_nanda_rules()

_FLAGS = _NANDA_CFG.get("flags") or {
    "cough": r"(?:^|[\s,])ho(?=[\s,.;]|$)|ho khạc|ho đờm|ho nhiều",
    "sputum": r"đờm|đàm|tăng tiết",
    "dyspnea": r"khó thở|thở nhanh|thở rít|co kéo",
    "anxiety": r"lo lắng|lo âu|hồi hộp|sợ hãi|căng thẳng",
    "immobile": r"nằm lâu|bất động|hạn chế vận động|liệt|nằm tại giường|mệt khi gắng sức|yếu sức|đi lại khó",
    "edema": r"\bphù\b|phù chân|phù chi",
    "diabetes": r"đái tháo đường|tiểu đường|hạ đường huyết",
    "bleeding": r"chống đông|kháng kết tập|kháng đông|heparin|warfarin|aspirin|clopidogrel|băng ép|chảy máu",
    "contrast": r"cản quang",
    "knowledge": r"chưa biết|thiếu kiến thức|chưa hiểu|lần đầu|chưa được hướng dẫn|không tuân thủ",
    "aspiration": r"sặc|nuốt khó|khó nuốt",
    "chest": r"đau ngực|tức ngực",
    "discomfort": r"khó chịu|không thoải mái|nằm bất động sau|tê chân",
}
_FLAG_LABEL = _NANDA_CFG.get("flag_labels") or {
    "dyspnea": "Khó thở", "anxiety": "Lo lắng", "immobile": "Hạn chế vận động", "edema": "Phù",
    "diabetes": "Đái tháo đường", "bleeding": "Dùng thuốc chống đông / băng ép", "contrast": "Dùng thuốc cản quang",
    "knowledge": "Thiếu kiến thức về bệnh", "aspiration": "Nguy cơ sặc", "chest": "Đau ngực",
    "discomfort": "Khó chịu"
}

# Bối cảnh quy trình (CP03 M2) theo từ khóa trong mô tả
_CONTEXT = _NANDA_CFG.get("contexts") or {
    "qt01": r"copd|bptnmt|phổi tắc nghẽn|đợt cấp",
    "qt03": r"suy tim|nhồi máu cơ tim|nmct",
    "qt04": r"\bpci\b|can thiệp mạch vành|can thiệp động mạch vành|đặt stent|chụp mạch vành|nong mạch",
}

# Luật MẪU: mã NANDA-I (phải có trong thư viện) → điều kiện + căn cứ hiển thị
_RULES = [
    ("00031", lambda f: bool({"cough", "sputum"} & f.flags), lambda f: _join(["sputum" in f.flags and "tăng tiết đờm", "cough" in f.flags and "ho"])),
    ("00032", lambda f: "dyspnea" in f.flags, lambda f: "khó thở"),
    ("00030", lambda f: (f.spo2 or 100) < 94 or ("dyspnea" in f.flags and "edema" in f.flags),
     lambda f: _join([f.spo2 and f"SpO₂ {f.spo2}%", "dyspnea" in f.flags and "khó thở"])),
    ("00039", lambda f: "aspiration" in f.flags, lambda f: "có dấu hiệu sặc, nuốt khó"),
    ("00085", lambda f: "immobile" in f.flags, lambda f: "hạn chế vận động"),
    ("00298", lambda f: "immobile" in f.flags and ("dyspnea" in f.flags or "chest" in f.flags), lambda f: "mệt, khó thở khi gắng sức"),
    ("00047", lambda f: (f.braden is not None and f.braden <= 18) or "edema" in f.flags,
     lambda f: _join([f.braden is not None and f"Braden {f.braden}", "edema" in f.flags and "phù"])),
    ("00206", lambda f: "bleeding" in f.flags, lambda f: "dùng thuốc chống đông / kháng kết tập, vị trí băng ép"),
    ("00200", lambda f: "chest" in f.flags, lambda f: "đau ngực"),
    ("00029", lambda f: "chest" in f.flags and "dyspnea" in f.flags, lambda f: "đau ngực, khó thở"),
    ("00214", lambda f: "discomfort" in f.flags or (f.pain or 0) >= 4 or f.pain_word,
     lambda f: _join([f.pain is not None and f"VAS {f.pain}/10", f.pain_word and "người bệnh than đau", "discomfort" in f.flags and "khó chịu"])),
    ("00218", lambda f: "contrast" in f.flags, lambda f: "dùng thuốc cản quang"),
    ("00179", lambda f: "diabetes" in f.flags, lambda f: "tiền sử đái tháo đường"),
    ("00126", lambda f: "knowledge" in f.flags, lambda f: "thiếu kiến thức về bệnh, điều trị"),
    ("00276", lambda f: "knowledge" in f.flags, lambda f: "thiếu kiến thức về phác đồ điều trị"),
    ("00146", lambda f: "anxiety" in f.flags, lambda f: "lo lắng"),
]


def _join(parts) -> str:
    return "; ".join(p for p in parts if p)


def _num(rx: str, t: str) -> str | None:
    m = re.search(rx, t)
    return m.group(1) if m else None


def extract(raw: str) -> Facts:
    t = raw.lower()
    f = Facts()
    if v := _num(r"(\d{1,3})\s*tuổi", t):
        f.age = int(v)
    if v := _num(r"(?:^|[\s,(])(nam|nữ)(?=[\s,).;]|$)", t):
        f.sex = v
    v = _num(r"(?:vas|nrs)\s*[:=]?\s*(\d{1,2})", t) or _num(r"đau[^.;\n]{0,25}?(\d{1,2})\s*/\s*10", t)
    if v:
        f.pain = min(10, int(v))
    elif re.search(r"\bđau\b", t) and "đau ngực" not in t:
        f.pain_word = True
    if v := _num(r"morse\s*[:=]?\s*(\d{1,3})", t):
        f.morse = int(v)
    if v := _num(r"braden\s*[:=]?\s*(\d{1,2})", t):
        f.braden = int(v)
    if v := _num(r"spo2\s*[:=]?\s*(\d{2,3})", t):
        f.spo2 = int(v)
    v = _num(r"(?:nhiệt độ|sốt|thân nhiệt|t°)\s*[:=]?\s*(\d{2}(?:[.,]\d)?)", t) or _num(r"(\d{2}[.,]\d)\s*°", t)
    if v and 34 <= float(v.replace(",", ".")) <= 43:
        f.temp = float(v.replace(",", "."))
    f.postop = bool(re.search(r"sau mổ|hậu phẫu|sau phẫu thuật|sau can thiệp|sau pci", t))
    f.flags = {k for k, rx in _FLAGS.items() if re.search(rx, t)}

    def chip(label: str, risk: bool = True) -> None:
        f.chips.append({"label": label, "risk": risk})

    if f.age:
        chip(f"{(f.sex or '').capitalize() + ', ' if f.sex else ''}{f.age} tuổi", f.age >= 65)
    if f.postop:
        chip("Sau thủ thuật / phẫu thuật")
    if f.pain is not None:
        chip(f"Đau VAS {f.pain}/10", f.pain >= 4)
    elif f.pain_word:
        chip("Có đau")
    if f.morse is not None:
        chip(f"Morse {f.morse}", f.morse >= 45)
    if f.braden is not None:
        chip(f"Braden {f.braden}", f.braden <= 18)
    if f.spo2:
        chip(f"SpO₂ {f.spo2}%", f.spo2 < 94)
    if f.temp:
        chip(f"Nhiệt độ {str(f.temp).replace('.', ',')} °C", f.temp >= 38)
    if "cough" in f.flags:
        chip("Ho khạc đờm" if "sputum" in f.flags else "Ho")
    for k, label in _FLAG_LABEL.items():
        if k in f.flags:
            chip(label)
    return f


def contexts(text: str) -> list[str]:
    t = text.lower()
    return [qt for qt, rx in _CONTEXT.items() if re.search(rx, t)]


def wants_plan(text: str, f: Facts | None = None) -> bool:
    t = text.lower()
    if re.search(r"kế hoạch chăm sóc|lập kế hoạch|chẩn đoán điều dưỡng|nanda|\bnic\b|\bnoc\b", t):
        return True
    f = f or extract(text)
    if re.search(r"(morse|braden|vas|spo2)\s*[:=]?\s*\d", t) and len(f.chips) >= 2:
        return True
    return (bool(f.age) and len(f.chips) >= 2) or len(f.chips) >= 3


def suggest(text: str, library: list[dict] | tuple[dict, ...] | None = None) -> dict:
    lib = list(library if library is not None else cached_library())
    f = extract(text)
    ctx = contexts(text)
    pool = [d for d in lib if d["process"] in ctx] if ctx else lib
    by_code: dict[str, dict] = {}
    for d in pool:  # mỗi mã một chẩn đoán; ưu tiên quy trình khớp bối cảnh, sau đó thứ tự trong tài liệu
        for code in d["code"].split(";"):
            by_code.setdefault(code.strip(), d)
    out: list[dict] = []
    seen: set[str] = set()
    for rank, (code, test, ev) in enumerate(_RULES):
        d = by_code.get(code)
        if not d or d["id"] in seen or not test(f):
            continue
        seen.add(d["id"])
        out.append({**d, "evidence": ev(f) or "theo mô tả", "_rank": rank})
    q = f" {fold(text)} "

    def related(d: dict) -> int:  # yếu tố liên quan trong thư viện xuất hiện trong mô tả → đưa lên trước
        return int(any(f" {w} " in q for w in fold(d["relatedTo"]).split() if len(w) > 3))

    out.sort(key=lambda d: (-related(d), d["_rank"]))
    for d in out:
        d.pop("_rank", None)
    return {"facts": f.chips, "diagnoses": out[:6], "contexts": ctx}


# Ba module nối với nhau: kế hoạch dẫn tới quy trình liên quan (Module 1). Chỉ giữ câu tra cứu được.
RELATED_LOOKUPS = ["5 thời điểm vệ sinh tay là gì?", "Khi nào phải cách ly giọt bắn?"]
