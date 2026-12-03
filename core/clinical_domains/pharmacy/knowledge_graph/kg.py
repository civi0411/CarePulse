"""Đồ thị tri thức cho dược sĩ, dựng trong RAM (NetworkX MultiDiGraph) từ các file JSON trong data/pharmacist/kg/datasets.

Nút (node_type) và quy ước ID:
- Drug "drug:<khóa chuẩn của hoạt chất>"; Combination "combo:<khóa>+<khóa>" (thuốc phối hợp, nối HAS_COMPONENT tới Drug)
- Product "product:<mã OH>" (biệt dược, thuộc tính leaflet là tờ HDSD); DrugClass "class:…" (nhóm thuốc ở Bảng 3.2, cặp QT)
- Monograph "dtqg:<chuyên luận>" (chuyên luận Dược thư QG 2023: chỉ định, chống chỉ định theo hoạt chất)
- LongTermCondition "pl7:<mã TT>" (bệnh PL VII), Condition "icd:<mã>", Document "doc:<văn bản>"
Cạnh (relation): CONTAINS Product → Drug|Combination; MEMBER_OF Drug|Combination → DrugClass (kèm điều kiện đường dùng);
CONTRAINDICATED_WITH vế 1 → vế 2 (QĐ 5948, đối xứng nên truy vấn xét cả hai chiều); BHYT_COVERED Drug|Combination → TT 20/2022;
HAS_MONOGRAPH Product → Monograph (chỉ thuốc có chuyên luận; dòng "cần kiểm chứng" không nạp);
LONG_TERM_ELIGIBLE pl7 → TT 26/2025 và COVERS_ICD pl7 → Condition; INDICATED_FOR Drug|Combination → Condition (chỉ định
trong tờ HDSD, chỉ mục dược sĩ đã duyệt). Mọi cạnh dữ kiện có "source" (văn bản, STT, trang).

Hướng dẫn chẩn đoán, điều trị của Bộ Y tế (GUIDELINES, hiện có QĐ 2760 sốt xuất huyết Dengue) gồm hai lớp:
- Toàn văn: Document ← PART_OF ← Section "qd2760:m017" (mục, có mục cha, đối tượng) ← IN_SECTION ← Passage "qd2760:m017.9"
  (đoạn văn, bảng, mô tả sơ đồ; có trang in và trang PDF). File do scripts/pharmacy_kg/clean_ocr.py tạo từ bản OCR.
- Dữ kiện: Disease "disease:<khóa>" (COVERS_ICD tới mã ICD, HAS_GUIDELINE tới văn bản), LabTest "lab:<khóa>" (cùng khóa xét
  nghiệm của patient.py bên repo Vinmec), ClinicalSign "sign:…", RiskFactor "risk:…", nối bằng các quan hệ trong FACT_RELATIONS. Mỗi cạnh
  dữ kiện có "passage" (mã đoạn nguồn), "quote" (câu nguyên văn, phải có trong đoạn đó) và "audience" (đối tượng của mục).

Thư viện hướng dẫn (library.py, 29 văn bản của Bộ Y tế tách thành bài): Document "doc:<mã>" và GuidelineChapter
"<mã văn bản>:<bài>" (tên bài, đối tượng, trạng thái nạp, trang), COVERS_ICD tới mã ICD, REPLACED_BY từ bài không nạp tới bài
thay thế. Toàn văn của thư viện và của QĐ 2760 được tìm qua chỉ mục SQLite trên đĩa (search_passages), không nạp vào RAM.

Mỗi tên hoạt chất được ghi vào chỉ mục graph.graph["aliases"] theo mọi khóa của knowledge.identity, nên một tên trong
y lệnh tìm được đúng nút theo cùng quy tắc khớp chính xác. Số cạnh phải khớp số liệu ghi trong phần đầu từng văn bản;
lệch thì báo lỗi, không dùng đồ thị thiếu.
"""
import json
import re
from collections import Counter
from functools import lru_cache

import networkx as nx

from core.clinical_domains.pharmacy.knowledge_graph import knowledge, library
from core.clinical_domains.pharmacy.knowledge_graph.base import RESOURCES_ROOT, icd10, leading_words, normalize

# Cạnh chỉ định do ai_service/indications.py (repo Vinmec, LLM) rút từ tờ HDSD; chỉ nạp mục dược sĩ đã duyệt.
INDICATIONS_PATH = RESOURCES_ROOT / "indications.json"

