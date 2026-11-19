---
id: database_m2_phieu_cham_soc
type: database
problem: Bài toán 2 – kế hoạch chăm sóc NANDA-I/NIC/NOC
nguon_cau_truc: raw_data/giaiphap02/example_chamsoc/ (ảnh phiếu thật, chỉ lấy bố cục; không commit)
updated: 2026-11-16
---

# Định dạng đầu ra: PHIẾU CHĂM SÓC (MS: 09/BV-01)

**Đầu ra cuối của app không phải bảng kế hoạch 5 cột của sách** (chẩn đoán · mục tiêu · can thiệp · lý do · lượng
giá). Đầu ra cuối là **phiếu chăm sóc** điều dưỡng ghi theo **dòng thời gian**: mỗi lần chăm sóc là một dòng có ngày,
giờ, phần *theo dõi diễn biến* và phần *thực hiện y lệnh / chăm sóc*.

Bố cục lấy từ 14 ảnh phiếu thật trong `example_chamsoc/`. Chỉ ghi lại **cấu trúc và cách viết**. Không chép tên, số
vào viện, giường, chẩn đoán, diễn biến hay chữ ký nào. Ảnh gốc không đưa lên repo.

| File | Dùng để |
|---|---|
| `README.md` | Đặc tả (file này) |
| `phieu_cham_soc.schema.json` | JSON Schema của đầu ra, dùng làm hợp đồng giữa model và giao diện |
| `mau_phieu_cham_soc_gia.json` | Ca giả hoàn chỉnh (COPD, 6 dòng), máy đọc được |
| `mau_phieu_cham_soc_gia.md` | Cùng ca giả, dựng lại đúng bố cục phiếu để người xem |

---

## 1. Hai lớp dữ liệu

```
Lớp 1 · KẾ HOẠCH (đã có ở database/m2_ke_hoach_cham_soc/02_cau_truc/nanda_nic_noc/)       Lớp 2 · PHIẾU CHĂM SÓC (định dạng in, file này)
Chẩn đoán NANDA → Mục tiêu → NIC + Lý do → NOC  ──►  Ngày | Giờ | Theo dõi diễn biến | Thực hiện y lệnh/chăm sóc | Ký tên
```

- **Lớp 1** quyết định *cần theo dõi gì* và *cần làm gì*.
- **Lớp 2** là cách điều dưỡng **ghi lại** việc đó trên phiếu.
- Mã NANDA, NIC, NOC **không in ra phiếu**. Mỗi dòng giữ chúng trong trường ẩn `lien_ket`, để truy được nguồn và để
  điều dưỡng trưởng rà soát.

| Cột phiếu | Lấy từ lớp 1 | Ví dụ |
|---|---|---|
| **Theo dõi diễn biến** | Dữ liệu **nhận định** do điều dưỡng nhập, kèm các **chỉ số lượng giá (NOC)** cần theo dõi | "- NB khó thở khi gắng sức, thở co kéo nhẹ cơ hô hấp phụ…" |
| **Thực hiện y lệnh/ chăm sóc** | **Hành động NIC** đã làm, kèm các việc theo y lệnh BS | "- Hướng dẫn NB ho hiệu quả…" (`qt01.cd1.mt1.nh4.hd01`) |

---

## 2. Bố cục phiếu

**Phần đầu:**
- Logo; tên phiếu "PHIẾU CHĂM SÓC"; dòng "Y tá (điều dưỡng) ghi"; "Phiếu số"; "MS: 09/BV-01"; "Số vào viện".
- Thông tin người bệnh:
  - Họ tên người bệnh, Tuổi, ☐ Nam ☐ Nữ;
  - Số giường, Buồng, Chẩn đoán.

  Tất cả là **PII**: app **không nhận, không sinh** các trường này. Giao diện để trống hoặc ghi `[MASKED]`.

**Bảng chính, 5 cột:** `Ngày` · `Giờ, phút` · `Theo dõi diễn biến` · `Thực hiện y lệnh/ chăm sóc` · `Ký tên`.

**Chân trang:** mã biểu mẫu in sẵn, dạng `…_V`.

---

## 3. Các loại dòng (`loai`)

| `loai` | Khi nào | Theo dõi diễn biến | Thực hiện y lệnh/ chăm sóc |
|---|---|---|---|
| `nhan_benh` | Lúc nhận NB vào khoa | **Dòng dài nhất.** Mở đầu "Nhận bệnh từ … lúc …", rồi đủ checklist mục 4 | "Đã thực hiện đánh giá ban đầu + giáo dục sức khỏe (xem phiếu GDSK)", các can thiệp, "Đã báo BS thăm khám sau đánh giá ban đầu", "Theo dõi tiếp" |
| `theo_doi` | Các lần thăm trong ca | Ngắn, chỉ ghi điểm **thay đổi** | "Thực hiện y lệnh thuốc", can thiệp mới, "Tiếp tục theo dõi" |
| `dem` | Ban đêm, NB ngủ | "NB ngủ yên, thở êm, không đánh thức để thăm hỏi, đo sinh hiệu…" | "Tiếp tục theo dõi" |
| `ban_giao_tua` | Cuối ca, trước khi giao | Đủ checklist mục 4 | "Đo DHST", "Thực hiện y lệnh thuốc", rồi "Bàn giao tua sau chăm sóc:" và các dòng con `+` (mục 5) |
| `nhan_ca` | Đầu ca mới | Tóm tắt tình trạng | Mở đầu "Nhận trực 7h30", "Thăm hỏi và đánh giá tình trạng NB", hướng dẫn và can thiệp |
| `thu_thuat` | Trước hoặc sau thủ thuật (nội soi, đặt hay rút kim luồn…) | Tình trạng trước hoặc sau | "Chuẩn bị NB", "Bàn giao NB vào phòng …", mô tả thủ thuật và biến chứng (có hay không) |
| `sua_ho_so` | Sửa hoặc bổ sung dòng trước | Mở đầu "Sửa hồ sơ:", rồi nội dung đúng | "Tiếp tục theo dõi" |

