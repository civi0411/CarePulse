---
id: database_readme
type: database
updated: 2026-11-16
---

# database/ · Khung dữ liệu cho đề tài "Trợ lý thực hành" (3 module)

Đây là nơi **duy nhất** chứa dữ liệu mà prototype đọc. Luật của vùng: [`agent.md`](agent.md).

Mọi module dùng **cùng một khung 4 tầng**, nên code viết cho module này dùng lại được cho module kia.

```
database/
├── README.md                     ← file này: khung, quy ước, trạng thái
├── agent.md                      ← luật cho agent khi đọc/ghi vùng này
├── _chung/
│   ├── chunk.schema.json         ← khuôn chunk dùng chung cho cả 3 module
│   ├── nguon_tai_lieu.csv        ← DANH MỤC NGUỒN (11): 3 sách, 5 hướng dẫn/văn bản công khai, 1 biểu mẫu, 1 nguồn giả lập
│   └── danh_muc_du_lieu.csv      ← DANH MỤC DỮ LIỆU: mỗi file 1 dòng (loại, số dòng, các trường, nguồn) — sinh tự động
│
├── m1_tra_cuu_quy_trinh/         ← Vấn đề 1: trả lời quy trình, quy định có trích nguồn
├── m2_ke_hoach_cham_soc/         ← Vấn đề 2: lập kế hoạch chăm sóc NANDA-I/NIC/NOC
└── m3_kiem_tra_y_lenh/           ← Vấn đề 3: kiểm tra y lệnh thuốc
        ├── 01_nguon/             tầng 1 · bản gốc đã làm sạch (OCR, văn bản tải về). Chỉ đọc
        ├── 02_cau_truc/          tầng 2 · bảng có id ổn định (CSV). NGUỒN SỰ THẬT của module
        ├── 03_embedding/         tầng 3 · chunk sinh ra từ tầng 2 (JSONL theo _chung/chunk.schema.json)
        ├── 04_dau_ra/            tầng 4 · định dạng đầu ra của module (JSON Schema + ca mẫu giả)
        └── 05_ca_kiem_thu/      tầng 5 · bộ ca có đáp án để đo (câu hỏi chuẩn, y lệnh giả…)
```

**Luồng dữ liệu một chiều:** `01_nguon → 02_cau_truc → 03_embedding`. Sửa dữ liệu thì sửa ở tầng 2, rồi sinh lại
tầng 3. Không sửa tay tầng 3. Tầng 4 không chứa dữ liệu, chỉ là hợp đồng đầu ra. Tầng 5 là bộ ca kiểm thử có đáp án,
dùng để đo, **không** đưa vào kho tri thức (tránh mô hình "thấy đáp án").

**Mock data (17/11/2026):** m1 và m3 đã có dữ liệu **giả lập** để chạy thử code: văn bản mã `GL-…`, `pham_vi = gia_lap`,
y lệnh giả, mọi dòng `trang_thai = nhap_chua_duyet`. Code kiểm thử: `prototype/kiem-thu-database/`.

---

## 0. Nguồn của dữ liệu (cập nhật 17/11/2026)

- **Mọi dòng dữ liệu đều truy được nguồn**, trực tiếp qua cột `nguon_id` / `tai_lieu` (CSV), trường `nguon_id` /
  `_nguon_id` (JSON) hoặc `nguon.tai_lieu` (chunk); hoặc gián tiếp qua bảng cha (ví dụ `hanh_dong.csv` → `nhom_can_thiep.csv`
  → `muc_tieu.csv` → `chan_doan.csv`).
- Mã nguồn tra trong `_chung/nguon_tai_lieu.csv`: tên, tác giả, năm, bản quyền, file gốc hoặc **URL** và kết quả kiểm tra link.
- **Dữ liệu giả lập cũng có nguồn:** `gia_lap_cp03` (nhóm soạn) đi kèm nguồn tham khảo công khai mà nhóm dựa vào.
- Link chưa kiểm tra được (máy chủ chặn truy cập tự động, cần người mở thử): `who_hand_hygiene_2009`, `ismp_confused_names`,
  `tt_23_2011_byt`.
- Kiểm tra và sinh lại danh mục dữ liệu: `python -X utf8 prototype/kiem-thu-database/src/kiem_tra_nguon.py` (phải ra `LỖI (0)`).
  Thêm dữ liệu mới thì **phải** thêm nguồn vào `nguon_tai_lieu.csv` trước và ghi `nguon_id` cho từng dòng.

## 1. Quy ước chung