DOCUMENTS = {
    "doc:TT20": "TT 20/2022/TT-BYT, Phụ lục I",
    "doc:QD5948": "QĐ 5948/QĐ-BYT",
    "doc:TT26": "TT 26/2025/TT-BYT, Phụ lục VII",
    "doc:HDSD": "Danh mục thuốc và thông tin HDSD (dược sĩ tổng hợp)",
    "doc:QD2760": "QĐ 2760/QĐ-BYT",
}
# (toàn văn, dữ kiện) của từng hướng dẫn điều trị trong data/pharmacist/kg/datasets.
GUIDELINES = (("HD_SXH_Dengue_QD2760.json", "Du_kien_SXH_Dengue.json"),)
# Quan hệ dữ kiện của hướng dẫn điều trị: (đầu → cuối, nghĩa).
FACT_RELATIONS = {
    "AVOID_IN": "thuốc → bệnh: không dùng",
    "RECOMMENDED_FOR": "thuốc → bệnh: thuốc được dùng, kèm liều",
    "DOSE_LIMIT": "thuốc → bệnh: liều tối đa",
    "CAUTION_IN": "thuốc → bệnh: tránh dùng khi có điều kiện",
    "DIAGNOSED_BY": "bệnh → xét nghiệm chẩn đoán",
    "MONITORED_BY": "bệnh → xét nghiệm theo dõi",
    "LAB_THRESHOLD": "bệnh → ngưỡng xét nghiệm và ý nghĩa",
    "WARNING_SIGN": "bệnh → dấu hiệu cảnh báo",
    "SEVERE_SIGN": "bệnh → dấu hiệu nặng",
    "ADMISSION_RISK": "bệnh → yếu tố cần xem xét nhập viện",
}
AUDIENCES = {"tre_em": "trẻ em < 16 tuổi", "thieu_nien": "trẻ 13 - 16 tuổi", "nguoi_lon": "người lớn ≥ 16 tuổi",
             "pnct": "phụ nữ có thai", "so_sinh": "trẻ sinh từ mẹ bị SXHD"}
DTQG = "Dược thư Quốc gia Việt Nam 2023"


class KnowledgeGraphError(RuntimeError):
    pass


def ingredient(graph, name):
    """Nút Drug của một thành phần; tên trong ngoặc ("Paracetamol (acetaminophen)") là tên khác của cùng nút."""
    main = " ".join(re.sub(r"\([^()]*\)", " ", name).split()).strip(" .,;*")
    # Khóa ngắn nhất (đã bỏ muối, đuôi "e", phụ âm đôi) làm ID để các cách viết khác nhau về cùng một nút.
    node = "drug:" + min(knowledge.keys(main), key=lambda key: (len(key), key))
    if node not in graph:
        graph.add_node(node, node_type="Drug", name=main)
    for alias in knowledge.identity([name]):
        graph.graph["aliases"].setdefault(alias, set()).add(node)
    return node


def subject(graph, names):
    """Nút cho một hoạt chất đơn hoặc thuốc phối hợp (Combination nối tới từng thành phần)."""
    parts = list(dict.fromkeys(ingredient(graph, name) for name in names if name.strip()))
    if len(parts) == 1:
        return parts[0]
    node = "combo:" + "+".join(sorted(part[5:] for part in parts))
    if node not in graph:
        graph.add_node(node, node_type="Combination", name=" + ".join(names))
        for part in parts:
            graph.add_edge(node, part, key=part, relation="HAS_COMPONENT")
        graph.graph["combos"][node] = frozenset(parts)
    return node


def split_names(text):
    return [part for part in re.split(r"\s*\+\s*", re.sub(r"\(\*\)|\*", " ", text)) if part.strip()]


def load_leaflets(graph):
    graph.add_node("doc:HDSD", node_type="Document", name=DOCUMENTS["doc:HDSD"])
    index = graph.graph["leaflets"]
    for row in knowledge.load("Danh_muc_thuoc_va_HDSD.json")["danh_muc"]:
        node = f"product:{row['ma_oh']}"
        leaflet = row["thong_tin_to_HDSD"].strip()
        # Mã ICD gợi ý (cột H) chỉ dùng để đối chiếu khi dược sĩ duyệt chỉ định, không phải dữ kiện.
        graph.add_node(node, node_type="Product", name=row["ten_thuoc"], ingredient=row["hoat_chat"], leaflet=leaflet,
                       duration=row["thoi_gian_dung"], prescribing=row["thoi_gian_ke_don_TT26"], icd_suggestions=row["ma_icd10_goi_y"])
        graph.add_edge(node, subject(graph, split_names(row["hoat_chat"])), key="contains", relation="CONTAINS", source=DOCUMENTS["doc:HDSD"])
        if row["chuyen_luan_DTQG"]:
            title = row["chuyen_luan_DTQG"]
            monograph = f"dtqg:{knowledge.plain(title)}"
            graph.add_node(monograph, node_type="Monograph", name=f"{DTQG}, chuyên luận {title}", title=title,
                           indications=row["chi_dinh_hoat_chat"], contraindications=row["chong_chi_dinh_hoat_chat"])
            graph.add_edge(node, monograph, key="dtqg", relation="HAS_MONOGRAPH", source=f"{DTQG}, chuyên luận {title}")
        if leaflet:
            index["product"][knowledge.plain(row["ten_thuoc"])] = node
            index["brand"].setdefault(normalize(leading_words(row["ten_thuoc"])), []).append(node)
            index["ingredient"].setdefault(knowledge.plain(row["hoat_chat"]), []).append(node)
        # Tên biệt dược để nhận ra trong câu hỏi: cả cụm ("nexium mups") và từ đầu ("nexium") nếu từ đó chỉ thuộc một hoạt chất.
        brand = normalize(leading_words(row["ten_thuoc"]))
        for name in {brand, brand.split(" ")[0]}:
            if len(name) >= 4:
                graph.graph["brands"].setdefault(name, set()).add(node)


