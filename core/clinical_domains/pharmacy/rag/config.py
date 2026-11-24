"""Cấu hình kho tri thức (RAG). THUỘC: module dược sĩ (core/clinical_domains/pharmacy).

Mọi giá trị đọc từ biến môi trường (file .env ở gốc repo CarePulse), có mặc định để chạy ngay.
Cấu hình LLM nằm ở core/infrastructure/llm/client.py. Chép từ Vinmec_AI_assistant/AI_service ngày 17/11/2026.
"""
from __future__ import annotations

from pathlib import Path

from ..common.env import ROOT  # thư mục gốc CarePulse
from ..common.env import get as _get

# Dữ liệu tải về, chunk, bảng tra, Qdrant cục bộ: không commit (có nguồn giấy phép phi thương mại, văn bản quét).
DATA = Path(_get("PHARMACIST_DATA_DIR", str(ROOT / "data" / "pharmacist")))
CHATBOX_KB = ROOT / "knowledge" / "pharmacist" / "chatbox"
# Danh mục nguồn được phép (Bất biến 3, AGENTS.md): dùng chung knowledge/sources.yaml. Không đọc qua symlink
# chatbox/sources.yaml: Windows checkout với core.symlinks=false biến nó thành tệp chữ "../../sources.yaml".
_SHARED_SOURCES = ROOT / "knowledge" / "shared_standards" / "sources.yaml"
SOURCES = _SHARED_SOURCES if _SHARED_SOURCES.exists() else (ROOT / "knowledge" / "sources.yaml")
_EVAL_GOLDEN = ROOT / "evals" / "datasets" / "pharmacy_golden_qa.jsonl"
GOLDEN_SET = _EVAL_GOLDEN if _EVAL_GOLDEN.exists() else (CHATBOX_KB / "golden_set.jsonl")
BRONZE = DATA / "bronze"   # file gốc tải về, không sửa
GOLD = DATA / "gold"       # chunk đã cắt, sẵn sàng embed
LOOKUP = DATA / "lookup"   # bảng tra (tương tác thuốc), không nằm trong vector

# Qdrant: để trống QDRANT_URL thì dùng chế độ file cục bộ (không cần Docker).
QDRANT_URL = _get("QDRANT_URL", "")
DEFAULT_QDRANT = ROOT / "data" / "vector_store" / "qdrant_local"
QDRANT_PATH = _get("QDRANT_PATH", str(DEFAULT_QDRANT if DEFAULT_QDRANT.exists() else (DATA / "qdrant_local")))
COLLECTION = _get("QDRANT_COLLECTION", "carepulse_clinical_v1")

# Phiên bản. Đổi một trong hai thì chunk_id đổi theo, tức là phải embed lại.
EMBEDDING_MODEL = _get("EMBEDDING_MODEL", "BAAI/bge-m3")
RERANK_MODEL = _get("RERANK_MODEL", "BAAI/bge-reranker-v2-m3")
CHUNK_VERSION = "v1"

# Cắt chunk. Đơn vị là "từ" (tách theo khoảng trắng), xấp xỉ token.
# Với tiếng Anh, 1 từ khoảng 1,3 token, nên 300 từ rơi vào khoảng 400 token.
# Tiếng Việt tách theo âm tiết, 300 âm tiết cũng xấp xỉ 400 token với BGE-M3.
CHUNK_MAX_WORDS = 300
CHUNK_OVERLAP_WORDS = 40

