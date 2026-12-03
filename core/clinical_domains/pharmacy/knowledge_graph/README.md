# Đồ thị tri thức dược sĩ

Phần tri thức cho AI của trang **Giám định y lệnh** (repo `vinmec-health-insurance-alert`, thư mục `ai_service/`, commit
`f34ef98` ngày 02/12/2026), chuyển sang CarePulse ngày 03/12/2026. Logic giữ nguyên; chỉ đổi đường dẫn và chỗ lấy
`normalize`, từ điển ICD-10 (xem `base.py`).

Gồm dữ liệu đã làm sạch, đồ thị NetworkX dựng trong RAM, thư viện 29 hướng dẫn chẩn đoán, điều trị của Bộ Y tế (tìm đoạn
bằng SQLite FTS5) và các hàm tra trả dữ kiện có nguồn cho agent hỏi đáp. Không gọi LLM, không đọc thông tin người bệnh.

## Tệp

| Tệp | Nội dung |
| --- | --- |
| `base.py` | Thư mục dữ liệu (`PHARMACIST_KG_DIR`, mặc định `data/pharmacist/kg`), `normalize`, `leading_words`, `icd10()` |
| `knowledge.py` | Đọc 4 danh mục, chuẩn hóa tên hoạt chất thành tập khóa, đọc quy tắc QĐ 5948 |
| `kg.py` | Dựng đồ thị (`kg.graph()`, có cache), kiểm số cạnh với số liệu ghi trong văn bản, các hàm truy vấn |
| `library.py` | Thư viện hướng dẫn BYT: danh mục bài, chỉ mục SQLite FTS5 trên đĩa, `search`, `passages` |
| `retrieval.py` | Nhận tên (`resolve`) và 12 hàm tra trong `TOOLS`; `run(tool, subject, other, facility)` trả `(dữ kiện, tên đã nhận)` |

```python
from core.clinical_domains.pharmacy.knowledge_graph import kg, retrieval

kg.stats()                                              # số nút, số cạnh theo loại
facts, names = retrieval.run("tuong_tac_cap", "ibuprofen", "ketorolac")
facts, _ = retrieval.run("tra_huong_dan", "metformin mức lọc cầu thận E11")
# mỗi dữ kiện: {"text": "...", "source": "QĐ 5481/QĐ-BYT (2020), trang ..."}
```

Mọi dữ kiện đều có `source` (văn bản, STT, trang). Kết quả rỗng cũng là dữ kiện, ghi đúng nghĩa của nguồn: không có trong
TT 20/2022 là ngoài danh mục BHYT; không có cặp trong QĐ 5948 **không** có nghĩa là phối hợp an toàn; chưa thấy chỉ định là
chưa có dữ liệu, không phải "không có chỉ định".

## Dữ liệu (`data/pharmacist/kg/`)

| Tệp | Nguồn |
| --- | --- |
| `datasets/Danh_muc_BHYT.json` | TT 20/2022/TT-BYT, Phụ lục I (1.133 dòng) |
| `datasets/Danh_muc_CTT.json` | QĐ 5948/QĐ-BYT, tương tác chống chỉ định (633 + 67 + 11 quy tắc), tên khác của hoạt chất |
| `datasets/Danh_muc_benh.json` | TT 26/2025/TT-BYT, Phụ lục VII (252 bệnh kê đơn ngoại trú đến 90 ngày) |
| `datasets/Danh_muc_thuoc_va_HDSD.json` | Danh mục 396 thuốc, tờ HDSD, thời gian dùng, chỉ định và chống chỉ định theo Dược thư QG 2023 (dược sĩ tổng hợp từ `Danh_muc_thuoc_bo_sung.xlsx`) |
| `datasets/Danh_muc_ICD10.json` | 15.835 mã ICD-10 tiếng Việt, tách từ `backend/resources/data.json` của repo Vinmec |
| `datasets/HD_SXH_Dengue_QD2760.json`, `Du_kien_SXH_Dengue.json` | Toàn văn đã lọc và dữ kiện có câu trích của QĐ 2760/QĐ-BYT (sốt xuất huyết Dengue) |
| `datasets/huong_dan/Danh_muc_huong_dan.json` | Danh mục 760 bài của 29 văn bản: mã ICD-10, đối tượng, trạng thái nạp, bài thay thế |
| `datasets/huong_dan/HD_<mã>.json` | Toàn văn đã lọc của từng văn bản (bài, mục, đoạn, trang in, trang PDF) |
| `datasets/huong_dan/Du_kien_qd5481_2020.json` | 45 dữ kiện có câu trích của QĐ 5481/2020 (đái tháo đường típ 2, sửa đổi bởi QĐ 1353/2021) |
| `indications.json` | 1.584 chỉ định LLM rút từ tờ HDSD, đều đang `pending`; đồ thị chỉ nạp mục `"status": "approved"` (dược sĩ đã duyệt), nên hiện chưa có cạnh `INDICATED_FOR` |
| `clinical_rules.json`, `renal_dosing.json` | Quy tắc bước 6 (theo người bệnh) và bảng chỉnh liều theo thận của luồng giám định. Chỉ là dữ liệu: code dùng chúng (`patient.py`, `clinical.py`) chưa chuyển sang CarePulse |