| Việc | Quy ước |
|---|---|
| Tên thư mục, file | Chữ thường, không dấu, gạch dưới. Module: `m<số>_<tên>`. Tầng: `0<số>_<tên>` |
| CSV | UTF-8 **có BOM**, dấu phẩy, dòng đầu là tên cột. Đọc bằng `encoding="utf-8-sig"` |
| JSONL | UTF-8 không BOM, mỗi dòng 1 đối tượng JSON |
| Id | Ổn định, không đổi khi sửa chữ; phân tầng bằng dấu chấm (bảng dưới) |
| Nguồn | Mọi bản ghi tầng 2 có cột trang hoặc mục của tài liệu gốc |
| Vector | **Không lưu trong repo.** Lưu ở kho vector của prototype, khoá bằng `id` + `text_hash` |
| Trạng thái duyệt | Chunk: `nhap_ocr_chua_kiem` → `da_cau_truc_chua_duyet_chuyen_mon` → `da_duyet`. Cột `trang_thai` trong CSV tiêu chí, ca kiểm thử: `nhap_chua_duyet` → `da_duyet`. Chỉ `da_duyet` được dùng khi thử với người dùng thật |
| Dữ liệu người bệnh | Không có ở bất kỳ tầng nào. Ca mẫu ở tầng 4 là **ca giả**, trường định danh ghi `[ĐÃ CHE]` |

**Bảng id:**

| Module | Id | Ví dụ | Nghĩa |
|---|---|---|---|
| m1 | `vb<3 số>` | `vb001` | một văn bản |
| m1 | `vb<3 số>.d<3 số>` | `vb001.d012` | đoạn thứ 12 của văn bản 001 |
| m1 | `ch<3 số>` | `ch007` | câu hỏi chuẩn số 7 |
| m2 | `qt<2 số>` | `qt01` | quy trình 01 của sách |
| m2 | `qt01.cd2.mt1.nh3.hd05` | | quy trình › chẩn đoán › mục tiêu › nhóm can thiệp › hành động |
| m2 | `qt01.cd2.mt1.lg1` | | lượng giá 1 của mục tiêu 1 |
| m2 | mã NIC 4 số | `3140` | can thiệp trong sổ tay NIC |
| m3 | `tc<3 số>` | `tc001` | một tiêu chí kiểm tra |
| m3 | `nc<3 số>`, `dn<3 số>` | `nc001` | thuốc nguy cơ cao; cặp thuốc dễ nhầm |

---

## 2. Cấu trúc dữ liệu từng module

### m1 · Tra cứu quy trình, quy định

| Tầng | File | Nội dung | Trạng thái |
|---|---|---|---|
| 01_nguon | *(trống)* | Văn bản gốc đã tách chữ, mỗi văn bản 1 thư mục `vb001/` | Chưa có văn bản thật |
| 02_cau_truc | `van_ban.csv` | Danh mục văn bản | **Mock:** 4 văn bản giả lập về kiểm soát nhiễm khuẩn (3 hiệu lực, 1 bản cũ hết hiệu lực để thử phiên bản) |
| | `doan.csv` | Văn bản tách thành đoạn theo mục | **Mock:** 17 đoạn |
| 03_embedding | `chunks_m1.jsonl` | 1 đoạn = 1 chunk, `loai = doan_van_ban`; chỉ văn bản `hieu_luc` | **Mock:** 15 chunk |
| 05_ca_kiem_thu | `cau_hoi_chuan.csv` | Câu hỏi + đáp án + đoạn nguồn + `trang_thai_mong_doi` | **Mock:** 20 câu (17 có nguồn, 1 ngoài phạm vi, 2 không có nguồn) |
| 04_dau_ra | `tra_loi.schema.json` | Câu trả lời + mảng `trich_dan` (mã, phiên bản, mục, trích nguyên văn) | Đã có |

- `van_ban.csv`: `id, ma_van_ban, ten, loai, don_vi_ban_hanh, phien_ban, ngay_hieu_luc, trang_thai, pham_vi, duong_dan, ghi_chu`
  - `trang_thai`: `hieu_luc` | `het_hieu_luc`. Chỉ văn bản `hieu_luc` được sinh chunk.
  - `pham_vi`: `cong_khai` | `noi_bo` | `gia_lap`. Văn bản `noi_bo` chỉ thêm khi được phép.
- `doan.csv`: `id, van_ban_id, stt, muc, tieu_de_muc, noi_dung, trang`
- `05_ca_kiem_thu/cau_hoi_chuan.csv`: `id, cau_hoi, dap_an, doan_id, chu_de, trang_thai_mong_doi, nguoi_duyet, trang_thai`
  - `doan_id` để trống khi không có nguồn; nhiều đoạn thì cách nhau bằng `;`.
  - `trang_thai_mong_doi`: `tra_loi_duoc` | `khong_du_nguon` | `ngoai_pham_vi` (khớp enum trong `tra_loi.schema.json`).

### m2 · Lập kế hoạch chăm sóc (NANDA-I / NIC / NOC)

