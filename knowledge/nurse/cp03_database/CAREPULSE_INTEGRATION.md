# CP03 database trong CarePulse

Thư mục này là **bản sao nguyên trạng** của `database/` từ repo của nhóm CP03 (GitHub `awnpvng/CP03`). Đây là dữ liệu cho
**bước 2 "Lập kế hoạch điều dưỡng"** trong workflow của CarePulse: AI soạn kế hoạch nháp theo NANDA/NIC/NOC → điều dưỡng
duyệt → kế hoạch chính thức → phiếu chăm sóc MS 09/BV-01. Phần sinh y lệnh (bước 1) là của CarePulse, không nằm ở đây.

- Phiên bản nguồn và mã băm từng file: `MANIFEST.json`.
- Đồng bộ lại: `uv run python scripts/sync_cp03_database.py --src <đường dẫn tới database/> --commit <hash>`.
  Kiểm tra bản sao còn khớp: `uv run python scripts/sync_cp03_database.py --check`.
- **Không sửa tay file trong thư mục này.** Sửa ở repo CP03 rồi đồng bộ lại. Riêng 3 file tích hợp (`CAREPULSE_INTEGRATION.md`,
  `anh_xa_nguon_carepulse.csv`, `MANIFEST.json`) là của CarePulse.

## 1. Vì sao để riêng một thư mục (không ghi đè file cũ)

CarePulse đã có một bản **cũ hơn, ít hơn** của chính bộ dữ liệu này, và code đang đọc một phần của nó:

| File cũ trong CarePulse | Code đang dùng | Bản mới tương ứng ở đây |
|---|---|---|
| `pharmacist/tieu_chi.csv`, `thuoc_nguy_co_cao.csv`, `thuoc_de_nham.csv` | `core/nursing/order_checker.py`, `tests/test_nursing_order_checker.py` | `m3_kiem_tra_y_lenh/02_cau_truc/` (thêm cột `nguon_id`) |
| `nurse/order_verification/*.csv` | `order_checker.py` (đường dự phòng) | như trên |
| `nurse/care_plans/` (QT01, sổ tay NIC, phiếu chăm sóc) | không có code đọc | `m2_ke_hoach_cham_soc/` (thêm QT03, QT04, chunk, cột nguồn) |
| `nurse/procedures/van_ban.csv`, `doan.csv` | không có code đọc | `m1_tra_cuu_quy_trinh/02_cau_truc/` |

Thư mục này **chỉ thêm, không sửa** các file trên. Khi team muốn chuyển code sang bản mới, đổi đường dẫn đọc trong code
(ví dụ `order_checker.py` → `knowledge/nurse/cp03_database/m3_kiem_tra_y_lenh/02_cau_truc/`), chạy test, rồi mới xoá bản cũ.
Bản mới chỉ **thêm cột** (`nguon_id`, `tai_lieu`, `anh_goc`…), không đổi tên hay bỏ cột cũ, trừ: sổ tay NIC đổi `nguon_anh`
→ `trang_muc_luc` + `anh_goc`.

## 2. Có gì trong đây

| Module | Dùng cho bước nào của workflow | Nội dung chính |
|---|---|---|
| `m2_ke_hoach_cham_soc/` | **Bước 2: AI soạn kế hoạch điều dưỡng** | Bảng cấu trúc NANDA→mục tiêu→NIC→hành động→NOC của QT01 (COPD), QT03 (suy tim sau NMCT), QT04 (sau PCI); mục lục 550 can thiệp NIC tiếng Việt; chunk RAG; schema + ca mẫu phiếu chăm sóc MS 09/BV-01 |
| `m3_kiem_tra_y_lenh/` | Bước 2 · "lịch thuốc theo y lệnh", điều dưỡng đối chiếu trước khi dùng thuốc | 11 tiêu chí, thuốc nguy cơ cao, cặp tên dễ nhầm, 18 ca y lệnh giả có đáp án |
| `m1_tra_cuu_quy_trinh/` | Hỗ trợ điều dưỡng tra quy trình (giả lập) | 4 văn bản giả lập kiểm soát nhiễm khuẩn, 20 câu hỏi chuẩn |

Chi tiết khung 4–5 tầng (`01_nguon → 02_cau_truc → 03_embedding`, `04_dau_ra`, `05_ca_kiem_thu`), tên cột và trạng thái từng
file: `README.md`. Danh mục mọi file và nguồn: `_chung/danh_muc_du_lieu.csv`.

**Lưu ý đường dẫn:** `README.md` và `agent.md` trong thư mục này viết theo repo CP03 (ví dụ `database/…`, `prototype/…`).
Ở CarePulse hãy đọc `database/` là `knowledge/nurse/cp03_database/`; các script `prototype/…` nằm ở repo CP03.

## 3. Nguồn và Bất biến số 3 (Strict Provenance)

Mọi dòng dữ liệu có mã nguồn CP03 (`_chung/nguon_tai_lieu.csv`). Bảng `anh_xa_nguon_carepulse.csv` nối mã đó với
`source_id` trong `knowledge/sources.yaml`:

- **trùng:** `tt_23_2011_byt` = `src-by-tt23-2011`; `ismp_high_alert_2024` = `src-ismp-highalert-2024`.
- **liên quan:** sách NANDA-NIC-NOC Việt Nam, sổ tay NIC, mẫu phiếu MS 09/BV-01. Cần curator thêm `source_id` riêng.
- **chưa có:** CDC 2007, WHO 2009, ISMP ký hiệu dễ nhầm, ISMP tên thuốc dễ nhầm. Cần curator thêm vào `sources.yaml`
  trước khi AI được hiển thị khuyến cáo dựa trên các nguồn này.
- `gia_lap_cp03` là dữ liệu giả lập, **không** được làm nguồn cho khuyến cáo hiển thị.

Theo AGENTS.md, việc thêm `source_id` vào `sources.yaml` là việc của người curate (Human Curate Only), nên chưa làm trong
lần đồng bộ này.

## 4. Trạng thái duyệt

- QT01: chép tay, chưa đối chiếu lần 2. QT03, QT04: dựng tự động từ OCR, **chưa đối chiếu với sách**, xem `doi_chieu.csv`.
- Chunk `chunks_ocr_nhap.jsonl`: `nhap_ocr_chua_kiem`, chỉ để phát triển; **lọc bỏ** khi trả lời người dùng thật.
- Mọi dữ liệu m1, m3 và ca kiểm thử là giả lập (`nhap_chua_duyet`).