Còn chờ xác nhận:
- Chỉ định, chống chỉ định theo Dược thư QG 2023 trong `Danh_muc_thuoc_va_HDSD.json` (cột `chi_dinh_hoat_chat`,
  `chong_chi_dinh_hoat_chat`, `chuyen_luan_DTQG`) giữ nguyên như bản Vinmec; nhóm và mentor cần xác nhận việc dùng nội
  dung Dược thư (sách có bản quyền) trước khi đưa vào sản phẩm.
- `scripts/security/scan_repo.py` báo nhầm 2 tệp: tên bệnh "Hemophilia A" đứng sau cụm "người bệnh" trong
  `HD_qd1832_2022.json` (luật họ tên) và `id` 12 chữ số dạng băm trong `indications.json` (luật CCCD). Cần nhóm chỉnh
  luật hoặc miễn trừ `data/pharmacist/kg/` trước khi gộp vào `main` (CI chạy bộ quét khi có PR).

## Đồ thị

Dựng một lần khi gọi `kg.graph()` lần đầu, khoảng 2 giây, 7.656 nút và 11.245 cạnh (`kg.reload()` để dựng lại). Số cạnh phải khớp số liệu ghi ở phần đầu từng văn
bản; lệch thì báo `KnowledgeGraphError`, không dùng đồ thị thiếu.

| Nút | Cạnh (nguồn) |
| --- | --- |
| `drug:` hoạt chất, `combo:` thuốc phối hợp, `product:<mã OH>` biệt dược (có tờ HDSD) | `CONTAINS` biệt dược → hoạt chất; `HAS_COMPONENT` phối hợp → hoạt chất |
| `class:` nhóm thuốc (Bảng 3.2 QĐ 5948, cặp QT) | `MEMBER_OF` (kèm điều kiện đường dùng); `CONTRAINDICATED_WITH` vế 1 → vế 2 (QĐ 5948) |
| `doc:TT20` | `BHYT_COVERED` hoạt chất → TT 20/2022 (đường dùng, hạng cơ sở, ghi chú, hội chẩn) |
| `pl7:` bệnh PL VII, `icd:` mã ICD-10 | `LONG_TERM_ELIGIBLE` → TT 26/2025; `COVERS_ICD` → mã ICD (đọc khoảng và phần "trừ") |
| `dtqg:` chuyên luận Dược thư QG 2023 | `HAS_MONOGRAPH` biệt dược → chuyên luận (294 thuốc, 181 chuyên luận) |
| `icd:` | `INDICATED_FOR` hoạt chất → mã ICD, chỉ mục đã duyệt trong `indications.json` |
| `qd2760:m017` mục, `qd2760:m017.9` đoạn | `PART_OF` mục → mục cha → văn bản; `IN_SECTION` đoạn → mục |
| `doc:<mã>` văn bản, `<mã>:<bài>` bài hướng dẫn | `PART_OF`; `COVERS_ICD` bài → mã ICD; `REPLACED_BY` bài không nạp → bài thay thế |
| `disease:`, `lab:`, `sign:`, `risk:` | `COVERS_ICD`, `HAS_GUIDELINE`; dữ kiện `AVOID_IN`, `RECOMMENDED_FOR`, `DOSE_LIMIT`, `CAUTION_IN`, `DIAGNOSED_BY`, `MONITORED_BY`, `LAB_THRESHOLD`, `WARNING_SIGN`, `SEVERE_SIGN`, `ADMISSION_RISK`, mỗi cạnh có `passage` và `quote` (câu trích phải có nguyên văn trong đoạn) |

Tên hoạt chất chỉ khớp chính xác sau khi chuẩn hóa: bỏ dấu, đổi từ tiếng Anh thường gặp (potassium → kali), bỏ đuôi `e` và
phụ âm đôi của tên INN, bỏ tên muối (atropin sulfat → atropin), bỏ tiền tố `N-`/`L-`, và tên khác trong
`ten_khac_hoat_chat`. Mọi cách viết trỏ về cùng nút qua chỉ mục `graph.graph["aliases"]`.

## Thư viện hướng dẫn của Bộ Y tế

66.334 đoạn toàn văn không nạp vào RAM: `library.py` dựng một file SQLite FTS5 từ các `HD_*.json` và toàn văn
QĐ 2760, đặt ở `PHARMACIST_KG_LIBRARY_DIR` (mặc định thư mục tạm), tên `carepulse_huong_dan_<dấu vân tay>.sqlite`. Dữ liệu
đổi thì tự dựng lại (khoảng 20 giây, 110 MB đĩa). Tìm đoạn: BM25 trên khúc khoảng 40 từ kèm tên mục, mục cha và câu dẫn cấp
trên; câu có mã ICD hoặc tên bệnh có dữ kiện thì tìm trong bài của bệnh đó trước.