def side_slot(graph, rule, column, sides, order):
    """Đầu mút của một vế: chính nút hoạt chất khi vế chỉ có một mục, hoặc nút nhóm nối MEMBER_OF từ các thành viên."""
    if len(sides) == 1:
        side = sides[0]
        return subject(graph, side.parts), {"text": side.text, "route": side.route, "origin": side.origin, "index": 0}
    node = f"class:{rule.table}-{rule.stt}-{order}-{column}"
    graph.add_node(node, node_type="DrugClass", name=rule.row[f"thuoc_{column}"] if rule.table != "QT" else f"Thuốc kéo dài QT phối hợp với {rule.left[0].text}")
    for index, side in enumerate(sides):
        graph.add_edge(subject(graph, side.parts), node, key=f"member:{index}", relation="MEMBER_OF",
                       text=side.text, route=side.route, origin=side.origin, index=index)
    return node, None


def load_interactions(graph):
    graph.add_node("doc:QD5948", node_type="Document", name=DOCUMENTS["doc:QD5948"])
    for order, rule in enumerate(knowledge.interaction_rules()):
        (left, left_side), (right, right_side) = (side_slot(graph, rule, column, sides, order) for column, sides in ((1, rule.left), (2, rule.right)))
        table = "3.2" if rule.table == "QT" else rule.table
        graph.add_edge(left, right, key=f"{order:04d}", relation="CONTRAINDICATED_WITH", table=rule.table, stt=rule.stt,
                       page=rule.page, row=rule.row, left=left_side, right=right_side,
                       source=f"QĐ 5948/QĐ-BYT, Bảng {table}, STT {rule.stt}, trang {rule.page}")


def load_insurance(graph):
    data = knowledge.load("Danh_muc_BHYT.json")
    graph.add_node("doc:TT20", node_type="Document", name=DOCUMENTS["doc:TT20"], number=data["so_hieu"].replace("Số:", "").strip())
    for order, row in enumerate(data["danh_muc"]):
        routes = {normalize(part) for part in row["duong_dung_dang_dung"].split(",") if part.strip()}
        graph.add_edge(subject(graph, split_names(row["ten_hoat_chat"])), "doc:TT20", key=f"{order:04d}", relation="BHYT_COVERED",
                       order=order, stt=row["stt"], name=row["ten_hoat_chat"], route=row["duong_dung_dang_dung"], routes=routes,
                       facilities=row["hang_benh_vien"], note=row["ghi_chu"].strip(), group=row["nhom"], page=row["trang"],
                       consultation="*" in row["ten_hoat_chat"], source=f"{DOCUMENTS['doc:TT20']}, STT {row['stt']}, trang {row['trang']}")


ICD_CODE = r"[A-Z]\d{2}(?:\.\d+)?"


def code_range(start, end):
    """"E10" đến "E14" → E10…E14; "F11.2" đến "F11.9" → F11.2…F11.9; dạng khác giữ hai đầu."""
    if len(start) == len(end) == 3 and start[0] == end[0]:
        return [f"{start[0]}{number:02d}" for number in range(int(start[1:]), int(end[1:]) + 1)]
    if start[:4] == end[:4] and len(start) == len(end) == 5:
        return [f"{start[:4]}{number}" for number in range(int(start[4]), int(end[4]) + 1)]
    return [start, end]


def pl7_codes(text):
    """Mã thuộc và mã loại trừ của một dòng PL VII: "E10 - E14 (trừ E10.0, …)", "B20 đến B24, Z21", "L20; L30"."""
    excluded, rest = [], text
    found = re.search(r"\(\s*trừ([^)]*)\)", text)
    if found:
        excluded, rest = re.findall(ICD_CODE, found.group(1)), text[:found.start()] + text[found.end():]
    included = []
    for part in re.split(r"[,;]", rest):
        codes = re.findall(ICD_CODE, part)
        included += code_range(*codes) if len(codes) == 2 and re.search(r"-|–|đến", part) else codes
    return list(dict.fromkeys(included)), excluded


def load_long_term(graph):
    graph.add_node("doc:TT26", node_type="Document", name=DOCUMENTS["doc:TT26"])
    for row in knowledge.load("Danh_muc_benh.json")["danh_muc"]:
        node = f"pl7:{row['ma_tt']}"
        covers, excluded = pl7_codes(row["ma_icd10"])
        graph.add_node(node, node_type="LongTermCondition", name=row["danh_muc_benh"], codes=row["ma_icd10"], specialty=row["chuyen_khoa"],
                       covers=covers, excluded=excluded)
        graph.add_edge(node, "doc:TT26", key="pl7", relation="LONG_TERM_ELIGIBLE", page=row["trang"],
                       source=f"{DOCUMENTS['doc:TT26']}, mục {row['ma_tt']}, trang {row['trang']}")
        for code in covers:
            graph.add_node(f"icd:{code}", node_type="Condition", name=code)
            graph.add_edge(node, f"icd:{code}", key="covers", relation="COVERS_ICD")