# Tìm kiếm
CANDIDATES = 50      # số ứng viên lấy từ mỗi nhánh dense / sparse
TOP_K = 6            # số đoạn đưa cho LLM
MAX_SOURCES = 8      # trần số đoạn khi soát cả y lệnh nhiều thuốc
# Ngưỡng rerank. Câu hỏi tiếng Việt với nguồn tiếng Anh cho điểm tuyệt đối thấp (đoạn đúng vẫn đứng đầu
# với điểm 0,10-0,17), nên không dùng ngưỡng cứng cho mọi đoạn:
#   - đoạn tốt nhất dưới MIN_RERANK_SCORE: coi là "không tìm thấy nguồn";
#   - các đoạn khác giữ khi đạt KEEP_RERANK_SCORE, hoặc RERANK_RELATIVE x điểm đoạn tốt nhất (lấy mức thấp hơn).
# Đo 17/11/2026: 22 câu trong phạm vi có điểm cao nhất >= 0,104; 6 câu lạc đề <= 0,051. Mẫu nhỏ, đo lại
# khi có câu hỏi thật của dược sĩ.
MIN_RERANK_SCORE = float(_get("MIN_RERANK_SCORE", "0.08"))
KEEP_RERANK_SCORE = float(_get("KEEP_RERANK_SCORE", "0.2"))
RERANK_RELATIVE = float(_get("RERANK_RELATIVE", "0.5"))

# Các mục của nhãn thuốc openFDA được nạp, và nhãn section_type tương ứng.
LABEL_SECTIONS = {
    "boxed_warning": "boxed_warning",
    "indications_and_usage": "indication",
    "dosage_and_administration": "dosing",
    "dosage_forms_and_strengths": "dosage_form",
    "contraindications": "contraindication",
    "warnings_and_cautions": "warning",
    "warnings": "warning",
    "precautions": "warning",
    "drug_interactions": "interaction",
    "use_in_specific_populations": "special_population",
    "pregnancy": "pregnancy",
    "nursing_mothers": "lactation",
    "lactation": "lactation",
    "pediatric_use": "special_population",
    "geriatric_use": "special_population",
    "adverse_reactions": "adverse_reaction",
    "overdosage": "overdose",
}

# Hướng dẫn điều trị và văn bản chuyên môn. Mỗi mục là một nguồn, tải về data/bronze/docs/.
# "skip_pages": số trang bìa quyết định (điều khoản pháp lý) bỏ qua, chỉ nạp phần chuyên môn.
DOCUMENTS = [
    {
        "source_id": "S-BYT-2147-2026",
        "file": "qd_2147_2026_vpmpcd.pdf",
        "url": "https://kcb.vn/upload/2005611/20260723/Huong_dan_CD_v__DT_VPMPCD_singed_5fa4c.pdf",
        "doc_title": "Hướng dẫn chẩn đoán và điều trị viêm phổi mắc phải cộng đồng ở người lớn "
                     "(QĐ 2147/QĐ-BYT, 15/7/2026)",
        "publisher": "Bộ Y tế – Cục Quản lý Khám, chữa bệnh",
        "published_date": "2026-07-15",
        "license": "văn bản hành chính nhà nước, công khai",
        "disease": "community_acquired_pneumonia",
        "lang": "vi",
        "format": "pdf",
        "skip_pages": 1,
        # Mục bảng thay bằng từng dòng của bảng tra đã tách (rag/renal.py), vì văn bản tuyến tính của bảng khó tìm
        "table_sections": {"PHỤ LỤC 1.": "renal"},
        "note": "Thay thế QĐ 4815/QĐ-BYT ngày 20/11/2020.",
    },
    {
        "source_id": "S-BYT-5631-2020",
        "file": "qd_5631_2020_qlsdks.pdf",
        "url": "https://files01.duytan.edu.vn/svruploads/kdieuduong-duytan/upload/2021/11/17/"
               "20201231_Q%C4%90%205631_Ban%20h%C3%A0nh%20t%C3%A0i%20li%E1%BB%87u%20H%C6%B0%E1%BB%9Bng"
               "%20d%E1%BA%ABn%20th%E1%BB%B1c%20hi%E1%BB%87n%20qu%E1%BA%A3n%20l%C3%BD%20s%E1%BB%AD%20d%E1%BB"
               "%A5ng%20kh%C3%A1ng%20sinh%20trong%20b%E1%BB%87nh%20vi%E1%BB%87n_Thay%20th%E1%BA%BF%20Q%C4%90%20772.pdf",
        "doc_title": "Hướng dẫn thực hiện quản lý sử dụng kháng sinh trong bệnh viện (QĐ 5631/QĐ-BYT, 31/12/2020)",
        "publisher": "Bộ Y tế",
        "published_date": "2020-12-31",
        "license": "văn bản hành chính nhà nước, công khai",
        "disease": None,
        "lang": "vi",
        "format": "pdf",
        "skip_pages": 1,
        "note": "Bản PDF lấy từ trang Khoa Điều dưỡng, ĐH Duy Tân; chưa tìm được bản trên cổng Bộ Y tế.",
    },
]

