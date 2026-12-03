"""Nhận tên và các hàm tra đồ thị tri thức cho agent hỏi đáp.

Mỗi hàm trả danh sách dữ kiện {"text", "source"}. Kết quả rỗng cũng là dữ kiện, ghi đúng ý nghĩa của từng nguồn:
- TT 20/2022 là danh mục đóng: không có tên nghĩa là ngoài danh mục BHYT.
- QĐ 5948 chỉ liệt kê cặp CHỐNG CHỈ ĐỊNH: không có cặp không có nghĩa là phối hợp an toàn.
- Chỉ định (Dược thư, tờ HDSD, chỉ định đã duyệt) chưa phủ hết: không thấy thì là chưa có dữ liệu, không phải "không có chỉ định".
- Hướng dẫn chẩn đoán, điều trị của Bộ Y tế: thư viện 29 văn bản tách thành bài (library) và dữ kiện đã trích của một số bệnh
  (kg.GUIDELINES); bệnh chưa có hướng dẫn thì nói là chưa có dữ liệu. Dữ kiện và đoạn hướng dẫn luôn kèm nguồn trang, đối tượng
  của mục (trẻ em, người lớn…) nếu mục chỉ dành cho một nhóm, và lưu ý của bài khi đã có văn bản mới hơn chưa nạp.
"""
import re
from functools import lru_cache
from types import SimpleNamespace

from core.clinical_domains.pharmacy.knowledge_graph import kg, knowledge, library
from core.clinical_domains.pharmacy.knowledge_graph.base import icd10, normalize

CODE = re.compile(r"[A-Z]\d{2}(?:\.\d{1,2})?")
PARTNER_LIMIT = 15
MEMBER_LIMIT = 40
LEVELS = {"tuyet_doi": "chống chỉ định tuyệt đối", "co_dieu_kien": "chống chỉ định có điều kiện"}
LOOKUP = "Tra cứu trong dữ liệu của ứng dụng"


def fact(text, source):
    return {"text": " ".join(text.split()) if "\n" not in text else text.strip(), "source": source}


# ---------- Nhận tên ----------

@lru_cache(maxsize=1)
def icd_labels():
    return [(code, label, set(normalize(label).replace(",", " ").split())) for code, label in icd10().items()]


def icd_search(name, limit=6):
    """Mã ICD có tên chứa đủ mọi từ của tên bệnh; ưu tiên mã 3 ký tự, tên ngắn."""
    words = set(normalize(name).split()) - {"benh", "chung", "hoi"}
    if not words:
        return []
    found = [(code, label) for code, label, label_words in icd_labels() if words <= label_words]
    loose = {word for word in words if word not in {"type", "typ", "tuyp", "loai", "the"} and not word.isdigit()}
    if not found and loose and loose != words:
        # "đái tháo đường type 2": từ điển ghi "không phụ thuộc insulin", nên tìm theo phần tên bệnh rồi để agent chọn mã.
        found = [(code, label) for code, label, label_words in icd_labels() if loose <= label_words]
    return sorted(found, key=lambda item: (len(item[0]) > 3, len(item[1]), item[0]))[:limit]


def resolve(name):
    """Nối một tên vào dữ liệu: mã ICD, hoạt chất/biệt dược (khớp chính xác), nhóm thuốc, hoặc tên bệnh trong từ điển ICD."""
    text = " ".join(str(name).split())
    if not text:
        return None
    code = text.upper()
    if CODE.fullmatch(code) and code in icd10():
        return {"kind": "icd", "label": code, "codes": [code]}
    entities, _ = kg.link(text)
    if entities:
        nodes = set().union(*entities.values())
        nodes |= {combo for combo, parts in kg.graph().graph["combos"].items() if parts <= nodes}
        return {"kind": "drug", "label": text, "nodes": frozenset(nodes)}
    diseases = kg.disease_named(text)
    if diseases:
        return {"kind": "condition", "label": text, "codes": kg.codes_of(diseases)}
    key = re.sub(r"^(?:nhom |cac )?(?:thuoc )?", "", normalize(text)).strip()
    index = kg.graph().graph["classes"]
    groups = index.get(key) or index.get(normalize(text)) or set().union(*[nodes for name, nodes in index.items() if len(key) >= 4 and (key in name or name in key)] or [set()])
    if groups:
        return {"kind": "class", "label": text, "nodes": frozenset(groups)}
    codes = icd_search(text)
    if codes:
        return {"kind": "condition", "label": text, "codes": [code for code, _ in codes]}
    return None