def long_term(code):
    """Các mục PL VII liên quan tới một mã: (nút, dữ kiện cạnh, trạng thái) với trạng thái "covered" (mã hoặc mã cha thuộc mục),
    "excluded" (mục ghi "trừ" mã này) hoặc "partial" (chỉ một số mã con thuộc mục)."""
    built, found = graph(), []
    within = lambda value, codes: any(value == item or value.startswith(item + ".") for item in codes)
    for node, data in built.nodes(data=True):
        if data["node_type"] != "LongTermCondition":
            continue
        if within(code, data["excluded"]):
            status = "excluded"
        elif within(code, data["covers"]):
            status = "covered"
        elif any(item.startswith(code + ".") for item in data["covers"]):
            status = "partial"
        else:
            continue
        edge = next(edge for _, _, edge in built.out_edges(node, data=True) if edge["relation"] == "LONG_TERM_ELIGIBLE")
        found.append((node, edge, status))
    return found


def load_indications(graph):
    if not INDICATIONS_PATH.exists():
        return
    for index, item in enumerate(json.loads(INDICATIONS_PATH.read_text(encoding="utf-8"))["items"]):
        code = item["icd10"]
        if item.get("status") != "approved" or code not in icd10():
            continue
        graph.add_node(f"icd:{code}", node_type="Condition", name=code, label=icd10()[code])
        graph.add_edge(subject(graph, split_names(item["ingredient"])), f"icd:{code}", key=f"ind:{index}", relation="INDICATED_FOR",
                       indication=item["indication"], quote=item["quote"], products=item["products"],
                       source=f"Tờ HDSD {item['products'][0]} (dược sĩ đã duyệt)")


def squash(text):
    return " ".join(str(text).split())


def add_diseases(graph, facts, document, source):
    """Nút Disease của file dữ kiện: HAS_GUIDELINE tới văn bản, COVERS_ICD tới mọi mã trong từ điển thuộc mã đã ghi."""
    for key, item in facts["benh"].items():
        node = f"disease:{key}"
        graph.add_node(node, node_type="Disease", name=item["ten"], aliases=item.get("ten_khac", []))
        graph.add_edge(node, document, key="guideline", relation="HAS_GUIDELINE", source=source)
        for name in [item["ten"], *item.get("ten_khac", [])]:
            graph.graph["diseases"].setdefault(normalize(name), set()).add(node)
        for code in icd10():
            if any(code == prefix_code or code.startswith(prefix_code + ".") for prefix_code in item["icd10"]):
                graph.add_node(f"icd:{code}", node_type="Condition", name=code, label=icd10()[code])
                graph.add_edge(node, f"icd:{code}", key="covers", relation="COVERS_ICD")


def add_facts(graph, facts, prefix, passage, **flags):
    """Cạnh dữ kiện của một file dữ kiện. passage(mã đoạn) trả (văn bản, đối tượng, nguồn) hoặc None khi không có đoạn đó."""
    doc = facts["van_ban"]

    def endpoint(ref):
        kind, _, value = ref.partition(":")
        if kind == "thuoc":
            return ingredient(graph, value)
        if kind == "benh" and f"disease:{value}" in graph:
            return f"disease:{value}"
        if kind == "xn" and value in facts["xet_nghiem"]:
            graph.add_node(f"lab:{value}", node_type="LabTest", name=facts["xet_nghiem"][value])
            return f"lab:{value}"
        if kind in ("dau_hieu", "yeu_to"):
            node = ("sign:" if kind == "dau_hieu" else "risk:") + normalize(value)
            graph.add_node(node, node_type="ClinicalSign" if kind == "dau_hieu" else "RiskFactor", name=value)
            return node
        raise KnowledgeGraphError(f"Dữ kiện {doc}: không hiểu đầu mút “{ref}”.")

    listed = lambda value: value if isinstance(value, list) else [value]
    for index, item in enumerate(facts["du_kien"]):
        if item["quan_he"] not in FACT_RELATIONS:
            raise KnowledgeGraphError(f"Dữ kiện {index + 1} của {doc}: quan hệ “{item['quan_he']}” chưa khai báo.")
        found = passage(item["doan"])
        # Câu trích phải có nguyên văn trong đoạn được trỏ tới: bắt lỗi gõ và lỗi mã đoạn khi file toàn văn được tạo lại.
        if found is None or squash(item["trich"]) not in squash(found[0]):
            raise KnowledgeGraphError(f"Dữ kiện {index + 1} của {doc}: câu trích không có trong đoạn {item['doan']}.")
        extra = {key: value for key, value in item.items() if key not in ("tu", "quan_he", "den", "doan", "trich")}
        for start in listed(item["tu"]):
            for end in listed(item["den"]):
                graph.add_edge(endpoint(start), endpoint(end), key=f"{prefix}:{index}", relation=item["quan_he"], quote=item["trich"],
                               passage=f"{prefix}:{item['doan']}", audience=found[1], source=found[2], **extra, **flags)


