"""Danh mục thuốc BHYT kèm link hướng dẫn sử dụng (HDSD). THUỘC: module dược sĩ (core/clinical_domains/pharmacy).

Chạy:  python -m core.clinical_domains.pharmacy.rag.ingest.bhyt_hdsd
(sau rag/bhyt.py, cần data/lookup/bhyt_tt20_2022.json; ghi data/lookup/bhyt_hdsd.json)

Dược sĩ tra HDSD bằng cách gõ tên thuốc lên trang tra cứu: tệp này làm sẵn việc đó cho 1.037 dòng TT 20/2022.
  1. Tách thuốc phối hợp ("A + B"), bỏ chú thích trong ngoặc, đổi tên muối tiếng Việt (natri, hydroclorid...).
  2. Tra tên quốc tế (INN tiếng Anh) trên RxNorm của NIH: chỉ gửi tên hoạt chất, không có dữ liệu người bệnh.
     Kết quả thô lưu ở data/bronze/rxnorm_cache.json, chạy lại không gọi lại.
  3. Link tìm nhãn trên DailyMed (FDA) theo tên quốc tế; 53 thuốc đã tải nhãn thì có thêm link đúng nhãn.
Không tải hay lưu nội dung HDSD. Nhãn FDA là nhãn Mỹ: chỉ định có thể khác HDSD được cấp phép tại Việt Nam.
HDSD Việt Nam (tờ được Cục Quản lý Dược duyệt cho từng biệt dược) để trống ("vn": null), chờ chọn trang tra cứu.

match: "auto" cùng hoạt chất, chỉ khác chính tả (same_drug); "review" gần giống (từ 0,6) nhưng có thể là thuốc khác,
cần dược sĩ xem; "none" không tìm được hoặc RxNorm trả về thứ khác hẳn (không tạo link). Thuốc phối hợp lấy mức kém
nhất của các thành phần.
"""
from __future__ import annotations

import difflib
import json
import re
import sys
import time
import unicodedata
from datetime import date
from urllib.parse import quote_plus

import requests

from core.clinical_domains.pharmacy.rag import config

SRC = config.LOOKUP / "bhyt_tt20_2022.json"
OUT = config.LOOKUP / "bhyt_hdsd.json"
CACHE = config.BRONZE / "rxnorm_cache.json"
RXNAV = "https://rxnav.nlm.nih.gov/REST"
DAILYMED_SEARCH = "https://dailymed.nlm.nih.gov/dailymed/search.cfm?labeltype=all&query={q}"
INGREDIENT_TTY = ("IN", "PIN", "MIN")
MIN_SIMILARITY = 0.6   # dưới ngưỡng này RxNorm trả về thứ khác hẳn (vd "than hoạt" ra một loại polyurethane): bỏ
ORDER = {"auto": 0, "review": 1, "none": 2}

# Tên INN/Việt khác tên Mỹ (USAN) mà RxNorm dùng, và tên vitamin. Khớp cả cụm, sau khi bỏ dấu; cụm dài đứng trước.
SYNONYMS = {
    "nor-epinephrin": "norepinephrine", "nor-adrenalin": "norepinephrine", "noradrenalin": "norepinephrine",
    "adrenalin": "epinephrine", "paracetamol": "acetaminophen", "rifampicin": "rifampin", "hyoscin": "scopolamine",
    "macrogol": "polyethylene glycol", "isoprenalin": "isoproterenol", "salbutamol": "albuterol",
    "glyceryl trinitrat": "nitroglycerin", "leuprorelin": "leuprolide", "acetylsalicylic acid": "aspirin",
    "acid acetylsalicylic": "aspirin", "benzylpenicilin": "penicillin g", "methyl prednisolon": "methylprednisolone",
    "than hoat": "activated charcoal", "suxamethonium": "succinylcholine", "pethidin": "meperidine",
    "glibenclamid": "glyburide", "thiamazol": "methimazole", "phytomenadion": "phytonadione",
    "chlorphenamin": "chlorpheniramine", "ciclosporin": "cyclosporine", "colecalciferol": "cholecalciferol",
    "vitamin b1": "thiamine", "vitamin b2": "riboflavin", "vitamin b6": "pyridoxine", "vitamin b12": "cyanocobalamin",
    "vitamin c": "ascorbic acid", "vitamin k1": "phytonadione", "vitamin d3": "cholecalciferol",
    "vitamin h": "biotin", "vitamin b8": "biotin",
}
_SYNONYM = re.compile(r"(?<![a-z0-9-])(" + "|".join(re.escape(k) for k in sorted(SYNONYMS, key=len, reverse=True))
                      + r")(?![a-z0-9-])")