def unresolved(name):
    return [fact(f"Không nhận ra “{name}” trong dữ liệu (không khớp tên hoạt chất, biệt dược, nhóm thuốc hay tên bệnh ICD-10).", LOOKUP)]


# Câu mô tả cạnh dữ kiện của hướng dẫn điều trị; a là các đầu, b là các cuối của cùng một dữ kiện.
GUIDANCE = {
    "AVOID_IN": lambda a, b, d: f"Không dùng {a} trong {b}" + (f" ({d['ly_do']})" if d.get("ly_do") else ""),
    "RECOMMENDED_FOR": lambda a, b, d: f"{a} trong {b}: {d.get('vai_tro', 'được dùng')}" + (f", liều {d['lieu']}" if d.get("lieu") else ""),
    "DOSE_LIMIT": lambda a, b, d: f"Liều tối đa của {a} trong {b}: {d['lieu_toi_da']}",
    "CAUTION_IN": lambda a, b, d: f"Tránh dùng {a} trong {b} khi {d['dieu_kien']}",
    "DIAGNOSED_BY": lambda a, b, d: f"Xét nghiệm chẩn đoán {a}: {b}, {d['thoi_diem']}",
    "MONITORED_BY": lambda a, b, d: f"{a}" + (f" ({d['dieu_kien']})" if d.get("dieu_kien") else "") + f": theo dõi {b} {d.get('tan_suat', '')}".rstrip(),
    "LAB_THRESHOLD": lambda a, b, d: f"{a}, xét nghiệm {b}: {d['nguong']} là {d['y_nghia']}",
    "WARNING_SIGN": lambda a, b, d: f"Dấu hiệu cảnh báo của {a}: {b}",
    "SEVERE_SIGN": lambda a, b, d: f"Dấu hiệu {a} nặng: {b}",
    "ADMISSION_RISK": lambda a, b, d: f"{a}: xem xét nhập viện khi {b}",
}


def guidance(edges, relations=None):
    """Mỗi dữ kiện một dòng (gộp các đầu, các cuối của cùng một câu trích), kèm đối tượng và câu trích."""
    groups = {}
    for start, end, data in edges:
        if relations and data["relation"] not in relations:
            continue
        starts, ends, _ = groups.setdefault((data["relation"], data["passage"], data["quote"]), ([], [], data))
        starts += [name_of(start)] if name_of(start) not in starts else []
        ends += [name_of(end)] if name_of(end) not in ends else []
    facts = []
    for (relation, _, quote), (starts, ends, data) in groups.items():
        text = GUIDANCE[relation](", ".join(starts), ", ".join(ends), data)
        names = library.AUDIENCES if data.get("library") else kg.AUDIENCES
        audience = f" [mục dành cho {names[data['audience']]}]" if data.get("audience") in names else ""
        facts.append(fact(f"{text}{audience}. Trích: “{quote}”", data["source"]))
    return facts


def medicine(entity):
    return SimpleNamespace(key=entity["label"], name=entity["label"], nodes=entity["nodes"], routes=set())


def name_of(node):
    data = kg.graph().nodes[node]
    return data.get("label") or data.get("name") or node


# ---------- Hàm tra ----------

def bhyt(entity, facility):
    rows = []
    for node in sorted(kg.whole(entity["nodes"]) or entity["nodes"]):
        rows += [data for _, _, data in kg.graph().out_edges(node, data=True) if data["relation"] == "BHYT_COVERED"]
    if not rows:
        return [fact(f"{entity['label']} không có trong danh mục thuốc BHYT (TT 20/2022/TT-BYT, Phụ lục I): quỹ BHYT không thanh toán theo danh mục này.", kg.DOCUMENTS["doc:TT20"])]
    place = knowledge.FACILITIES[facility]
    return [fact(f"{data['name']} ({data['route']}) thuộc danh mục thuốc BHYT; {'được' if data['facilities'].get(facility) else 'không được'} thanh toán tại {place}."
                 + (f" Ghi chú: {data['note']}" if data["note"] else "") + (" Thuốc có dấu * phải hội chẩn trước khi dùng (trừ cấp cứu)." if data["consultation"] else ""),
                 data["source"]) for data in rows]


