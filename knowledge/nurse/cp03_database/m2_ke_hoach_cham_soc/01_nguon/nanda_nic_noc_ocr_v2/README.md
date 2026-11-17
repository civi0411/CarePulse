---
id: database_m2_nguon_ocr_v2
type: database
updated: 2026-11-16
---

> Thư mục đổi tên từ `NANDA_NIC_NOC_clean_v2` ngày 16/11/2026. Tên file bên trong và id `nanda2024_p…` giữ nguyên.
> `embedding_candidates.DRAFT.jsonl` là đầu vào: `prototype/nursing-care-plan/src/build_chunks.py` chuyển nó thành
> `../../03_embedding/chunks_ocr_nhap.jsonl` đúng khuôn chung. Mã nguồn trong danh mục: `sach_nanda_nic_noc`.

NANDA NIC NOC — CLEAN V2

json_parts/: 8 JSON mới, schema chuẩn hóa, không ghi đè JSON gốc.
pages.clean.jsonl / blocks.clean.jsonl: nội dung sạch cấu trúc theo trang/khối, còn các bảng cần rà.
review_clean.html: bản đọc để rà bảng và lỗi.
quarantine.jsonl: nội dung đã loại khỏi phần sạch, vẫn giữ để truy vết.
table_rows.review.jsonl: các hàng bảng, KHÔNG tự điền ô chẩn đoán/mục tiêu trống.
embedding_candidates.DRAFT.jsonl: ứng viên sau lọc; CHƯA xác minh OCR y khoa, chưa chia theo tokenizer. Không đồng nghĩa sẵn sàng đưa vào production.
changes.jsonl và audit_after.json: nhật ký và kiểm tra.

Tỷ lệ đủ trang: 100%. Chưa có tỷ lệ đúng ký tự/ngữ nghĩa được đo. Không tự sửa mã NANDA/NIC/NOC, số liệu, liều lượng hoặc hướng dẫn lâm sàng.
Tiêu đề chương giữ theo OCR gốc; các lỗi chính tả nghi ngờ được đánh dấu, chưa tự thay.
Chú thích số đã biểu diễn riêng trong text, giữ nguyên HTML sup.
Nguồn gốc và ảnh trang nằm trong thư mục NANDA_NIC_NOC_RAG/raw_json và NANDA_NIC_NOC_pages đã có.