def load_guideline(graph, document, facts):
    doc = facts["van_ban"]
    prefix = doc[4:].lower()
    info = document["van_ban"]
    graph.add_node(doc, node_type="Document", name=DOCUMENTS[doc], number=info["so_hieu"], title=info["ten"], issued=info["ngay_ban_hanh"])
    sections = {item["id"]: item for item in document["muc"]}

    for item in document["muc"]:
        node = f"{prefix}:{item['id']}"
        graph.add_node(node, node_type="Section", name=item["tieu_de"], level=item["cap"], audience=item["doi_tuong"],
                       page=item["trang_in"], pdfPage=item["trang_pdf"])
        graph.add_edge(node, f"{prefix}:{item['cha']}" if item["cha"] else doc, key="part_of", relation="PART_OF")
    for item in document["doan"]:
        node = f"{prefix}:{item['id']}"
        # Trang in của phụ lục đánh lại từ 1 nên phụ lục ghi tên phụ lục và trang PDF.
        source = library.passage_source(DOCUMENTS[doc], item, library.appendix_of(sections, item["muc"]))
        graph.add_node(node, node_type="Passage", name=item.get("tieu_de") or squash(item["noi_dung"])[:80], text=item["noi_dung"],
                       kind=item["loai"], section=f"{prefix}:{item['muc']}", audience=sections[item["muc"]]["doi_tuong"],
                       page=item["trang_in"], pdfPage=item["trang_pdf"], source=source, note=item.get("luu_y", ""))
        graph.add_edge(node, f"{prefix}:{item['muc']}", key="in", relation="IN_SECTION")
    add_diseases(graph, facts, doc, DOCUMENTS[doc])

    def passage(item_id):
        node = graph.nodes.get(f"{prefix}:{item_id}")
        return (node["text"], node["audience"], node["source"]) if node and node["node_type"] == "Passage" else None

    add_facts(graph, facts, prefix, passage)


def load_library(graph):
    """Thư viện hướng dẫn (library): mỗi văn bản một nút Document, mỗi bài một nút GuidelineChapter (PART_OF văn bản); bài đang
    dùng nối COVERS_ICD tới mã ICD (mã 3 ký tự mở rộng ra các mã con trong từ điển); bài không nạp nối REPLACED_BY tới bài thay thế.
    Toàn văn ở chỉ mục SQLite của library, không nằm trong đồ thị."""
    children = {}
    for code in icd10():
        children.setdefault(code[:3], []).append(code)
    index = graph.graph["chapters_by_code"]
    for code, entry in library.documents().items():
        document = f"doc:{code}"
        graph.add_node(document, node_type="Document", name=library.document_name(entry), number=entry["so_hieu"], title=entry["ten"],
                       issued=entry["ngay_ban_hanh"], specialty=entry["chuyen_khoa"], amendedBy=[item["nguon"] for item in entry.get("sua_doi", [])])
    for node, item in library.chapters().items():
        entry = library.documents()[item["van_ban"]]
        issued = "/".join(reversed(entry["ngay_ban_hanh"].split("/")))
        graph.add_node(node, node_type="GuidelineChapter", name=item["tieu_de"], group=item["chuong"], codes=item["icd10"],
                       audience=item["doi_tuong"] or entry["doi_tuong"], status=item["trang_thai"], note=item.get("ghi_chu", ""),
                       page=item["trang_in"], pdfPage=item["trang_pdf"], issued=issued, document=f"doc:{item['van_ban']}",
                       source=f"{library.document_name(entry)}, {item['tieu_de']}" + (f", trang {item['trang_in']}" if item["trang_in"] else ""))
        graph.add_edge(node, f"doc:{item['van_ban']}", key="part_of", relation="PART_OF")
        if item["trang_thai"] == "khong_nap":
            target = item.get("xem")
            target = "doc:QD2760" if target == "qd2760" else target
            if target:
                graph.add_edge(node, target, key="replaced_by", relation="REPLACED_BY", reason=item.get("ghi_chu", ""))
            continue
        for prefix in item["icd10"]:
            for code in children.get(prefix[:3], []):
                if code == prefix or code.startswith(prefix + "."):
                    graph.add_node(f"icd:{code}", node_type="Condition", name=code, label=icd10()[code])
                    graph.add_edge(node, f"icd:{code}", key="covers", relation="COVERS_ICD")
                    index.setdefault(code, set()).add(node)


# Dữ kiện đã trích của các văn bản trong thư viện hướng dẫn (datasets/huong_dan), cùng dạng file dữ kiện QĐ 2760.
LIBRARY_FACTS = ("Du_kien_qd5481_2020.json",)


def load_library_facts(graph):
    """Dữ kiện của thư viện: câu trích kiểm trên toàn văn đã lọc (HD_<mã>.json), không cần nạp đoạn văn vào đồ thị."""
    for name in LIBRARY_FACTS:
        facts = json.loads((library.LIBRARY_ROOT / name).read_text(encoding="utf-8"))
        code = facts["van_ban"]
        entry, chapters = library.documents()[code], library.chapters()
        text = json.loads(library.text_path(code).read_text(encoding="utf-8"))
        sections, passages = {item["id"]: item for item in text["muc"]}, {item["id"]: item for item in text["doan"]}

        def passage(item_id):
            item = passages.get(item_id)
            if not item:
                return None
            section = sections[item["muc"]]
            title = chapters[f"{code}:{section['bai']}"]["tieu_de"]
            return item["noi_dung"], section["doi_tuong"], library.passage_source(f"{library.document_name(entry)}, {title}", item)

        add_diseases(graph, facts, f"doc:{code}", library.document_name(entry))
        add_facts(graph, facts, code, passage, library=True)


def load_guidelines(graph):
    for text_file, facts_file in GUIDELINES:
        load_guideline(graph, knowledge.load(text_file), knowledge.load(facts_file))


