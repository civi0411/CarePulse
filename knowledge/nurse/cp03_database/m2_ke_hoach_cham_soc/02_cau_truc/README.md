---
id: database_m2_cau_truc
type: database
updated: 2026-11-11
loader: prototype/nursing-care-plan/src/kb.py
---

# Bản số hoá kho bài toán 2 (chữ + bảng)

Agent chép tay từ ảnh scan/ảnh chụp ngày 11/11/2026. **Chưa đối chiếu lần 2.** Mỗi dòng có cột `trang` để kiểm lại
với ảnh gốc. Sách có bản quyền: chỉ dùng nội bộ cho nghiên cứu và POC (`raw_data/giaiphap02/README.md`).

## 1. Nguyên tắc quản lý dữ liệu

| Loại nội dung | Định dạng | Vì sao |
|---|---|---|
| **Chữ** (giải thích từ ngữ, các bước quy trình, lưu ý) | `noi_dung.md`, có `<!-- trang N -->` | Đọc liền mạch, dùng làm ngữ cảnh/trích dẫn |
| **Bảng** (kế hoạch chăm sóc, mục lục, danh sách hành động) | `.csv` UTF-8 có BOM, **mỗi tầng 1 file**, nối nhau bằng `id` | Mở/sửa được bằng Excel; máy đọc được; kiểm tra toàn vẹn được |

- **Một nguồn sự thật cho mỗi thông tin.** Bảng không chép lại vào `.md`, chữ không chép lại vào `.csv`.
- **Sửa dữ liệu:** sửa thẳng CSV, giữ nguyên `id`, rồi chạy kiểm tra:
  `python -I -X utf8 prototype/nursing-care-plan/src/kb.py` (từ gốc repo). Phải ra `LỖI (0)`.
- **Thêm quy trình mới:** tạo `nanda_nic_noc/qtNN_<slug>/` với đúng 6 CSV + `noi_dung.md`, cập nhật `so_hoa`,
  `thu_muc` trong `nanda_nic_noc/muc_luc.csv`.
- Ô gộp trong sách (một "Lý do" cho nhiều hành động) được **chép lặp lại** và đánh dấu `ly_do_o_gop = co`.

## 2. Cấu trúc

```
02_cau_truc/
├── nanda_nic_noc/
│   ├── muc_luc.csv                 # 21 quy trình: trang sách, ảnh PDF (đã kiểm: ảnh = trang + 19), trạng thái số hoá
│   └── qt01_copd/                  # Quy trình 01 – đợt cấp COPD (trang 1–27) — ĐÃ SỐ HOÁ ĐỦ
│       ├── noi_dung.md             # CHỮ: giải thích từ ngữ, 5 bước, 8 chẩn đoán + mã NANDA, lưu ý, phụ lục
│       ├── chan_doan.csv           # BẢNG tầng 1 (8):  id, chan_doan, ten_chan_doan, lien_quan, ma_nanda, …
│       ├── muc_tieu.csv            # BẢNG tầng 2 (12): id, chan_doan_id, muc_tieu, luong_gia_nguyen_van
│       ├── luong_gia.csv           # BẢNG tầng 3a (29): id, muc_tieu_id, ket_qua, chu_thich → NOC, chi_so_noc
│       ├── nhom_can_thiep.csv      # BẢNG tầng 3b (39): id, muc_tieu_id, ten_nhom, chu_thich → NIC
│       ├── hanh_dong.csv           # BẢNG tầng 4 (276): id, nhom_id, hanh_dong, ly_do, ly_do_o_gop
│       └── chu_thich.csv           # 42 chú thích trang 27: so → NIC/NOC, mã, tên tiếng Anh
└── sotay_nic/
    ├── muc_luc.csv                 # 550 can thiệp NIC tiếng Việt (Tập 1 + Tập 2): mã, tên, phần, nhóm, trang
    ├── can_thiep.csv               # can thiệp đã quét chi tiết: 0200, 0140 (mã, tên, định nghĩa)
    └── hanh_dong.csv               # 44 hành động của 2 can thiệp trên
```

**Mã định danh** (ổn định, không đổi khi sửa chữ): `qt01.cd2.mt1.nh3.hd05` = quy trình 01 › chẩn đoán 2 ›
mục tiêu 1 › nhóm can thiệp 3 › hành động 5.

**Cây dữ liệu** (đúng cấu trúc Bảng kế hoạch chăm sóc của sách, trang xii):

```
Chẩn đoán (NANDA) ──< Mục tiêu ──< Lượng giá (NOC + chỉ số)
                              └──< Nhóm can thiệp (NIC) ──< Hành động + Lý do
```