# Tên muối, gốc acid, kim loại viết kiểu Việt (đã bỏ dấu) -> tiếng Anh. Phần tên hoạt chất để RxNorm tự khớp gần đúng.
WORDS = {
    "natri": "sodium", "kali": "potassium", "calci": "calcium", "magnesi": "magnesium", "kem": "zinc",
    "nhom": "aluminum", "lithi": "lithium", "sat": "iron",
    "clorid": "chloride", "hydroclorid": "hydrochloride", "dihydroclorid": "dihydrochloride",
    "sulfat": "sulfate", "metylsulfat": "methylsulfate", "phosphat": "phosphate", "carbonat": "carbonate",
    "hydrocarbonat": "bicarbonate", "bicarbonat": "bicarbonate", "acetat": "acetate", "citrat": "citrate",
    "gluconat": "gluconate", "lactat": "lactate", "nitrat": "nitrate", "bromid": "bromide", "iodid": "iodide",
    "oxyd": "oxide", "oxid": "oxide", "hydroxyd": "hydroxide", "maleat": "maleate", "fumarat": "fumarate",
    "tartrat": "tartrate", "succinat": "succinate", "besylat": "besylate", "mesylat": "mesylate",
    "propionat": "propionate", "dipropionat": "dipropionate", "valerat": "valerate", "acetonid": "acetonide",
    "glycerophosphat": "glycerophosphate", "folinat": "folinate", "ascorbat": "ascorbate", "butyrat": "butyrate",
    "butylbromid": "butylbromide", "bac": "silver", "monohydrat": "monohydrate", "dihydrat": "dihydrate",
    "trihydrat": "trihydrate", "hemihydrat": "hemihydrate",
}
# Phần muối, gốc acid, kim loại (tiếng Anh): bỏ khi so độ giống để chữ "hydrochloride" chung không kéo điểm lên
SALT_WORDS = set(WORDS.values()) | {"ferric", "ferrous", "hydrogen", "salt", "meglumine", "monohydrate",
                                    "anhydrous", "hydrobromide", "hyclate", "disodium", "dipotassium"}
_PAREN = re.compile(r"\(([^()]*)\)")
# Ngoặc chỉ ghi dạng muối, cách gọi tắt hay giải thích: không dùng làm tên để tra
_PAREN_SKIP = re.compile(r"^(muối|dưới dạng|có hoặc|hay |hoặc |tương đương)", re.I)