def expected_counts():
    """Số liệu ghi trong phần đầu từng văn bản, dùng để kiểm tra đồ thị dựng đủ."""
    ctt = knowledge.load("Danh_muc_CTT.json")
    leaflets = knowledge.load("Danh_muc_thuoc_va_HDSD.json")
    return {
        "BHYT_COVERED": knowledge.load("Danh_muc_BHYT.json")["phu_luc"]["so_dong"],
        "CONTRAINDICATED_WITH/3.1": ctt["bang"]["3.1"]["so_cap"],
        # Dòng 13 của Bảng 3.2 (thuốc kéo dài QT) được tách thành từng nhóm cặp QT theo chú thích 4.
        "CONTRAINDICATED_WITH/3.2": ctt["bang"]["3.2"]["so_cap"] - 1,
        "CONTRAINDICATED_WITH/QT": len(ctt["cap_thuoc_keo_dai_QT"]),
        "CONTAINS": leaflets["so_thuoc"],
        "HAS_MONOGRAPH": leaflets["so_thuoc_co_chuyen_luan_DTQG"],
        "node:Monograph": leaflets["so_chuyen_luan_DTQG"],
        "LONG_TERM_ELIGIBLE": knowledge.load("Danh_muc_benh.json")["phu_luc"]["so_luong"],
        "node:Section": sum(knowledge.load(text_file)["thong_ke"]["so_muc"] for text_file, _ in GUIDELINES),
        "node:Passage": sum(knowledge.load(text_file)["thong_ke"]["so_doan"] for text_file, _ in GUIDELINES),
        "node:GuidelineChapter": len(library.chapters()),
        "REPLACED_BY": sum(bool(item.get("xem")) for item in library.chapters().values() if item["trang_thai"] == "khong_nap"),
    }


def validate(graph):
    counts = Counter(data["relation"] + (f"/{data['table']}" if "table" in data else "") for _, _, data in graph.edges(data=True))
    counts.update(f"node:{data['node_type']}" for _, data in graph.nodes(data=True))
    problems = [f"{name}: có {counts[name]}, văn bản ghi {count}" for name, count in expected_counts().items() if counts[name] != count]
    problems += [f"nút {node} thiếu node_type" for node, data in graph.nodes(data=True) if not data.get("node_type")]
    problems += [f"cạnh {a} → {b} ({data['relation']}) thiếu nguồn" for a, b, data in graph.edges(data=True)
                 if data["relation"] in ("CONTAINS", "CONTRAINDICATED_WITH", "BHYT_COVERED", "LONG_TERM_ELIGIBLE", "INDICATED_FOR", "HAS_MONOGRAPH", *FACT_RELATIONS)
                 and not data.get("source")]
    if problems:
        raise KnowledgeGraphError("Đồ thị tri thức dựng không đủ: " + "; ".join(problems[:5]))


def index_classes(graph):
    """Tên nhóm thuốc để nhận ra trong câu hỏi: phần đầu tên nhóm ("thuốc ức chế PDE-5") và tên viết tắt trong ngoặc
    ("NSAID", "IMAO"). Cùng một nhóm xuất hiện ở nhiều quy tắc nên một khóa trỏ tới nhiều nút DrugClass."""
    index = graph.graph["classes"]
    for node, data in graph.nodes(data=True):
        if data["node_type"] != "DrugClass":
            continue
        head = normalize(re.split(r"[(:]", data["name"], maxsplit=1)[0]).strip()
        keys = {head, re.sub(r"^(?:cac )?(?:thuoc )?", "", head)}
        keys |= {normalize(word) for word in re.findall(r"\(([A-Z][A-Za-z0-9\-]{1,10})\)", data["name"])}
        for key in keys:
            if len(key) >= 3:
                index.setdefault(key, set()).add(node)


def build():
    built = nx.MultiDiGraph(aliases={}, combos={}, brands={}, classes={}, diseases={}, chapters_by_code={},
                           leaflets={"product": {}, "brand": {}, "ingredient": {}})
    for loader in (load_leaflets, load_interactions, load_insurance, load_long_term, load_indications, load_guidelines, load_library, load_library_facts, index_classes):
        loader(built)
    validate(built)
    return built


@lru_cache(maxsize=1)
def graph():
    return build()


def reload():
    """Dựng lại đồ thị (ví dụ sau khi dược sĩ duyệt chỉ định). Dựng và kiểm tra bản mới trước; lỗi thì giữ bản đang dùng."""
    build()
    graph.cache_clear()
    library.reset()
    graph()
    return stats()


def stats():
    built = graph()
    return {
        "nodes": built.number_of_nodes(), "edges": built.number_of_edges(),
        "nodeTypes": dict(Counter(data["node_type"] for _, data in built.nodes(data=True))),
        "relations": dict(Counter(data["relation"] for _, _, data in built.edges(data=True))),
    }


# ---------- Truy vấn ----------

def nodes_for(names_identity):
    """Nút Drug khớp một tập khóa, cộng các Combination có đủ mọi thành phần trong đó."""
    built = graph()
    found = set().union(*(built.graph["aliases"].get(key, ()) for key in names_identity))
    return found | {combo for combo, parts in built.graph["combos"].items() if parts <= found}