# severity và interactions_between chép nguyên từ ai_service/review.py (bước 4 giám định, repo Vinmec).

def severity(row, matched):
    """Dòng "hỗn hợp" của Bảng 3.2: hoạt chất in đậm là chống chỉ định có điều kiện."""
    level = row["muc_do"]
    if level != "hon_hop":
        return level
    bold = {column: knowledge.bold_segments(row.get(f"thuoc_{column}_danh_dau")) for column in (1, 2)}
    marked = any(normalize(side["origin"] or side["text"]) in segment for column, side in matched for segment in bold[column])
    return "co_dieu_kien" if marked else "tuyet_doi"


def interactions_between(first, second):
    forward, backward = kg.contraindications(first, second), kg.contraindications(second, first)
    # Mỗi quy tắc tính một lần, ưu tiên chiều thuốc thứ nhất đứng vế 1 như thứ tự trong văn bản.
    found = [(forward[key], first, second) if key in forward else (backward[key], second, first) for key in sorted({*forward, *backward})]
    # Bảng 3.1 chi tiết theo từng hoạt chất; Bảng 3.2 và cặp QT chỉ dùng khi cặp này không có ở Bảng 3.1.
    specific = [item for item in found if item[0][0]["table"] == "3.1"]
    results = []
    for (data, left, left_note, right, right_note), a, b in specific or found:
        level = severity(data["row"], [(1, left), (2, right)])
        results.append({
            "id": f"{data['table']}-{data['stt']}-{a.key}-{b.key}", "medicineKeys": [a.key, b.key], "medicines": [a.name, b.name],
            "matched": [left["text"], right["text"]], "table": data["table"], "stt": data["stt"], "level": level,
            "conditional": level == "co_dieu_kien", "status": "danger",
            "mechanism": data["row"]["co_che"], "effect": data["row"]["hau_qua"], "management": data["row"]["xu_tri"],
            "page": data["page"], "reference": data["source"],
            "notes": [note for note in (left_note, right_note) if note] + (["Cặp thuốc kéo dài khoảng QT (chú thích 4, Bảng 3.2)."] if data["table"] == "QT" else []),
        })
    return results


def interaction(first, second):
    found = interactions_between(medicine(first), medicine(second))
    if not found:
        return [fact(f"Không có cặp {first['label']} – {second['label']} trong danh mục chống chỉ định phối hợp của QĐ 5948. "
                     "Văn bản này chỉ liệt kê cặp chống chỉ định, nên điều này không có nghĩa là phối hợp chắc chắn an toàn.", "QĐ 5948/QĐ-BYT")]
    return [fact(f"{first['label']} và {second['label']}: {LEVELS.get(item['level'], item['level'])}. Hậu quả: {item['effect']} Xử trí: {item['management']} {' '.join(item['notes'])}",
                 item["reference"]) for item in found]


def partners(entity):
    built, found = kg.graph(), []
    for node, _ in kg.endpoints(medicine(entity)):
        for source, target, data in [*built.out_edges(node, data=True), *built.in_edges(node, data=True)]:
            if data["relation"] == "CONTRAINDICATED_WITH":
                other = target if source == node else source
                found.append(fact(f"{entity['label']} chống chỉ định phối hợp với {name_of(other)}: {data['row']['hau_qua']}", data["source"]))
    unique = list({item["text"]: item for item in found}.values())
    if not unique:
        return [fact(f"{entity['label']} không có cặp nào trong danh mục chống chỉ định phối hợp của QĐ 5948 (không có nghĩa là không có tương tác).", "QĐ 5948/QĐ-BYT")]
    extra = [fact(f"{entity['label']} còn {len(unique) - PARTNER_LIMIT} cặp chống chỉ định khác trong QĐ 5948.", "QĐ 5948/QĐ-BYT")] if len(unique) > PARTNER_LIMIT else []
    return unique[:PARTNER_LIMIT] + extra


