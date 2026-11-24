"""Bảng thuốc dùng chung: tên hoạt chất, tên tiếng Việt, biệt dược, tên trong từng nguồn.

Phạm vi lô hiện tại: kháng sinh và thuốc kháng virus trong hướng dẫn viêm phổi mắc phải
cộng đồng (QĐ 2147/QĐ-BYT 2026, IDSA/ATS 2019), cộng thêm thuốc hay gặp ở khoa Nội.
Bảng tạm, chưa qua dược sĩ rà. Về sau thay bằng bảng dựng từ dữ liệu số đăng ký.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
import re
import unicodedata

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Drug:
    key: str                   # hoạt chất tiếng Anh, là giá trị trường "drug" trong payload
    vi: str                    # tên hiển thị tiếng Việt
    fda: str                   # cụm tìm trong openfda.generic_name
    parts: tuple[str, ...]     # thành phần, theo tên DDInter (thuốc phối hợp có nhiều phần)
    aliases: tuple[str, ...] = ()   # cách viết tiếng Việt, biệt dược hay gặp
    routes: tuple[str, ...] = ()    # đường dùng ưu tiên khi chọn nhãn openFDA
    titles: tuple[str, ...] = ()    # tên chương LiverTox/LactMed nếu khác tên hoạt chất
    atc: str = ""              # mã phân loại ATC chuẩn quốc tế


_IV = ("INTRAVENOUS", "INTRAMUSCULAR")
_PO = ("ORAL",)

_DEFAULT_DRUGS: list[Drug] = [
    # Kháng sinh, kháng virus
    Drug("amoxicillin", "Amoxicilin", "amoxicillin", ("Amoxicillin",), ("amoxicilin", "amoxicillin")),
    Drug("amoxicillin-clavulanate", "Amoxicilin + acid clavulanic", "amoxicillin and clavulanate potassium",
         ("Amoxicillin", "Clavulanic acid"), ("augmentin",), titles=("Amoxicillin-Clavulanate",)),
    Drug("ampicillin-sulbactam", "Ampicilin + sulbactam", "ampicillin sodium and sulbactam sodium",
         ("Ampicillin", "Sulbactam"), ("unasyn",), _IV, ("Ampicillin-Sulbactam", "Ampicillin")),
    Drug("cefuroxime", "Cefuroxim", "cefuroxime", ("Cefuroxime",), ("cefuroxim", "zinnat", "zinacef")),
    Drug("cefotaxime", "Cefotaxim", "cefotaxime", ("Cefotaxime",), ("cefotaxim", "claforan"), _IV),
    Drug("ceftriaxone", "Ceftriaxon", "ceftriaxone", ("Ceftriaxone",), ("ceftriaxon", "rocephin"), _IV),
    Drug("ceftaroline", "Ceftarolin", "ceftaroline fosamil", ("Ceftaroline fosamil",),
         ("ceftarolin", "zinforo", "teflaro"), _IV, ("Ceftaroline",)),
    Drug("cefepime", "Cefepim", "cefepime", ("Cefepime",), ("cefepim", "maxipime"), _IV),
    Drug("ceftazidime", "Ceftazidim", "ceftazidime", ("Ceftazidime",), ("ceftazidim", "fortum"), _IV),
    Drug("piperacillin-tazobactam", "Piperacilin + tazobactam", "piperacillin and tazobactam",
         ("Piperacillin", "Tazobactam"), ("tazocin", "zosyn"), _IV, ("Piperacillin-Tazobactam",)),
    Drug("meropenem", "Meropenem", "meropenem", ("Meropenem",), ("meronem", "merrem"), _IV),
    Drug("imipenem-cilastatin", "Imipenem + cilastatin", "imipenem and cilastatin",
         ("Imipenem", "Cilastatin"), ("tienam", "primaxin"), _IV, ("Imipenem-Cilastatin", "Imipenem")),
    Drug("ertapenem", "Ertapenem", "ertapenem", ("Ertapenem",), ("invanz",), _IV),
    Drug("azithromycin", "Azithromycin", "azithromycin", ("Azithromycin",), ("zithromax",)),
    Drug("clarithromycin", "Clarithromycin", "clarithromycin", ("Clarithromycin",), ("klacid", "biaxin")),
    Drug("doxycycline", "Doxycyclin", "doxycycline", ("Doxycycline",), ("doxycyclin", "vibramycin"), _PO),
    Drug("levofloxacin", "Levofloxacin", "levofloxacin", ("Levofloxacin",), ("tavanic", "levaquin"), _PO + _IV),
    Drug("moxifloxacin", "Moxifloxacin", "moxifloxacin", ("Moxifloxacin",), ("avelox",), _PO + _IV),
    Drug("ciprofloxacin", "Ciprofloxacin", "ciprofloxacin", ("Ciprofloxacin",), ("ciprobay", "cipro"), _PO + _IV),
    Drug("vancomycin", "Vancomycin", "vancomycin", ("Vancomycin",), ("vancocin",), _IV),
    Drug("linezolid", "Linezolid", "linezolid", ("Linezolid",), ("zyvox",)),
    Drug("gentamicin", "Gentamicin", "gentamicin", ("Gentamicin",), (), _IV),
    Drug("amikacin", "Amikacin", "amikacin", ("Amikacin",), (), _IV),
    Drug("clindamycin", "Clindamycin", "clindamycin", ("Clindamycin",), ("dalacin",), _PO + _IV),
    Drug("metronidazole", "Metronidazol", "metronidazole", ("Metronidazole",), ("metronidazol", "flagyl"), _PO + _IV),
    Drug("oseltamivir", "Oseltamivir", "oseltamivir", ("Oseltamivir",), ("tamiflu",)),
    Drug("sulfamethoxazole-trimethoprim", "Sulfamethoxazol + trimethoprim", "sulfamethoxazole and trimethoprim",
         ("Sulfamethoxazole", "Trimethoprim"), ("cotrimoxazol", "co-trimoxazole", "biseptol", "bactrim"), _PO,
         ("Trimethoprim-Sulfamethoxazole",)),
    # Thuốc hay gặp ở khoa Nội
    Drug("acetaminophen", "Paracetamol", "acetaminophen", ("Acetaminophen",),
         ("paracetamol", "efferalgan", "panadol", "hapacol", "tylenol"), _PO + _IV),
    Drug("warfarin", "Warfarin", "warfarin", ("Warfarin",), ("coumadin",)),
    Drug("heparin", "Heparin", "heparin sodium", ("Heparin",), (), _IV + ("SUBCUTANEOUS",)),
    Drug("enoxaparin", "Enoxaparin", "enoxaparin", ("Enoxaparin",), ("lovenox",)),
    Drug("rivaroxaban", "Rivaroxaban", "rivaroxaban", ("Rivaroxaban",), ("xarelto",)),
    Drug("apixaban", "Apixaban", "apixaban", ("Apixaban",), ("eliquis",)),
    Drug("aspirin", "Aspirin (acid acetylsalicylic)", "aspirin", ("Acetylsalicylic acid",),
         ("acid acetylsalicylic", "acetylsalicylic acid", "aspegic"), _PO, ("Aspirin",)),
    Drug("clopidogrel", "Clopidogrel", "clopidogrel", ("Clopidogrel",), ("plavix",)),
    Drug("atorvastatin", "Atorvastatin", "atorvastatin", ("Atorvastatin",), ("lipitor",)),
    Drug("amlodipine", "Amlodipin", "amlodipine besylate", ("Amlodipine",), ("amlodipin", "amlor", "norvasc"), _PO),
    Drug("losartan", "Losartan", "losartan", ("Losartan",), ("cozaar",)),
    Drug("bisoprolol", "Bisoprolol", "bisoprolol fumarate", ("Bisoprolol",), ("concor",), _PO),
    Drug("furosemide", "Furosemid", "furosemide", ("Furosemide",), ("furosemid", "lasix"), _PO + _IV),
    Drug("spironolactone", "Spironolacton", "spironolactone", ("Spironolactone",), ("spironolacton", "aldactone"), _PO),
    Drug("digoxin", "Digoxin", "digoxin", ("Digoxin",), ("lanoxin",), _PO),
    Drug("amiodarone", "Amiodaron", "amiodarone", ("Amiodarone",), ("amiodaron", "cordarone"), _PO),
    Drug("metformin", "Metformin", "metformin hydrochloride", ("Metformin",), ("glucophage",), _PO),
    Drug("omeprazole", "Omeprazol", "omeprazole", ("Omeprazole",), ("omeprazol", "losec"), _PO),
    Drug("esomeprazole", "Esomeprazol", "esomeprazole", ("Esomeprazole",), ("esomeprazol", "nexium"), _PO + _IV),
    Drug("pantoprazole", "Pantoprazol", "pantoprazole", ("Pantoprazole",), ("pantoprazol", "pantoloc"), _PO + _IV),
    Drug("methylprednisolone", "Methylprednisolon", "methylprednisolone sodium succinate",
         ("Methylprednisolone",), ("methylprednisolon", "methyl prednisolon", "solu-medrol", "medrol"),
         ("INTRAVENOUS",)),
    Drug("dexamethasone", "Dexamethason", "dexamethasone", ("Dexamethasone",), ("dexamethason",), _IV + _PO),
    Drug("albuterol", "Salbutamol", "albuterol", ("Salbutamol",), ("salbutamol", "ventolin"),
         ("RESPIRATORY (INHALATION)",), ("Albuterol",)),
    Drug("potassium-chloride", "Kali clorid", "potassium chloride", ("Potassium chloride",),
         ("kali clorid", "kali chlorid", "potassium chloride", "kcl"), _PO + _IV, ("Potassium Chloride",)),
    Drug("ondansetron", "Ondansetron", "ondansetron", ("Ondansetron",), ("zofran",)),
    Drug("ibuprofen", "Ibuprofen", "ibuprofen", ("Ibuprofen",), ("brufen", "advil"), _PO),
]


def load_drugs_from_catalogue(catalogue_path: Path | None = None) -> list[Drug]:
    """Tải danh mục thuốc chuẩn hóa động từ knowledge/shared_standards/drug_catalogue.yaml (SSOT)."""
    import yaml
    cat_file = catalogue_path or (Path(__file__).resolve().parents[4] / "knowledge" / "shared_standards" / "drug_catalogue.yaml")
    if cat_file.exists():
        try:
            with open(cat_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                loaded: list[Drug] = []
                for item in data.get("drugs", []):
                    k = item.get("key", "")
                    if not k:
                        continue
                    vi = item.get("vietnamese_name") or item.get("generic_name", k)
                    fda = item.get("fda_name") or k
                    parts = tuple(item.get("ddinter_parts") or [item.get("generic_name", k)])
                    # Hợp nhất aliases và brand_names thành bộ từ đồng nghĩa nhận diện
                    aliases_list = list(item.get("aliases", [])) + list(item.get("brand_names", []))
                    aliases = tuple(dict.fromkeys(aliases_list))
                    routes = tuple(item.get("routes", ()))
                    titles = tuple(item.get("titles", ()))
                    atc = str(item.get("atc_code") or "")
                    loaded.append(Drug(key=k, vi=vi, fda=fda, parts=parts, aliases=aliases, routes=routes, titles=titles, atc=atc))
                if loaded:
                    return loaded
        except Exception as e:
            logger.debug("Failed loading drugs from catalogue: %s", e)
    return _DEFAULT_DRUGS


DRUGS: list[Drug] = load_drugs_from_catalogue()

BY_KEY = {d.key: d for d in DRUGS}

# Thành phần lẻ (chỉ xuất hiện trong thuốc phối hợp). Phát hiện được để ghép thành thuốc phối hợp.
_PART_ALIASES = {
    "acid clavulanic": "clavulanic acid", "clavulanic": "clavulanic acid", "clavulanate": "clavulanic acid",
    "ampicilin": "ampicillin", "ampicillin": "ampicillin", "sulbactam": "sulbactam",
    "piperacilin": "piperacillin", "piperacillin": "piperacillin", "tazobactam": "tazobactam",
    "imipenem": "imipenem", "cilastatin": "cilastatin",
    "sulfamethoxazol": "sulfamethoxazole", "sulfamethoxazole": "sulfamethoxazole", "trimethoprim": "trimethoprim",
}


def _fold(text: str) -> str:
    """Chữ thường, bỏ dấu tiếng Việt, để so tên thuốc."""
    text = unicodedata.normalize("NFD", text.lower()).replace("đ", "d")
    return "".join(ch for ch in text if unicodedata.category(ch) != "Mn")


def _build_patterns() -> list[tuple[re.Pattern, str]]:
    names: dict[str, str] = {}
    for d in DRUGS:
        if len(d.parts) == 1:
            names[d.key.replace("-", " ")] = d.key
            names[d.parts[0].lower()] = d.key
        else:
            names[d.key.replace("-", "/")] = d.key
            names[d.key] = d.key
        for a in d.aliases:
            names[a] = d.key
    for alias, part in _PART_ALIASES.items():
        names.setdefault(alias, "part:" + part.lower())
    # Tên dài trước để "acid acetylsalicylic" thắng "aspirin" ngắn hơn ở cùng vị trí
    ordered = sorted(names, key=len, reverse=True)
    return [(re.compile(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])"), names[n]) for n in ordered]


_PATTERNS = _build_patterns()


def detect(text: str) -> list[str]:
    """Trả về khoá hoạt chất theo thứ tự xuất hiện trong văn bản.

    Thành phần viết rời ("amoxicilin + acid clavulanic") được ghép thành thuốc phối hợp,
    khi đó thuốc đơn trùng thành phần (amoxicillin) không tính riêng nữa.
    """
    folded = _fold(text)
    taken = [False] * len(folded)
    found: list[tuple[int, str]] = []
    for pattern, key in _PATTERNS:
        for m in pattern.finditer(folded):
            if any(taken[m.start():m.end()]):
                continue
            taken[m.start():m.end()] = [True] * (m.end() - m.start())
            found.append((m.start(), key))
    found.sort()

    pos: dict[str, int] = {}          # khoá -> vị trí xuất hiện đầu tiên
    present: dict[str, int] = {}      # tên thành phần (chữ thường) -> vị trí
    for p, k in found:
        part_names = [k[5:]] if k.startswith("part:") else [x.lower() for x in BY_KEY[k].parts]
        for name in part_names:
            present.setdefault(name, p)
        if not k.startswith("part:"):
            pos.setdefault(k, p)

    absorbed: set[str] = set()
    for d in DRUGS:
        names = [x.lower() for x in d.parts]
        if len(names) > 1 and d.key not in pos and all(n in present for n in names):
            pos[d.key] = min(present[n] for n in names)
            absorbed.update(names)
    return [k for k, _ in sorted(pos.items(), key=lambda kv: kv[1])
            if not (len(BY_KEY[k].parts) == 1 and BY_KEY[k].parts[0].lower() in absorbed)]


def ddinter_names(keys: list[str]) -> dict[str, list[str]]:
    """Khoá hoạt chất -> tên thành phần theo DDInter."""
    return {k: list(BY_KEY[k].parts) for k in keys if k in BY_KEY}