def slot_fit(side, medicine):
    """None: vế không áp dụng cho thuốc; "": áp dụng; chuỗi khác: áp dụng nhưng cần xác minh điều kiện."""
    if not side["route"]:
        return ""
    fit = knowledge.route_fit(side["route"], medicine.routes)
    if fit is False:
        return None
    return "" if fit else f"Cần xác nhận điều kiện “{side['route']}” của {medicine.name}."


def endpoints(medicine):
    """Các đầu mút thuốc có thể đứng: nút của chính thuốc (vế ghi trên cạnh) và nhóm mà thuốc là thành viên."""
    built = graph()
    found = [(node, None) for node in medicine.nodes]
    for node in medicine.nodes:
        found += [(group, data) for _, group, data in built.out_edges(node, data=True) if data["relation"] == "MEMBER_OF"]
    return found


def contraindications(first, second):
    """{khóa cạnh: (dữ kiện, vế 1, ghi chú vế 1, vế 2, ghi chú vế 2)} khi first đứng vế 1 và second đứng vế 2."""
    built, found = graph(), {}
    for x, member_x in endpoints(first):
        for y, member_y in endpoints(second):
            for key, data in (built.get_edge_data(x, y) or {}).items():
                if data["relation"] != "CONTRAINDICATED_WITH":
                    continue
                left, right = member_x or data["left"], member_y or data["right"]
                notes = (slot_fit(left, first), slot_fit(right, second))
                rank = (left["index"], right["index"])
                if None not in notes and (key not in found or rank < found[key][0]):
                    found[key] = (rank, data, left, notes[0], right, notes[1])
    return {key: value[1:] for key, value in found.items()}


def coverage(candidates):
    """Dòng TT20 của thuốc theo thứ tự trong văn bản; thuốc phối hợp phải khớp đúng tổ hợp thành phần."""
    built, rows = graph(), {}
    for names in candidates:
        wanted = [knowledge.identity([name]) for name in names]
        if len(wanted) == 1:
            subjects = {node for node in nodes_for(wanted[0]) if node.startswith("drug:")}
        else:
            parts = [nodes_for(keys) for keys in wanted]
            subjects = {combo for combo, members in built.graph["combos"].items() if len(members) == len(parts) and matches(parts, members)}
        for node in subjects:
            for _, _, key, data in built.out_edges(node, keys=True, data=True):
                if data["relation"] == "BHYT_COVERED":
                    rows[(node, key)] = data
    return sorted(rows.values(), key=lambda data: data["order"])


def matches(parts, members):
    """Mỗi tên ứng với một thành phần khác nhau của thuốc phối hợp."""
    remaining = set(members)
    for options in parts:
        chosen = next((node for node in options if node in remaining), None)
        if chosen is None:
            return False
        remaining.discard(chosen)
    return True


def link(text):
    """Nối tên trong câu hỏi vào nút: cụm dài nhất trước, khớp chính xác với tên hoạt chất hoặc tên biệt dược.

    Trả {cụm chữ: nút thuốc} và danh sách mã ICD có trong câu. Từ đầu của tên biệt dược chỉ được dùng khi mọi
    biệt dược mang từ đó cùng một hoạt chất, để "vitamin" không bị nối nhầm vào một loại vitamin cụ thể.
    """
    built = graph()
    words = re.findall(r"[a-z0-9][a-z0-9\-]*", normalize(text))
    found, used = {}, set()
    for size in range(6, 0, -1):
        for start in range(len(words) - size + 1):
            span = set(range(start, start + size))
            phrase = " ".join(words[start:start + size])
            if span & used or len(phrase) < 4:
                continue
            nodes = set(built.graph["aliases"].get(phrase, ()))
            if not nodes:
                targets = {target for product in built.graph["brands"].get(phrase, ()) for _, target, data in built.out_edges(product, data=True) if data["relation"] == "CONTAINS"}
                nodes = targets if len(targets) == 1 or size > 1 else set()
            if nodes:
                found[phrase] = nodes | {combo for combo, parts in built.graph["combos"].items() if parts <= nodes}
                used |= span
    codes = list(dict.fromkeys(code for code in re.findall(r"\b[A-Z]\d{2}(?:\.\d{1,2})?\b", text.upper()) if code in icd10()))
    return found, codes


def indications(nodes):
    """(mã ICD, cạnh) chỉ định đã duyệt của các nút thuốc (review truyền kg.whole để thuốc phối hợp không nhận chỉ định của một thành phần)."""
    built = graph()
    return [(target[4:], data) for node in nodes for _, target, data in built.out_edges(node, data=True) if data["relation"] == "INDICATED_FOR"]


def products_of(nodes):
    """Nút biệt dược chứa đúng hoạt chất hoặc thuốc phối hợp này."""
    built = graph()
    return sorted({source for node in nodes for source, _, data in built.in_edges(node, data=True) if data["relation"] == "CONTAINS"})