def indications(entity):
    facts = [fact(f"Chỉ định của {data['title']} theo Dược thư: {data['indications']}", data["name"]) for _, data in kg.monographs(entity["nodes"])]
    facts += [fact(f"{entity['label']} có chỉ định “{data['indication']}” ({code} {icd10().get(code, '')}): “{data['quote']}”", data["source"])
              for code, data in kg.indications(kg.whole(entity["nodes"]))]
    facts += leaflet(entity, limit=1, quiet=True)
    facts += guidance(kg.drug_guidance(entity["nodes"]), ("RECOMMENDED_FOR", "DOSE_LIMIT"))
    return facts or [fact(f"Chưa có dữ liệu chỉ định của {entity['label']} (không có chuyên luận Dược thư, tờ HDSD hay chỉ định đã duyệt); không kết luận được là không có chỉ định.", LOOKUP)]


def contraindications(entity):
    facts = [fact(f"Chống chỉ định của {data['title']} theo Dược thư: {data['contraindications']}", data["name"]) for _, data in kg.monographs(entity["nodes"])]
    facts = facts or [fact(f"Chưa có chuyên luận Dược thư 2023 của {entity['label']} trong dữ liệu nên chưa có thông tin chống chỉ định theo bệnh lý.", LOOKUP)]
    return facts + guidance(kg.drug_guidance(entity["nodes"]), ("AVOID_IN", "CAUTION_IN"))


def leaflet(entity, limit=2, quiet=False):
    built = kg.graph()
    products = [product for product in kg.products_of(kg.whole(entity["nodes"])) if built.nodes[product]["leaflet"]]
    texts = {}
    for product in products:
        texts.setdefault(built.nodes[product]["leaflet"], built.nodes[product])
    facts = [fact(f"Tờ HDSD {data['name']} (hoạt chất {data['ingredient']}): {text}", f"Tờ HDSD {data['name']}") for text, data in list(texts.items())[:limit]]
    return facts or ([] if quiet else [fact(f"Chưa có tờ HDSD của {entity['label']} trong dữ liệu.", LOOKUP)])


def duration(entity):
    built, facts = kg.graph(), []
    for product in kg.products_of(kg.whole(entity["nodes"]))[:1]:
        data = built.nodes[product]
        facts.append(fact(f"Thời gian dùng {data['ingredient']} (theo HDSD/HDĐT của BYT): {data['duration']}", kg.DOCUMENTS["doc:HDSD"]))
        facts.append(fact(f"Thời gian kê đơn {data['ingredient']} theo TT 26/2025: {data['prescribing']}", kg.DOCUMENTS["doc:HDSD"]))
    return facts or [fact(f"Chưa có thông tin thời gian dùng của {entity['label']} trong danh mục thuốc.", LOOKUP)]


def members(entity):
    built, names = kg.graph(), {}
    for group in sorted(entity["nodes"]):
        for source, _, data in built.in_edges(group, data=True):
            if data["relation"] == "MEMBER_OF":
                names.setdefault(name_of(source), built.nodes[group]["name"])
    if not names:
        return [fact(f"Không có danh sách thành viên của nhóm {entity['label']} trong QĐ 5948.", "QĐ 5948/QĐ-BYT, Bảng 3.2")]
    group = next(iter(names.values()))
    listed = sorted(names)[:MEMBER_LIMIT]
    return [fact(f"Nhóm “{group}” trong Bảng 3.2 gồm: {', '.join(listed)}" + (f" và {len(names) - MEMBER_LIMIT} hoạt chất khác." if len(names) > MEMBER_LIMIT else "."), "QĐ 5948/QĐ-BYT, Bảng 3.2")]