Quy tắc chống nạp trùng trong `Danh_muc_huong_dan.json`: bài bị bãi bỏ chính thức không nạp; cùng bệnh, cùng đối tượng đã
có văn bản mới hơn trong thư viện thì không nạp bản cũ và ghi bài thay thế (`xem`); văn bản mới hơn chưa có trong thư viện
thì nạp kèm lưu ý (`nap_luu_y`). Sửa đổi của văn bản khác được thay vào đúng đoạn (`sua_doi`, giữ `ban_goc`).

Mô tả sơ đồ: `nguon_mo_ta` cho biết ai đọc. "Chữ trong sơ đồ do máy OCR (Datalab) đọc, chưa đối chiếu ảnh gốc" và "Mô tả do
AI đọc từ ảnh trang PDF, cần đối chiếu bản gốc" đều được ghi rõ trong dữ kiện trả về.

### Thêm hoặc cập nhật văn bản

Công cụ ở `scripts/pharmacy_kg/`, chạy từ gốc repo. Bản OCR gốc (`datalab-convert-*.json`) và PDF không nằm trong repo.

1. OCR bản PDF bằng Datalab (xuất JSON). Bản HTML không có số trang thì chuyển:
   `python -m scripts.pharmacy_kg.html_ocr_to_json <bản HTML> <PDF gốc> <đầu ra.json>` (cần PyMuPDF).
2. Thêm văn bản và các bài (tên, trang in theo mục lục, ICD, đối tượng, trạng thái) vào `Danh_muc_huong_dan.json`.
3. `python -m scripts.pharmacy_kg.draft_figure_text <thư mục OCR>`: thêm bản nháp mô tả sơ đồ vào
   `scripts/pharmacy_kg/huong_dan_mo_ta_hinh.json`. Mô tả đã đọc ảnh và viết lại thì đổi `nguon_mo_ta`.
4. `python -m scripts.pharmacy_kg.clean_guidelines <thư mục OCR>`: tạo lại mọi `HD_*.json` và gắn lại `doan` của các
   `Du_kien_<mã>.json` theo câu trích.
5. Văn bản riêng lẻ (cách làm QĐ 2760): `python -m scripts.pharmacy_kg.clean_ocr <đầu ra.json> <bản OCR.json>
   --so-trang-goc <số trang> --mo-ta-hinh <mô tả hình.json>`, rồi viết file dữ kiện theo mẫu `Du_kien_SXH_Dengue.json`
   và thêm cặp file vào `kg.GUIDELINES`. Dữ kiện cho văn bản trong thư viện: `Du_kien_<mã>.json` cạnh toàn văn, khai báo
   trong `kg.LIBRARY_FACTS`.
6. Chạy lại bộ test bên dưới.

## Kiểm thử

```powershell
docker run --rm --network none -v "C:\Users\Legion\Desktop\CarePulse:/app" carepulse-pharmacist:py3.12 `
  python -m pytest tests/clinical/pharmacy -q -p no:cacheprovider -k kg
```

| Tệp | Kiểm tra |
| --- | --- |
| `test_pharmacist_kg.py` | Số nút, cạnh khớp văn bản; các cách viết về cùng nút; nguồn của cạnh; chuyên luận chỉ áp cho cả thuốc |
| `test_pharmacist_kg_library.py` | Danh mục bài, chống nạp trùng, sửa đổi, mô tả hình, tìm đoạn (`fixtures/kg/huong_dan_tra_cuu.json`) |
| `test_pharmacist_kg_guideline.py` | Toàn văn và dữ kiện QĐ 2760, câu trích sai thì không dựng đồ thị, các hàm tra |
| `test_pharmacist_kg_qd2760.py` | Câu chép tay từ ảnh trang PDF có trong toàn văn đúng trang; câu hỏi tra cứu; nguồn của `qa_eval.json` có trong đồ thị |
| `test_pharmacist_kg_qd5481.py` | Câu trích của quy tắc đúng trang; sơ đồ lựa chọn thuốc; dữ kiện đái tháo đường típ 2 |
| `test_pharmacist_kg_clean_guidelines.py`, `test_pharmacist_kg_clean_ocr.py` | Công cụ lọc OCR |

## Chưa chuyển

Vẫn ở repo Vinmec: luồng giám định 6 bước (`review.py`, `orders.py`, `patient.py`, `clinical.py`, `nodes/`, `graph.py`),
agent hỏi đáp có LLM (`agent.py`, `answer.py`, `llm.py`, `eval_qa.py`), công cụ LLM rút chỉ định và trang duyệt
(`indications.py`, `static/`), `export_dtqg.py`, API và giao diện `/Giam-dinh-y-lenh`, kịch bản người bệnh
(`fixtures/cases/`, `qd2760_kich_ban.json`, `qd5481_kich_ban.json`).