# Nguồn chỉ dẫn để dược sĩ tự đối chiếu (verify_with): không nạp nội dung, không trích nguyên văn.
# IDSA/ATS 2019: khối <permissions> trong bản XML ghi "Copyright © 2019 by the American Thoracic
# Society. You may print one copy of this document at no charge", tức không phải giấy phép mở,
# dù Europe PMC ghi "cc by-nc". Chờ Mentor xác nhận trước khi nạp.
VERIFY_WITH = [
    {
        "source_id": "S-IDSA",
        "title": "ATS/IDSA 2019 – Diagnosis and Treatment of Adults with Community-acquired Pneumonia",
        "sections": "Question 8 (ngoại trú, Table 3), Question 9 (nội trú, Table 4), Question 11 (MRSA, P. aeruginosa)",
        "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC6812437/",
        "disease": "community_acquired_pneumonia",
    },
]

# Bản tải nguyên khối của NCBI Bookshelf (định dạng BITS XML). Chỉ giữ chương của các thuốc trong drugs.py.
NCBI_BOOKS = {
    "livertox": {
        "archive": "https://ftp.ncbi.nlm.nih.gov/pub/litarch/29/31/livertox_NBK547852.tar.gz",
        "book_url": "https://www.ncbi.nlm.nih.gov/books/NBK547852/",
        "title": "LiverTox",
        "publisher": "NIDDK / NLM Bookshelf",
        "license": "chưa xác minh giấy phép (ấn phẩm NIH); xem trang sách",
        "section_type": "hepatotoxicity",
    },
    "lactmed": {
        "archive": "https://ftp.ncbi.nlm.nih.gov/pub/litarch/90/6c/lactmed_NBK501922.tar.gz",
        "book_url": "https://www.ncbi.nlm.nih.gov/books/NBK501922/",
        "title": "LactMed",
        "publisher": "NICHD / NLM Bookshelf",
        "license": "chưa xác minh giấy phép (ấn phẩm NIH); xem trang sách",
        "section_type": "lactation",
    },
}