def condition(entity):
    """Tên bệnh, mã ICD và việc có được kê đơn ngoại trú đến 90 ngày (PL VII TT 26/2025)."""
    built, facts = kg.graph(), []
    if entity["kind"] == "condition":
        facts.append(fact(f"Các mã ICD-10 có tên khớp “{entity['label']}”: " + "; ".join(f"{code} {icd10()[code]}" for code in entity["codes"]) + ".", "Danh mục ICD-10 của ứng dụng"))
    for code in entity["codes"]:
        if entity["kind"] == "icd":
            facts.append(fact(f"Mã {code}: {icd10()[code]}.", "Danh mục ICD-10 của ứng dụng"))
        groups = kg.long_term(code)
        facts += long_term_facts(code, groups)
        if not groups and entity["kind"] == "icd":
            facts.append(fact(f"{code} không thuộc danh mục bệnh được kê đơn ngoại trú trên 30 ngày (PL VII TT 26/2025): mỗi lần kê tối đa 30 ngày.", kg.DOCUMENTS["doc:TT26"]))
    return facts


def long_term_facts(code, groups):
    built, facts = kg.graph(), []
    for node, edge, status in groups:
        data = built.nodes[node]
        text = {
            "covered": f"{code} thuộc bệnh “{data['name']}” ({data['codes']}), được kê đơn ngoại trú trên 30 ngày, tối đa 90 ngày.",
            "excluded": f"{code} bị loại trừ khỏi mục “{data['name']}” ({data['codes']}): không được kê đơn trên 30 ngày theo mục này.",
            "partial": f"Chỉ một số mã con của {code} thuộc bệnh “{data['name']}” ({data['codes']}) được kê đơn ngoại trú đến 90 ngày; cần mã chi tiết.",
        }[status]
        facts.append(fact(text, edge["source"]))
    return facts


def drugs_for(entity):
    """Thuốc theo hướng dẫn điều trị của Bộ Y tế (được dùng, không dùng), rồi thuốc có chỉ định đã duyệt cho mã (kể cả mã con)."""
    built = kg.graph()
    facts = guidance(kg.guideline_facts(kg.diseases_for(entity["codes"])), ("RECOMMENDED_FOR", "DOSE_LIMIT", "AVOID_IN", "CAUTION_IN"))
    for code in entity["codes"]:
        for node in built:
            if node.startswith("icd:") and (node[4:] == code or node[4:].startswith(code + ".") or (len(node[4:]) > 3 and code == node[4:7])):
                for source, _, data in built.in_edges(node, data=True):
                    if data["relation"] == "INDICATED_FOR":
                        facts.append(fact(f"{name_of(source)} có chỉ định {node[4:]} ({data['indication']}): “{data['quote']}”", data["source"]))
    unique = list({item["text"]: item for item in facts}.values())
    return unique[:MEMBER_LIMIT] or [fact(f"Chưa có chỉ định đã được dược sĩ duyệt cho {entity['label']}; dữ liệu chưa đủ để liệt kê thuốc điều trị.", LOOKUP)]


CHAPTER_LIMIT = 8


def chapter_fact(node):
    """Một bài của thư viện hướng dẫn: văn bản, tên bài, đối tượng, trang, lưu ý."""
    data = kg.graph().nodes[node]
    audience = f" [dành cho {library.AUDIENCES[data['audience']]}]" if data.get("audience") else ""
    note = f" Lưu ý: {data['note']}" if data["status"] == "nap_luu_y" and data.get("note") else ""
    return fact(f"Hướng dẫn của Bộ Y tế cho bệnh này: {data['source']}{audience} (mã bài {node}, tra đoạn bằng tra_huong_dan).{note}", data["source"])