Một chẩn đoán có thể có nhiều mục tiêu (ví dụ chẩn đoán 2 có 3 mục tiêu). Một mã NIC xuất hiện ở nhiều chẩn đoán
với hành động khác nhau (ví dụ 3390 Hỗ trợ thông khí dùng ở 5 chẩn đoán).

## 3. Trình đọc `kb.py` làm được gì

- `load_procedure()`: ráp 6 CSV thành cây; gắn tên tiếng Việt của NIC từ mục lục sổ tay.
- `validate()`: kiểm tra trùng id, khoá ngoại, chú thích đúng hệ (NIC cho can thiệp, NOC cho lượng giá), định dạng
  chỉ số NOC, mã NIC có trong sổ tay.
- `chunks()`: mỗi nhóm can thiệp thành 1 đoạn văn có metadata (`chan_doan_id`, `ma_nanda`, `ma_nic`, `trang`,
  `nguon`), làm nguồn trích dẫn cho gợi ý (RAG).
- `--json OUT`: xuất toàn bộ ra 1 file JSON cho app.

## 4. Kiểm tra chéo và điểm cần xác nhận

| Kết quả | Chi tiết |
|---|---|
| ✅ 24/24 mã NIC của QT01 có trong mục lục sổ tay | Hai bản chép độc lập khớp mã → mã số đáng tin |
| ⚠ Tên tiếng Việt của cùng mã NIC **khác nhau giữa 2 sách** | Ví dụ 3302: "Quản lý thông khí cơ học: không xâm nhập" (sách quy trình) / "Quản lý thở máy: Không xâm lấn" (sổ tay); 5820: "Giảm lo âu" / "Giảm lo lắng". `kb.py` giữ cả hai (`ten_nhom` và `ten_vn_sotay`) |
| ⚠ `[MÂU THUẪN NGUỒN]` chú thích 19 | Trang 27 in NOC **1221** Anxiety level; trang xiv cùng sách ghi **1211** Mức độ lo âu |
| ⚠ Lỗi in của sách | Chú thích 15 "Enery conservation"; nhóm V và W ở mục lục sổ tay Tập 2 cùng tên "Chăm sóc nuôi dạy trẻ" |
| ⚠ Thiếu số trang | 7 mục trong mục lục sổ tay (6484, 6489, 8880, 6652, 7380, 7400, 7410): số trang bị cắt trên ảnh chụp |
| ℹ Chẩn đoán 6 không có mã NANDA | Sách chỉ trích King et al., 2008 |
| ℹ Mục lục sổ tay Tập 2 có thể thiếu trang | Ảnh chụp không có số trang mục lục; nếu có mục nằm giữa trang 42–44 hoặc 165–167 thì đang thiếu |

## 5. Cập nhật 17/11/2026: liên kết ảnh gốc của sổ tay

- `sotay_nic/muc_luc.csv`: cột `nguon_anh` được tách thành `trang_muc_luc` (số La Mã, Tập 1) và `anh_goc` (đường dẫn đầy đủ
  tới ảnh chụp trong `raw_data/giaiphap02/…`, Tập 2: 283 dòng).
- `sotay_nic/can_thiep.csv`: cột `nguon_anh` (tên bị cắt bằng `…`) đổi thành `anh_goc` với đường dẫn đầy đủ.
- Mã nguồn của từng cuốn: `database/_chung/nguon_tai_lieu.csv`. Chunk sinh bằng `prototype/nursing-care-plan/src/build_chunks.py`.

## 6. Cập nhật 17/11/2026: QT03, QT04 dựng tự động từ OCR

- Công cụ: `prototype/nursing-care-plan/src/ocr_to_qt.py <qtNN> <thu_muc>`. Đọc `01_nguon/nanda_nic_noc_ocr_v2/blocks.clean.jsonl`,
  ghép bảng kế hoạch chăm sóc qua nhiều trang (xử lý ô gộp hàng), lấy mã NANDA từ chú thích ở bảng Nội dung, mã NIC/NOC từ
  danh sách chú thích cuối chương.
- Khác với QT01 (chép tay): **không tự suy luận nội dung**; chỉ sửa lỗi chính tả OCR theo danh sách cố định trong code.
- Mỗi thư mục có `doi_chieu.csv`: `sua_loi_ocr` (đã sửa), `nghi_loi_ocr` (chưa sửa), `lech_cot`, `nhom_khong_ma_nic`,
  `ly_do_chua_tach` (sách gộp ô Lý do cho nhiều hành động → lý do để ở cột mới `ly_do_chung` của `nhom_can_thiep.csv`).
- Mã NANDA của yếu tố liên quan (ví dụ QT03 chẩn đoán 9: Deficient knowledge 00126) ghi ở cột `ghi_chu`, không ở `ma_nanda`.
- `nhom_can_thiep.csv` của QT03, QT04 có thêm cột `ly_do_chung`; `chu_thich` để trống khi sách không gắn mã NIC.