def whole(nodes):
    """Nút mô tả đúng toàn bộ thuốc: hoạt chất duy nhất, hoặc nút phối hợp có đủ và chỉ đúng các thành phần.

    Chuyên luận hay chỉ định của một thành phần không áp dụng cho cả thuốc phối hợp: amoxicilin + clavulanat không nhận
    chuyên luận amoxicilin; thuốc 6 vitamin không có nút phối hợp tương ứng thì không nhận chuyên luận vitamin B12.
    """
    drugs = frozenset(node for node in nodes if node.startswith("drug:"))
    if len(drugs) == 1:
        return sorted(drugs)
    return sorted(node for node in nodes if node.startswith("combo:") and graph().graph["combos"][node] == drugs)


def monographs(nodes):
    """Chuyên luận Dược thư của đúng thuốc này (xem whole): (nút, thuộc tính), mỗi chuyên luận một lần."""
    built = graph()
    found = {target for product in products_of(whole(nodes)) for _, target, data in built.out_edges(product, data=True) if data["relation"] == "HAS_MONOGRAPH"}
    return [(node, built.nodes[node]) for node in sorted(found)]


def leaflet_products(products, catalog):
    """Biệt dược có tờ HDSD: đúng sản phẩm, rồi cùng biệt dược, cuối cùng là sản phẩm khác cùng hoạt chất trong danh mục."""
    built = graph()
    index = built.graph["leaflets"]
    exact = [index["product"][key] for key in (knowledge.plain(product) for product in products) if key in index["product"]]
    brands = [node for product in products for node in index["brand"].get(normalize(leading_words(product)), [])]
    same = index["ingredient"].get(knowledge.plain(catalog), []) if catalog else []
    nodes, how = next(((found, how) for found, how in ((exact, "product"), (brands, "brand"), (same, "ingredient")) if found), ([], None))
    return [built.nodes[node] for node in nodes], how


# ---------- Hướng dẫn điều trị ----------

def diseases_for(codes):
    """Nút Disease có mã ICD trùng hoặc là mã cha/mã con của một mã trong danh sách."""
    built = graph()
    related = lambda a, b: a == b or a.startswith(b + ".") or b.startswith(a + ".")
    return sorted({node for node, target, data in built.edges(data=True) if data["relation"] == "COVERS_ICD" and node.startswith("disease:")
                   and any(related(target[4:], code) for code in codes)})


def disease_named(text):
    """Nút Disease có tên hoặc tên khác nằm trọn trong câu ("sốt xuất huyết Dengue", "SXHD")."""
    words = f" {normalize(text)} "
    return sorted({node for name, nodes in graph().graph["diseases"].items() if f" {name} " in words for node in nodes})


def codes_of(diseases):
    built = graph()
    return sorted(target[4:] for node in diseases for _, target, data in built.out_edges(node, data=True) if data["relation"] == "COVERS_ICD")


def guideline_facts(diseases):
    """Cạnh dữ kiện (đầu, cuối, thuộc tính) có đầu hoặc cuối là một trong các bệnh, theo thứ tự trong file dữ kiện."""
    built = graph()
    found = [(start, end, data) for node in diseases for start, end, data in [*built.out_edges(node, data=True), *built.in_edges(node, data=True)]
             if data["relation"] in FACT_RELATIONS]
    order = lambda passage: [int(number) for number in re.findall(r"\d+", passage)]
    return sorted(found, key=lambda item: (list(FACT_RELATIONS).index(item[2]["relation"]), order(item[2]["passage"])))


def drug_guidance(nodes):
    """Dữ kiện hướng dẫn điều trị của các nút thuốc: không dùng, tránh dùng, được dùng, liều tối đa."""
    built = graph()
    return [(node, end, data) for node in nodes for _, end, data in built.out_edges(node, data=True) if data["relation"] in FACT_RELATIONS]


def search_passages(query, limit=5, documents=None, chapters=None):
    """Mã đoạn hướng dẫn (QĐ 2760 và thư viện hướng dẫn) khớp từ khóa nhất, xem library.search; documents/chapters giới hạn phạm vi."""
    return library.search(query, limit, documents, chapters)


def chapters_for(codes):
    """Bài hướng dẫn đang dùng của thư viện có mã ICD trùng, là mã cha hoặc mã con của một mã trong danh sách.

    Xếp bài ghi đúng mã được hỏi trước, rồi bài ghi mã cha (bài chung hơn), cuối cùng bài chỉ ghi mã con (bài chuyên đề, ví dụ
    bệnh thận đái tháo đường E11.2 khi hỏi E11); cùng mức thì văn bản ban hành sau trước, trong một văn bản theo thứ tự bài.
    """
    built = graph()
    index = built.graph["chapters_by_code"]
    found = set()
    for code in codes:
        for key in {code, code[:3]} | {key for key in index if key.startswith(code + ".")}:
            if key == code or code.startswith(key + ".") or key.startswith(code + "."):
                found |= index.get(key, set())

    def closeness(node):
        prefixes = built.nodes[node]["codes"]
        ranks = [0 if code == prefix else 1 if code.startswith(prefix + ".") else 2 for code in codes for prefix in prefixes
                 if code == prefix or code.startswith(prefix + ".") or prefix.startswith(code + ".")]
        return min(ranks, default=2)

    issued = {node: tuple(int(part) for part in built.nodes[node]["issued"].split("/")) for node in found}
    return sorted(found, key=lambda node: (closeness(node), tuple(-part for part in issued[node]), node))