def guideline(entity):
    """Dữ kiện hướng dẫn điều trị của bệnh (thuốc, xét nghiệm, ngưỡng, dấu hiệu, nhập viện) và các bài hướng dẫn có trong thư viện."""
    built, diseases = kg.graph(), kg.diseases_for(entity["codes"])
    chapters = kg.chapters_for(entity["codes"])
    if not diseases and not chapters:
        return [fact(f"Chưa có hướng dẫn chẩn đoán, điều trị của Bộ Y tế cho {entity['label']} trong dữ liệu "
                     f"({len(library.documents()) + 1} văn bản, xem danh mục thư viện hướng dẫn).", LOOKUP)]
    facts = []
    for node in diseases:
        for _, doc, data in built.out_edges(node, data=True):
            if data["relation"] == "HAS_GUIDELINE":
                info = built.nodes[doc]
                facts.append(fact(f"{built.nodes[node]['name']} ({', '.join(kg.codes_of([node]))}): QĐ {info['number']} ngày {info['issued']}, {info['title']}.", info["name"]))
    facts += [chapter_fact(node) for node in chapters[:CHAPTER_LIMIT]]
    if len(chapters) > CHAPTER_LIMIT:
        facts.append(fact(f"Còn {len(chapters) - CHAPTER_LIMIT} bài hướng dẫn khác có mã này trong thư viện.", LOOKUP))
    return facts + guidance(kg.guideline_facts(diseases))


def scope_of(query):
    """Phạm vi tìm đoạn theo bệnh nêu trong câu: tên bệnh có dữ kiện (QĐ 2760) hoặc mã ICD (các bài có mã đó)."""
    codes = [code for code in CODE.findall(query.upper()) if code in icd10()]
    diseases = kg.disease_named(query)
    return (["qd2760"] if diseases else []), kg.chapters_for(codes) if codes else []


def passage_fact(row):
    """Một đoạn hướng dẫn kèm tên mục, đối tượng, sửa đổi, lưu ý của bài và nguồn trang."""
    built = kg.graph()
    names = kg.AUDIENCES if row["doc"] == "qd2760" else library.AUDIENCES
    audience = f", mục dành cho {names[row['audience']]}" if row["audience"] in names else ""
    if row["kind"] == "hinh":
        how = "chữ trong sơ đồ do máy đọc, chưa đối chiếu ảnh gốc" if row["figure_source"].startswith("Chữ trong sơ đồ do máy") else "do AI đọc ảnh, cần đối chiếu bản gốc"
        label = f"Mô tả sơ đồ “{row['title']}” ({how})"
    else:
        label = f"Mục “{row['path'].split(' › ')[-1]}”"
    note = f" Lưu ý: {row['note']}" if row["note"] else ""
    amended = f" (đoạn đã sửa đổi theo {row['amended']})" if row["amended"] else ""
    chapter = built.nodes[row["chapter"]] if row["chapter"] in built else None
    if chapter and chapter["status"] == "nap_luu_y" and chapter.get("note"):
        note += f" Lưu ý của bài: {chapter['note']}"
    return fact(f"{label}{audience}{amended}: {row['text']}{note}", row["source"])


def guideline_text(query, limit=5):
    """Đoạn văn trong hướng dẫn điều trị khớp từ khóa; câu có tên bệnh hoặc mã ICD thì tìm trong hướng dẫn của bệnh đó trước."""
    documents, chapters = scope_of(query)
    found = kg.search_passages(query, limit, documents, chapters) if documents or chapters else []
    found = found or kg.search_passages(query, limit)
    facts = [passage_fact(row) for row in library.passages(found)]
    return facts or [fact(f"Không tìm thấy đoạn nào trong hướng dẫn điều trị khớp “{query}”.", LOOKUP)]