| Tầng | Thư mục / file | Nội dung | Trạng thái |
|---|---|---|---|
| 01_nguon | `nanda_nic_noc_ocr_v2/` | OCR **cả cuốn** sách quy trình: 373 trang, 1.253 khối, 980 hàng bảng, 21 chương | Đủ trang 100%; **chưa đo độ đúng ký tự**; 224 bảng nối trang chờ rà |
| 02_cau_truc | `nanda_nic_noc/muc_luc.csv` | 21 quy trình, trang, trạng thái số hoá | Đủ |
| | `nanda_nic_noc/qt01_copd/` | 6 CSV + `noi_dung.md` của quy trình 01 | **Đủ, 0 lỗi toàn vẹn** (8 chẩn đoán, 12 mục tiêu, 39 nhóm can thiệp, 276 hành động) |
| | `nanda_nic_noc/qt03_suy_tim_nmct/`, `qt04_can_thiep_mach_vanh/` | 2 quy trình **tim mạch**, cùng khuôn 6 CSV + `noi_dung.md`, thêm `doi_chieu.csv` | **Dựng tự động từ OCR ngày 17/11/2026, 0 lỗi toàn vẹn, CHƯA đối chiếu với sách.** QT03: 11 chẩn đoán, 158 hành động; QT04: 10 chẩn đoán, 145 hành động |
| | `sotay_nic/` | Mục lục 550 can thiệp NIC tiếng Việt; chi tiết 2 can thiệp | Mục lục đủ |
| 03_embedding | `chunks_qt01.jsonl`, `chunks_qt03.jsonl`, `chunks_qt04.jsonl` | 39 + 19 + 16 chunk từ bảng cấu trúc, `trang_thai = da_cau_truc_chua_duyet_chuyen_mon` | **Nguồn để gợi ý và trích dẫn** (QT03, QT04 cần đối chiếu theo `doi_chieu.csv` trước khi thử với người dùng thật) |
| | `chunks_sotay_nic.jsonl` | 552 chunk sổ tay NIC: 550 mục lục (`muc_luc_nic`) + 2 can thiệp chi tiết (`can_thiep_nic`) | Tra tên, mã NIC tiếng Việt |
| | `chunks_ocr_nhap.jsonl` | 1.006 khối OCR của **cả 21 quy trình**, gắn `quy_trinh` theo số trang; `trang_thai = nhap_ocr_chua_kiem` | **Chỉ để phát triển, thử tìm kiếm.** Không dùng để trả lời người dùng thật |
| 04_dau_ra | `phieu_cham_soc/` | Phiếu chăm sóc MS 09/BV-01: đặc tả, schema, ca giả | Đã có |

Cây dữ liệu tầng 2 (chi tiết cột ở `m2_ke_hoach_cham_soc/02_cau_truc/README.md`):

```
Quy trình ──< Chẩn đoán (NANDA) ──< Mục tiêu ──┬──< Lượng giá ──> NOC (mã + chỉ số)
                                               └──< Nhóm can thiệp ──> NIC (mã) ──< Hành động + Lý do
```

**Liên kết về sách gốc:** mọi chunk có `nguon.tai_lieu`. Với m2, mã này phải có trong `_chung/nguon_tai_lieu.csv`:

| `tai_lieu` | Sách | File gốc trong `raw_data/` | Đã vào database |
|---|---|---|---|
| `sach_nanda_nic_noc` | Quy trình điều dưỡng theo NANDA - NIC - NOC (BV ĐH Y Dược TP.HCM) | `giaiphap02/NANDA_NIC_NOC.pdf` | OCR 373/373 trang; cấu trúc 1/21 quy trình (QT01) |
| `sotay_nic_t1`, `sotay_nic_t2` | Sổ tay hướng dẫn can thiệp chăm sóc điều dưỡng, Tập 1 và 2 (NIC tiếng Việt) | `giaiphap02/sotay_chamsoc_dieuduong_01/`, `…_02/` (ảnh chụp, chỉ một phần sách) | Mục lục 550 can thiệp; chi tiết 2 can thiệp |

Cột `anh_goc` (sổ tay) trỏ thẳng tới file ảnh chụp để đối chiếu. Mục lục Tập 1 chỉ có `trang_muc_luc` (số La Mã) vì không xác định được ảnh tương ứng.

**Hai nguồn cho cùng một cuốn sách, vai trò khác nhau:**

| | `01_nguon/nanda_nic_noc_ocr_v2/` | `02_cau_truc/nanda_nic_noc/` |
|---|---|---|
| Phủ | Cả sách (21 quy trình) | 1 quy trình (QT01) |
| Dạng | Khối chữ và hàng bảng theo trang, id `nanda2024_p<trang>_b<khối>` | Bảng quan hệ, id `qt01.cd1…` |
| Độ tin cậy | OCR máy, chưa kiểm | Chép và đối chiếu thủ công |
| Dùng để | **Nguyên liệu** dựng tầng 2 cho các quy trình còn lại | **Nguồn sự thật** để gợi ý và trích dẫn |