---

## 4. Checklist cột "Theo dõi diễn biến" (theo hệ cơ quan)

Đây là thứ tự viết quan sát được trên phiếu. Mỗi ý là một dòng, bắt đầu bằng `- `, viết tắt `NB`.

1. **Tri giác, tuần hoàn, da:** tỉnh hay không, tiếp xúc, chi ấm, mạch rõ, da niêm (hồng/nhạt), thể trạng.
2. **Triệu chứng chính** của bệnh: hô hấp, tiêu hoá…; sốt hay không.
3. **Đau:** vị trí, tính chất, điểm đau **`V:x`** (thang 0–10).
4. **Dinh dưỡng:** ăn uống (kém/khá/tốt), buồn nôn, nôn.
5. **Bài tiết:** tiểu (tự chủ, gắt buốt), tiêu (số lần, tính chất).
6. **Vận động và nguy cơ ngã:** đi lại được hay cần hỗ trợ; **nguy cơ ngã thấp / trung bình / cao**.
7. **Đường truyền:** có hay không kim luồn; nếu có thì cỡ (`G22`, `G24`), vị trí, ngày đặt, **VIP score**.
8. **Dị ứng:** "NB chưa ghi nhận dị ứng" hoặc tác nhân dị ứng.

Dòng `theo_doi` và `nhan_ca` chỉ ghi những mục **đổi so với lần trước**.

## 5. Mẫu câu cột "Thực hiện y lệnh/ chăm sóc"

- `- Đo DHST`. **Không ghi giá trị sinh hiệu ở đây**; giá trị nằm trên phiếu theo dõi riêng.
- `- Thực hiện y lệnh thuốc`. **Không ghi tên thuốc hay liều**, vì đó là y lệnh của BS. **App không được tự sinh.**
- Can thiệp điều dưỡng: động từ đứng đầu, ví dụ "Hướng dẫn NB…", "Theo dõi…", "Cho NB nằm…", "Phối hợp Khoa PHCN…".
  Mỗi câu gắn với id hành động NIC trong `lien_ket.hanh_dong`.
- Thủ thuật: cỡ dụng cụ, vị trí, số lần, NB hợp tác, "trong và sau quá trình … chưa xảy ra biến chứng gì".
- Báo cáo: `- Đã báo BS …`.
- Kết dòng: `- Theo dõi tiếp` hoặc `Tiếp tục theo dõi`.
- Bàn giao tua, các dòng con bắt đầu bằng `+`:
  ```
  - Bàn giao tua sau chăm sóc:
  + Theo dõi các diễn tiến toàn trạng của NB, lưu ý tình trạng: tri giác – hô hấp – tuần hoàn – tiêu hóa – tiết niệu – các triệu chứng kèm theo – DHST…
  + Dự phòng ngã
  + Quản lý kim luồn ngoại vi            (nếu có)
  + Các xét nghiệm chưa có kết quả: …
  + Cận lâm sàng chưa thực hiện: …
  ```

**Viết tắt dùng trên phiếu:**

| Viết tắt | Nghĩa |
|---|---|
| NB | người bệnh |
| NN | người nhà |
| ĐD | điều dưỡng |
| BS | bác sĩ |
| DHST | dấu hiệu sinh tồn |
| GDSK | giáo dục sức khoẻ |
| PHCN | phục hồi chức năng |
| V:x | điểm đau |
| VIP score | thang đánh giá viêm tĩnh mạch tại vị trí kim luồn |

---

## 6. Quy định định dạng

| Trường | Định dạng |
|---|---|
| `ngay` | `dd/mm/yyyy` |
| `gio` | `HH:MM`, 24 giờ |
| `theo_doi_dien_bien`, `thuc_hien_y_lenh_cham_soc` | Mảng chuỗi, mỗi phần tử là 1 dòng in. Bắt đầu bằng `- ` (ý chính) hoặc `+ ` (ý con). Dòng tiêu đề như "Sửa hồ sơ:", "Nhận trực 7h30" không có gạch đầu dòng |
| `ky_ten` | App để trống hoặc `[MASKED]`; điều dưỡng ký |
| `lien_ket` | Id của `database/m2_ke_hoach_cham_soc/02_cau_truc/nanda_nic_noc/…` (`qt01.cd1`, `qt01.cd1.mt1.nh4.hd01`, `qt01.cd1.mt1.lg1`). Không in |

**Nguyên tắc an toàn khi sinh nội dung:**
1. "Theo dõi diễn biến" **chỉ** viết lại từ dữ liệu nhận định điều dưỡng nhập vào. Không tự thêm triệu chứng.
2. Không sinh tên thuốc, liều, giá trị sinh hiệu, kết quả xét nghiệm.
3. Mỗi câu can thiệp phải có id nguồn. Câu không có nguồn thì đánh dấu để điều dưỡng xem lại.
4. Không nhận, không sinh PII (mục 2).
5. Mọi dòng là **bản nháp**: điều dưỡng sửa và ký, chịu trách nhiệm nội dung.