def fold(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def to_query(vi: str) -> str:
    """Một thành phần tiếng Việt -> chuỗi tra RxNorm: bỏ dấu, đổi tên muối, "acid X" thành "X acid"."""
    s = fold(vi).replace("*", " ")
    s = re.sub(r"\bsat\s*\(\s*iii\s*\)", "ferric", s)
    s = re.sub(r"\bsat\s*\(\s*ii\s*\)", "ferrous", s)
    s = " ".join(re.findall(r"[a-z0-9-]+", _PAREN.sub(" ", s)))
    s = re.sub(r"\bnor- ", "nor-", s)   # "Nor- adrenalin" trong ngoặc: không để còn lại "adrenalin" (= epinephrine)
    s = _SYNONYM.sub(lambda m: SYNONYMS[m.group(1)], s)
    words = [WORDS.get(w, w) for w in s.split()]
    if len(words) >= 2 and words[0] == "acid":
        words = words[1:] + ["acid"]
    return " ".join(words)


def alternates(vi: str) -> list[str]:
    """Tên khác ghi trong ngoặc, vd "Paracetamol (acetaminophen)". Bỏ viết tắt kiểu (ABC), (EFV hoặc EFZ)."""
    out = []
    for inner in _PAREN.findall(vi):
        inner = inner.strip()
        if not inner or _PAREN_SKIP.match(inner) or "+" in inner:
            continue
        if re.fullmatch(r"[A-Z0-9\- /]{1,12}(hoặc [A-Z0-9\- /]{1,12})?", inner):
            continue
        q = to_query(inner)
        # "(hydroclorid)", "(sulfat)": chỉ là dạng muối, tra riêng sẽ ra một thuốc bất kỳ có muối đó
        if q and len(q) > 3 and not set(q.split()) <= SALT_WORDS:
            out.append(q)
    return out


def split_parts(name: str) -> list[str]:
    """ "Amoxicilin + acid clavulanic" -> hai thành phần. Dấu "+" trong ngoặc giữ nguyên (đó là chú thích)."""
    depth, cur, parts = 0, "", []
    for ch in name:
        depth += ch == "("
        depth -= ch == ")"
        if ch == "+" and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return [p.strip() for p in parts if p.strip()]


def _skeleton(word: str) -> str:
    """Bỏ khác biệt chính tả Việt/INN/Mỹ: cefalotin = cephalothin, aciclovir = acyclovir, codein = codeine."""
    for a, b in (("ph", "f"), ("th", "t"), ("ch", "c"), ("ae", "e"), ("y", "i"), ("k", "c")):
        word = word.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", word).rstrip("e")


def same_drug(query: str, name: str) -> bool:
    """Cùng hoạt chất, chỉ khác cách viết hay thứ tự từ (bỏ qua tên muối). Khác một tiền tố, hậu tố hay con số là
    thuốc khác: clobetasol/clobetasone, dexibuprofen/ibuprofen, dextran 60/70 -> False."""
    def words(s: str, drop_salt: bool) -> list[str]:
        ws = re.findall(r"[a-z0-9]+", fold(_PAREN.sub(" ", s)))
        return sorted(_skeleton(w) for w in ws if not (drop_salt and w in SALT_WORDS))
    a, b = words(query, True), words(name, True)
    if not a or not b:
        a, b = words(query, False), words(name, False)
    return a == b


def similarity(a: str, b: str) -> float:
    """Độ giống của phần tên hoạt chất (bỏ tên muối). Cả chuỗi chỉ toàn tên muối (vd "potassium chloride") thì so cả chuỗi."""
    def base(s: str) -> str:
        return " ".join(w for w in re.findall(r"[a-z0-9-]+", fold(s)) if w not in SALT_WORDS)
    a2, b2 = base(a), base(b)
    if not a2 or not b2:
        a2, b2 = fold(a), fold(b)
    return difflib.SequenceMatcher(None, a2, b2).ratio()


class RxNorm:
    """Gọi RxNav (NIH, không cần khoá, giới hạn 20 lượt/giây) có lưu kết quả thô."""

    def __init__(self, cache_path=CACHE):
        self.path = cache_path
        self.cache: dict = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
        self.http = requests.Session()
        self.calls = 0

    def _get(self, path: str, **params) -> dict:
        for attempt in range(4):
            time.sleep(0.07)
            self.calls += 1
            resp = self.http.get(f"{RXNAV}/{path}", params=params, timeout=30)
            if resp.status_code in (429, 500, 502, 503):
                time.sleep(2 * (attempt + 1))
                continue
            resp.raise_for_status()
            return resp.json()
        resp.raise_for_status()
        return {}

    def _ingredient(self, rxcui: str) -> dict | None:
        props = self._get(f"rxcui/{rxcui}/properties.json").get("properties") or {}
        if props.get("tty") in INGREDIENT_TTY:
            return {"rxcui": props["rxcui"], "name": props["name"], "tty": props["tty"]}
        # Khớp vào một sản phẩm (vd "amoxicillin 500 MG Oral Capsule"): lấy hoạt chất của nó
        # "IN PIN": requests mã hoá dấu cách thành "+" như RxNav cần; viết "IN+PIN" sẽ thành "%2B" và bị trả 400
        groups = self._get(f"rxcui/{rxcui}/related.json", tty="IN PIN").get("relatedGroup", {}).get("conceptGroup", [])
        concepts = [c for g in groups for c in g.get("conceptProperties", [])]
        return {"rxcui": concepts[0]["rxcui"], "name": concepts[0]["name"], "tty": concepts[0]["tty"]} if concepts else None

    def lookup(self, query: str) -> dict | None:
        """Hoạt chất RxNorm gần nhất với chuỗi tra, hoặc None. Không lưu kết quả rỗng: lần chạy sau tra lại."""
        if self.cache.get(query):
            return self.cache[query]
        found = None
        cands = self._get("approximateTerm.json", term=query, maxEntries=10, option=1)
        # Ứng viên là các atom từ nhiều nguồn (USP, MMSL, RXNORM...), nhưng rxcui luôn là mã khái niệm RxNorm
        seen = list(dict.fromkeys(c["rxcui"] for c in cands.get("approximateGroup", {}).get("candidate", [])
                                  if c.get("rxcui")))
        for rxcui in seen[:3]:
            found = self._ingredient(rxcui)
            if found:
                break
        if found:
            self.cache[query] = found
        return found

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.cache, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")


def map_part(vi: str, rx: RxNorm) -> dict:
    """Một thành phần -> tên quốc tế. Thử tên chính trước, rồi tên trong ngoặc; giữ kết quả giống nhất."""
    best = {"vi": vi.strip(), "query": to_query(vi), "inn": None, "rxcui": None, "tty": None,
            "match": "none", "similarity": 0.0}
    for q in dict.fromkeys([to_query(vi), *alternates(vi)]):
        hit = rx.lookup(q) if q else None
        if not hit:
            continue
        sim, same = round(similarity(q, hit["name"]), 2), same_drug(q, hit["name"])
        if not same and sim < MIN_SIMILARITY:
            continue
        if best["inn"] is None or (same, sim) > (best["match"] == "auto", best["similarity"]):
            best.update(query=q, inn=hit["name"].lower(), rxcui=hit["rxcui"], tty=hit["tty"], similarity=sim,
                        match="auto" if same else "review")
        if same:
            break
    return best


def _downloaded_labels() -> dict[str, str]:
    """drug_key -> link đúng nhãn DailyMed đã tải (openfda_<key>.json)."""
    out = {}
    for path in config.BRONZE.glob("openfda_*.json"):
        rec = json.loads(path.read_text(encoding="utf-8"))
        out[rec["drug"]] = rec["url"]
    return out


def build_row(row: dict, rx: RxNorm, labels: dict[str, str]) -> dict:
    parts = [map_part(p, rx) for p in split_parts(row["name"])]
    match = max((p["match"] for p in parts), key=ORDER.__getitem__)
    inn = " and ".join(p["inn"] for p in parts) if all(p["inn"] for p in parts) else None
    keys = [k for k in row.get("drug_keys", []) if k in labels]
    fda = None
    if inn:
        fda = {
            "source_id": f"S-FDA-{(keys[0] if keys else inn.replace(' and ', '-').replace(' ', '-')).upper()}",
            "search_url": DAILYMED_SEARCH.format(q=quote_plus(inn)),
            "label_url": labels[keys[0]] if keys else None,   # chỉ có với thuốc đã tải nhãn
        }
    return {
        "stt": row["stt"], "name": row["name"], "group": row["group"], "routes": row["routes"],
        "has_condition": row["has_condition"], "drug_keys": row.get("drug_keys", []),
        "bhyt": {"source_id": config.BHYT["source_id"], "page": row["page"],
                 "view_url": config.view_url(config.BHYT["pdf_file"], row["page"])},
        "inn": inn, "match": match, "parts": parts,
        "hdsd": {"fda": fda, "vn": None},
    }


def build(rows: list[dict], rx: RxNorm) -> dict:
    labels = _downloaded_labels()
    drugs = []
    for i, row in enumerate(rows, 1):
        drugs.append(build_row(row, rx, labels))
        if i % 100 == 0:
            rx.save()
            print(f"  {i}/{len(rows)} dòng, {rx.calls} lượt gọi RxNorm")
    counts = {m: sum(d["match"] == m for d in drugs) for m in ORDER}
    return {
        "generated_at": date.today().isoformat(),
        "note": ("Tạo tự động, cần dược sĩ rà; match='review' là tên quốc tế chưa chắc. Link FDA là nhãn Mỹ, chỉ định "
                 "có thể khác HDSD được cấp phép tại Việt Nam. HDSD Việt Nam (vn) chưa có nguồn."),
        "sources": {
            "bhyt": {k: config.BHYT[k] for k in ("source_id", "doc_title", "url", "pdf_url", "published_date")},
            "fda": {"source_id": "S-FDA-*", "title": "Nhãn thuốc FDA (DailyMed)", "url": "https://dailymed.nlm.nih.gov",
                    "license": "phạm vi công cộng"},
            "name_mapping": {"title": "RxNorm (NIH), chỉ dùng đổi tên hoạt chất, không trích dẫn trong câu trả lời",
                             "url": "https://lhncbc.nlm.nih.gov/RxNav/", "cache": "data/pharmacist/bronze/rxnorm_cache.json"},
        },
        "count": len(drugs), "match_counts": counts, "drugs": drugs,
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    rows = json.loads(SRC.read_text(encoding="utf-8"))["rows"]
    rx = RxNorm()
    try:
        out = build(rows, rx)
    finally:
        rx.save()
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Đã ghi {OUT}: {out['count']} dòng, {out['match_counts']}, {rx.calls} lượt gọi RxNorm")


if __name__ == "__main__":
    main()