Lưu ý số trang: tầng 1 dùng `reader_page` (thứ tự trang trong file PDF, 1–373); tầng 2 dùng `trang` (số trang **in**
trên sách). Quan hệ: `reader_page = trang + 20` cho phần thân sách (trang 1 của sách là `reader_page` 21).

### m3 · Kiểm tra y lệnh thuốc

| Tầng | File | Nội dung | Trạng thái |
|---|---|---|---|
| 01_nguon | *(trống)* | Văn bản quy định về y lệnh, thuốc nguy cơ cao | Chưa có; chờ Điều dưỡng trưởng chốt phạm vi |
| 02_cau_truc | `tieu_chi.csv` | Mỗi dòng 1 tiêu chí kiểm tra, có nguồn | **Mock:** 11 tiêu chí (đủ trường, ký hiệu dễ nhầm, nguy cơ cao, tên dễ nhầm, trùng hoạt chất) |
| | `thuoc_nguy_co_cao.csv` | Danh mục thuốc nguy cơ cao | **Mock:** 11 hoạt chất theo danh mục công khai của ISMP |
| | `thuoc_de_nham.csv` | Cặp thuốc nhìn giống, đọc giống | **Mock:** 7 cặp theo danh mục công khai của ISMP |
| 05_ca_kiem_thu | `y_lenh_gia.jsonl` | Tờ y lệnh giả + `canh_bao_mong_doi` (stt, tieu_chi_id) | **Mock:** 18 ca |
| 03_embedding | `chunks_tieu_chi.jsonl` | Chỉ để lớp diễn đạt tra nguồn; **việc kiểm tra chạy bằng quy tắc** | Chưa có |
| 04_dau_ra | `kiem_tra_y_lenh.schema.json` | Y lệnh vào, danh sách cảnh báo ra | Đã có |

- `tieu_chi.csv`: `id, nhom, ten, dieu_kien_kich_hoat, truong_lien_quan, muc_do, noi_dung_canh_bao, nguon_van_ban, nguon_muc, nguoi_duyet, trang_thai`
  - `nhom`: `du_truong` | `thuoc_nguy_co_cao` | `thuoc_de_nham` | `nam_dung` | `khac`
  - `muc_do`: `can_xac_minh` | `canh_bao_cao`
  - `dieu_kien_kich_hoat`: mã quy tắc máy đọc được (ví dụ `thieu_truong:lieu`, `danh_muc:thuoc_nguy_co_cao`, `hoat_chat:kali clorid&duong_dung:tinh mach&thieu:dung_moi_pha`). Mã mới phải thêm vào hàm `dieu_kien()` trong `prototype/kiem-thu-database/src/run_m3.py`.
- **Không tự soạn nội dung tiêu chí.** Mỗi dòng phải lấy từ văn bản có nguồn và có `nguoi_duyet`. Mock hiện tại ghi nguồn công khai (TT 23/2011/TT-BYT, danh mục ISMP); điều khoản cụ thể còn `[CẦN XÁC MINH]`.

---

## 3. Việc tiếp theo cho dev

1. **m2:** người có chuyên môn đối chiếu QT03, QT04 với sách theo `doi_chieu.csv` (lỗi OCR đã sửa, chỗ nghi ngờ, lý do chưa tách theo hành động). Dựng tiếp QT05, QT08 bằng
   `python -I -X utf8 prototype/nursing-care-plan/src/ocr_to_qt.py qt05 qt05_<ten>` rồi thêm `thu_muc` vào `muc_luc.csv`. Kiểm tra:
   `python -I -X utf8 prototype/nursing-care-plan/src/kb.py` phải ra `LỖI (0)`.
2. **m2:** sinh lại và kiểm tra mọi chunk: `python -I -X utf8 prototype/nursing-care-plan/src/build_chunks.py`
   (phải ra `LỖI (0)`), rồi embedding các file `chunks_*.jsonl`. Khi trả lời người dùng thật, lọc bỏ chunk `nhap_ocr_chua_kiem`.
3. **m1:** điền `van_ban.csv`, `doan.csv` từ hướng dẫn công khai; soạn 30 dòng `cau_hoi_chuan.csv`.
4. **m3:** chờ phạm vi và nguồn tiêu chí; trước mắt viết bộ kiểm tra "đủ trường" theo schema tầng 4.
5. Mọi đầu ra của prototype phải hợp lệ theo schema ở `04_dau_ra/` của module tương ứng.
