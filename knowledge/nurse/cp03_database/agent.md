# AGENT.md — Vùng DỮ LIỆU PROTOTYPE (`database/`)

Đọc `agent.md` ở gốc repo trước. File này chỉ ghi luật riêng của vùng dữ liệu. Khung thư mục, tên cột, id và trạng
thái từng file: [`README.md`](README.md) (**đọc trước khi sinh mã hoặc dữ liệu**).

**Đường dẫn trong vùng này tính từ `database/`.** Trỏ ra ngoài thì viết từ gốc repo.

## 1. Mục đích

Chứa dữ liệu mà prototype đọc, cho đề tài "Trợ lý thực hành" gồm 3 module:
`m1_tra_cuu_quy_trinh`, `m2_ke_hoach_cham_soc`, `m3_kiem_tra_y_lenh`. Mỗi module có 4 tầng:
`01_nguon → 02_cau_truc → 03_embedding`, và `04_dau_ra` (hợp đồng đầu ra).

Phân vai với các vùng khác:
- `raw_data/`: dữ liệu thực địa (phỏng vấn, minh chứng), rubric, **file gốc** của tài liệu chuyên môn (PDF,
  ảnh). Không chứa dữ liệu cho prototype nữa.
- `database/`: bản đã làm sạch, đã cấu trúc, chunk và định dạng đầu ra.
- `prototype/`: mã nguồn. **Chỉ đọc** `database/`, không ghi.

## 2. Luật

1. **Tầng 2 (`02_cau_truc/`) là nguồn sự thật.** Sửa dữ liệu ở đây, giữ nguyên `id`. Tầng 3 luôn **sinh lại** từ
   tầng 2, không sửa tay.
2. **Tầng 1 (`01_nguon/`) chỉ đọc.** Không sửa bản OCR; lỗi OCR ghi vào tầng 2 kèm ghi chú.
3. **Không tự điền nội dung y khoa.** Không suy ra mã NANDA/NIC/NOC, liều, tiêu chí thuốc, ô chẩn đoán hay mục tiêu
   bị trống trong bảng OCR. Thiếu thì để trống và ghi `[CẦN ĐỐI CHIẾU trang N]`.
4. **Giữ đúng khuôn:**
   - chunk theo `_chung/chunk.schema.json`; `nguon.tai_lieu` phải có trong `_chung/nguon_tai_lieu.csv` (m2) hoặc `van_ban.csv` (m1). Thêm sách mới thì thêm 1 dòng vào danh mục nguồn trước;
   - đầu ra theo schema ở `04_dau_ra/` của module;
   - CSV là UTF-8 có BOM;
   - tên file chữ thường, không dấu.
5. **Trạng thái duyệt** phải ghi thật: dữ liệu lấy từ OCR chưa kiểm là `nhap_ocr_chua_kiem`; chỉ người có chuyên
   môn mới chuyển sang `da_duyet`. Agent không tự đặt `da_duyet`.
6. **Không có dữ liệu người bệnh.** Ca mẫu là ca giả. Không đưa ảnh phiếu, hồ sơ thật vào vùng này và không mở
   chúng bằng công cụ AI.
7. **Không lưu vector, khoá API, file trên 50 MB.** Sách có bản quyền: chỉ dùng nội bộ.
8. Thêm module, tầng, file hoặc đổi tên cột: cập nhật `README.md` trong cùng lần sửa, và sửa mọi đường dẫn trỏ tới
   (`prototype/**`, `agent.md` gốc).

## 3. Kiểm tra sau khi sửa

- m2: `python -I -X utf8 prototype/nursing-care-plan/src/kb.py` (từ gốc repo) phải ra `LỖI (0)`.
- Kiểm tra nguồn của mọi dữ liệu và sinh lại `_chung/danh_muc_du_lieu.csv`: `python -X utf8 prototype/kiem-thu-database/src/kiem_tra_nguon.py` phải ra `LỖI (0)`.
- Sinh lại và kiểm tra mọi chunk: `python -I -X utf8 prototype/nursing-care-plan/src/build_chunks.py` phải ra `LỖI (0)` (chỉ kiểm tra: thêm `--check`).
- JSON và JSONL phải đọc được bằng `json.loads` từng dòng; ca mẫu ở tầng 4 phải hợp lệ theo schema cùng thư mục.