# Danh mục thuốc BHYT: Phụ lục I, Thông tư 20/2022/TT-BYT (1.037 hoạt chất; TT 37/2024 không đổi Phụ lục I).
# Văn bản gốc là PDF quét (cổng dịch vụ công Nghệ An), chuyển chữ bằng Datalab; bảng tra, không vào vector.
# Không dùng bản của luatvietnam.vn: quy ước của trang cấm dựng cơ sở dữ liệu riêng từ nội dung của họ.
BHYT = {
    "source_id": "S-BHYT",
    "doc_title": "Danh mục thuốc hóa dược, sinh phẩm thuộc phạm vi BHYT (Phụ lục I, Thông tư 20/2022/TT-BYT)",
    "url": "https://hcc.nghean.gov.vn/laws/detail/ban-hanh-Danh-muc-va-ty-le-dieu-kien-thanh-toan-doi-voi-thuoc-"
           "hoa-duoc-sinh-pham-thuoc-phong-xa-va-chat-danh-dau-thuoc-pham-vi-duoc-huong-cua-nguoi-tham-gia-bao-"
           "hiem-y-te-782/",
    # Trang trên có khung xem PDF trống; link tải dưới đây trả đúng PDF gốc (14 MB) nhưng trình duyệt tải về
    # (Content-Disposition: attachment), không mở được thẳng tới trang. Chưa tìm được bản mở trực tiếp trên cổng nhà nước.
    "pdf_url": "https://hcc.nghean.gov.vn/laws/detail/ban-hanh-Danh-muc-va-ty-le-dieu-kien-thanh-toan-doi-voi-thuoc-"
               "hoa-duoc-sinh-pham-thuoc-phong-xa-va-chat-danh-dau-thuoc-pham-vi-duoc-huong-cua-nguoi-tham-gia-bao-"
               "hiem-y-te-782/?download=1&id=0",
    "pdf_file": "VanBanGoc_548898.pdf",
    "ocr_file": "datalab-convert-VanBanGoc_548898.json",
    "published_date": "2022-12-31",
    "license": "văn bản quy phạm pháp luật, công khai",
    "note": "Chuyển chữ tự động từ bản quét (Datalab); cần dược sĩ rà xác suất. Thông tư danh mục mới đang dự thảo.",
}

# PDF gốc trong bronze/docs mà backend mở trực tiếp cho trình duyệt (văn bản nhà nước công khai), để link
# "...pdf#page=N" mở đúng trang trong trình xem PDF của trình duyệt. Cổng gốc của BHYT chỉ cho tải về.
LOCAL_PDFS = {BHYT["pdf_file"]}
DOC_VIEW_PATH = "/api/v1/pharmacist/chat/docs/"   # endpoint trong pharmacist_router.py


def local_pdf(name: str) -> Path | None:
    """Đường dẫn PDF được phép mở; tên ngoài danh sách hay tệp chưa tải về thì None."""
    path = BRONZE / "docs" / name
    return path if name in LOCAL_PDFS and path.is_file() else None


def view_url(name: str, page: int | None = None) -> str | None:
    """Link xem PDF lưu cục bộ (tương đối theo gốc API), kèm trang nếu có. Không có tệp thì None."""
    if not local_pdf(name):
        return None
    return DOC_VIEW_PATH + name + (f"#page={page}" if page else "")

# Danh mục tương tác thuốc chống chỉ định: QĐ 5948/QĐ-BYT (Bảng 3.1, 633 cặp theo hoạt chất); bảng tra.
# Chưa có bản PDF có chữ ký: dựng từ bản Word gõ lại do nhóm cung cấp (có từ bị cắt đôi, đã ghép tự động).
# Link trích dẫn trỏ tới công cụ tra cứu tương tác thuốc của Bộ Y tế, xây từ chính danh mục này.
QD5948 = {
    "source_id": "S-BYT-5948-2021",
    "doc_title": "Danh mục tương tác thuốc chống chỉ định trong thực hành lâm sàng (QĐ 5948/QĐ-BYT, 30/12/2021)",
    "url": "https://tuongtacthuoc.ehealth.gov.vn/Home/Page",
    "file": "qd_5948_2021_tuong_tac_ccd.docx",
    "published_date": "2021-12-30",
    "license": "văn bản hành chính nhà nước, công khai",
    "note": "Dựng từ bản Word gõ lại, chưa đối chiếu bản có chữ ký; cần dược sĩ rà xác suất.",
}

# DDInter 2.0: bảng tương tác theo nhóm ATC. Chỉ dùng phi thương mại.
DDINTER_FILES = [f"https://ddinter2.scbdd.com/static/media/download/ddinter_downloads_code_{c}.csv"
                 for c in "ABDHLPRV"]
DDINTER_DRUG_URL = "https://ddinter2.scbdd.com/server/drug-detail/{id}/"
DDINTER_LICENSE = "CC BY-NC-SA 4.0, chỉ dùng phi thương mại"