# Tên hàm → (mô tả cho agent, loại tên nhận, hàm). "pair" cần hai tên thuốc.
TOOLS = {
    "bhyt": ("Thuốc có trong danh mục BHYT không, đường dùng, hạng cơ sở được thanh toán, điều kiện/tỷ lệ (TT 20/2022).", "drug"),
    "tuong_tac_cap": ("Hai thuốc có thuộc cặp chống chỉ định phối hợp không (QĐ 5948). Cần subject và other.", "pair"),
    "tuong_tac_cua_thuoc": ("Các thuốc chống chỉ định phối hợp với một thuốc (QĐ 5948).", "drug"),
    "chi_dinh": ("Chỉ định của thuốc theo Dược thư 2023, tờ HDSD và chỉ định đã duyệt.", "drug"),
    "chong_chi_dinh": ("Chống chỉ định theo bệnh lý/đối tượng của thuốc theo Dược thư 2023.", "drug"),
    "to_hdsd": ("Toàn văn tờ HDSD trong dữ liệu (có thể có liều, cách dùng).", "drug"),
    "thoi_gian_dung": ("Thời gian dùng và thời gian kê đơn tối đa (TT 26/2025) của thuốc.", "drug"),
    "thanh_vien_nhom": ("Các hoạt chất thuộc một nhóm thuốc trong QĐ 5948 (ví dụ NSAID, IMAO, statin).", "class"),
    "benh": ("Mã ICD-10 của một bệnh, và bệnh có được kê đơn ngoại trú đến 90 ngày không (PL VII TT 26/2025).", "condition"),
    "thuoc_cho_benh": ("Thuốc dùng, không dùng cho một bệnh theo hướng dẫn điều trị của Bộ Y tế, và thuốc có chỉ định đã được dược sĩ duyệt cho bệnh hoặc mã ICD.", "condition"),
    "huong_dan_benh": ("Hướng dẫn chẩn đoán, điều trị của Bộ Y tế cho một bệnh: các bài hướng dẫn có trong thư viện (29 văn bản: nội khoa, nhi, sản, ung bướu, huyết học, hồi sức, tâm thần, da liễu, mắt…) và dữ kiện đã trích (thuốc dùng, không dùng, liều, xét nghiệm, ngưỡng, dấu hiệu cảnh báo; hiện có sốt xuất huyết Dengue, QĐ 2760).", "condition"),
    "tra_huong_dan": ("Tìm đoạn văn trong hướng dẫn điều trị của Bộ Y tế theo từ khóa, gồm cả mô tả các sơ đồ (ví dụ “truyền dịch sốc sốt xuất huyết người lớn”, “metformin mức lọc cầu thận”, “liều adrenalin phản vệ trẻ em”). subject là cụm từ khóa ngắn, nên có tên bệnh hoặc mã ICD để tìm đúng hướng dẫn.", "text"),
}


def run(tool, subject, other="", facility="hang_dac_biet_va_hang_I"):
    """Chạy một hàm tra; trả (danh sách dữ kiện, tên đã nhận). Tên không nhận ra hoặc sai loại cũng thành dữ kiện để agent biết."""
    if tool not in TOOLS:
        return [fact(f"Không có hàm tra “{tool}”.", LOOKUP)], []
    kind = TOOLS[tool][1]
    if kind == "text":
        return guideline_text(subject), [subject]
    entity = resolve(subject)
    if entity is None:
        return unresolved(subject), []
    if kind in ("drug", "pair") and entity["kind"] == "class" and tool != "tuong_tac_cap":
        return members(entity), [entity["label"]]
    expected = {"drug": ("drug",), "pair": ("drug", "class"), "class": ("class",), "condition": ("icd", "condition")}[kind]
    if entity["kind"] not in expected:
        return [fact(f"“{subject}” được nhận là {'nhóm thuốc' if entity['kind'] == 'class' else 'bệnh/mã ICD' if entity['kind'] in ('icd', 'condition') else 'thuốc'}, không dùng được cho hàm {tool}.", LOOKUP)], [entity["label"]]
    if kind == "pair":
        second = resolve(other)
        if second is None:
            return unresolved(other), [entity["label"]]
        if second["kind"] not in ("drug", "class"):
            return [fact(f"“{other}” không phải tên thuốc hay nhóm thuốc.", LOOKUP)], [entity["label"]]
        # Một vế là nhóm thuốc vẫn tra được: cạnh QĐ 5948 nối thẳng tới nút nhóm.
        return interaction(entity, second), [entity["label"], second["label"]]
    handler = {"bhyt": lambda: bhyt(entity, facility), "tuong_tac_cua_thuoc": lambda: partners(entity), "chi_dinh": lambda: indications(entity),
               "chong_chi_dinh": lambda: contraindications(entity), "to_hdsd": lambda: leaflet(entity), "thoi_gian_dung": lambda: duration(entity),
               "thanh_vien_nhom": lambda: members(entity), "benh": lambda: condition(entity), "thuoc_cho_benh": lambda: drugs_for(entity),
               "huong_dan_benh": lambda: guideline(entity)}[tool]
    return handler(), [entity["label"]]
