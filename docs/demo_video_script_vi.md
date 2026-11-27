# KỊCH BẢN VIDEO DEMO CAREPULSE — KỂ CHUYỆN 2 LỚP THEO QUY TRÌNH BỆNH VIỆN

**Tên phim ngắn:** *"Đêm Trực Nội Khoa Có CarePulse: Nhẹ Tay Bác sĩ — Nhàn Việc Điều dưỡng — Không Một Khoảng Trống An Toàn"*  
**Thời lượng chuẩn:** `~05:45` *(kèm bản Pitch **90 giây** ở Phần C và **Bảng đối chiếu lõi kỹ thuật & cách quay thật** ở Phần D)*  
**Trọng tâm vai trò:** Thiết kế xoay quanh **Bác sĩ điều trị** (cầm trực tiếp 6 tấm khiên an toàn thuốc ngay lúc kê đơn — phù hợp đa số bệnh viện Việt Nam ít Dược sĩ đi buồng) và **Điều dưỡng viên** *(có lát cắt 15 giây cho thấy cách phối hợp cùng Dược sĩ lâm sàng ở các viện như Vinmec)*.

> **Kỹ thuật Kể chuyện 2 lớp (`80% Kịch tính Lâm sàng + 20% Cú cắt X-Ray 3–6 giây`):**  
> - **80% mạch chính (Kể chuyện bệnh viện dễ hiểu):** Đi liền mạch theo một ca bệnh thật từ lúc nhập viện cấp cứu đến lúc điều dưỡng chăm sóc tại giường và xuất viện — lời thoại hoàn toàn bằng **tiếng Việt lâm sàng bình dân**, nghe là hiểu ngay.  
> - **20% cú cắt X-Ray (3–6 giây mỗi điểm nút thắt):** Ngay lúc một sự cố y khoa vừa được hệ thống chặn đứng, hình ảnh dừng nhẹ 3–6 giây, kéo một lớp kính bán trong suốt giải thích rõ **"bộ máy bên dưới vừa cứu thua bằng cách nào"** — vừa cuốn hút người xem phổ thông, vừa thuyết phục tuyệt đối Hội đồng công nghệ & lãnh đạo bệnh viện.

---

## SƠ ĐỒ MẠCH TRUYỆN 6 HỒI (`05:45`)

```mermaid
flowchart LR
    H1["HỒI 1 (0:00)<br/>Mở ca Nhập viện<br/>→ Thiếu dữ liệu (Fail-Closed)<br/>& X-Ray < 250ms, 0 LLM"] --> H2["HỒI 2 (0:50)<br/>CLS & 12 Cơ quan<br/>→ Tool lọc bất thường<br/>& Tách Bậc 2 vs Bậc 0"]
    H2 --> H3["HỒI 3 (1:45)<br/>Bác sĩ kê đơn + Dị ứng R1<br/>→ 6 Khiên dưới tay Bác sĩ<br/>WISCA & Lý do loại thuốc"]
    H3 --> H4["HỒI 4 (2:45)<br/>Cú Twist lúc sắp ký<br/>→ Selective 409 (Kali 6.2)<br/>& X-Ray ClaimPlan + Verifier"]
    H4 --> H5["HỒI 5 (3:50)<br/>Điều dưỡng tại giường<br/>→ MAR ≠ Y lệnh, Y-Site,<br/>Ca đêm & TT 32/2023"]
    H5 --> H6["HỒI 6 (4:50)<br/>Xuất viện & 'Rút phích AI'<br/>→ Mẫu 01/BV-BYT, DEGRADED<br/>Fallback 4s & TTL 48h"]
```

---

## BỘ "DIỄN VIÊN" CÓ SẴN TRONG SANDBOX ĐỂ QUAY THẬT

Tất cả các màn hình sau đã có sẵn trong [clinical_cases.json](file:///Users/mac/Project/CarePulse/data/patients/seeds/clinical_cases.json) và [ClsSimulationModal.tsx](file:///Users/mac/Project/CarePulse/frontend/src/ward/ClsSimulationModal.tsx) — **không cần dựng giao diện giả**:

- **Ca chính (Xuyên suốt 6 hồi):** **`ca-01` — Bác Nguyễn Văn An (`V2611-0042`, 67 tuổi):** Viêm phổi cộng đồng, bệnh nền Rung nhĩ & Tăng huyết áp, đang uống **Warfarin 3mg + Amlodipine 5mg** ở nhà, **dị ứng Penicillin**, thận **eGFR 48**, kèm **lịch sử đợt khám trước**.
- **Ca phụ 1 (Chưa đủ dữ liệu):** **`ca-016` — Anh Vũ Hữu Long (`S26-0016`):** Nhiễm khuẩn huyết nhưng **thiếu cân nặng & chưa khai thác dị ứng** → minh họa nút thắt **`Fail-Closed`** ở Hồi 1.
- **Ca phụ 2 (Bẫy đa cơ quan):** **`ca-06` — Ông Phan Văn Lượng (`V2611-0211`, 82 tuổi):** Vào viện vì **đau khớp gối**, nhưng mang nền **suy thận mạn độ 3b + suy tim + rung nhĩ uống Warfarin** → minh họa rào phát hiện bệnh ẩn giữa 12 cơ quan.
- **Ca phụ 3 (Tương kỵ truyền tĩnh mạch ở trẻ nhỏ):** **`ca-007` — Bé Vũ Văn Quân (`S26-0007`):** Nhiễm khuẩn huyết sơ sinh → minh họa chặn cứng **`Ceftriaxone – Canxi`** theo lứa tuổi ở Hồi 5.
- **Nút mô phỏng biến cố có sẵn:** Trong **`⋯ Công cụ ca bệnh → Mô phỏng LIS/PACS trả CLS`**, đã có sẵn các nút trả **Kali `6.2 mmol/L`**, **ECG `QTc 515 ms`**, **X-quang `Liềm hơi dưới hoành`**, và **AI Vision `88%`**.

---

## KỊCH BẢN CHI TIẾT 6 HỒI (LỜI THOẠI + THAO TÁC + CÚ CẮT X-RAY)

---

### HỒI 1 · NHẬN CA CẤP CỨU: TỐC ĐỘ TỨC THÌ & NGUYÊN TẮC "CHƯA RÕ THÌ BÁO ĐỎ" (`00:00 – 00:50`)

- **Lõi sản phẩm thể hiện:** Chạy song song bên cạnh HIS (`< 250 ms` bằng code, `0` lần gọi LLM) · Phân biệt 3 trạng thái *Chưa xác nhận / Không có / Có dị ứng* · `Fail-Closed` (không tự chấm xanh bừa, nhưng **không bao giờ khóa tay bác sĩ khi cấp cứu**).
- **[HÌNH ẢNH & THAO TÁC]:**
  1. Mở thẳng vào màn hình **`PatientPicker`** (110 ca bệnh), gõ/chọn ngay ca ưu tiên **`ca-016` (Vũ Hữu Long)** trong 5 giây đầu để tạo nút thắt thiếu dữ liệu, hoặc mở **`ca-01` (Bác Nguyễn Văn An)** rồi lướt nhanh sang `ca-016` ở tab phụ:
     - **Nút thắt 1:** Trên hồ sơ nhập vội **`ca-016`**, mục Cân nặng và Dị ứng đang bị bỏ trống. Zoom cận thanh trạng thái **`CoverageBar`**: máy bật đèn cảnh báo **"Chưa xác nhận dị ứng · Thiếu cân nặng — Chưa thể khẳng định an toàn"** và từ chối tự tính liều theo cân nặng, **nhưng nút xử trí khẩn cấp vẫn mở sáng bình thường**.
  2. Chuyển sang hồ sơ chính **`ca-01` — Bác Nguyễn Văn An**: toàn bộ thông tin bệnh nền (Rung nhĩ), thuốc uống ở nhà (`Warfarin 3mg`), `Dị ứng: Penicillin` (đỏ), `eGFR 48` (vàng) bật lên ngay lập tức.
- **[CÚ CẮT X-RAY — 3 giây]:**
  - Dừng nhẹ màn hình, phủ lớp kính mờ hiện 3 dòng ngắn: **`Dữ liệu HIS đẩy sang ──▶ Code chạy lại đúng 1 ca trong 18 ms · 0 lần gọi AI · Thiếu dữ liệu = Fail-Closed`**.
- **[LỜI THOẠI (VOICE-OVER)]:**  
  > *"Một đêm trực bận rộn tại Khoa Nội. Ngay khi hồ sơ từ phần mềm bệnh viện HIS đổ sang, CarePulse xử lý xong toàn bộ bức tranh bệnh nhân bằng code thuần trong chưa đầy một phần tư giây — hoàn toàn chưa cần chờ đến AI.*  
  > *Nhưng hãy nhìn vào góc trên của một ca nhập vội như thế này: mục dị ứng và cân nặng đang bị bỏ trống. Thay vì mặc định chấm xanh 'An toàn' như nhiều phần mềm thông thường, CarePulse thà bật đèn cảnh báo **'Chưa xác nhận'**, từ chối tự tính liều theo cân nặng — nhưng tuyệt đối **không bao giờ khóa tay bác sĩ** nếu bệnh nhân đang cần cứu gấp."*

---

### HỒI 2 · KẾT QUẢ XÉT NGHIỆM & TÁCH RẠCH RÒI "CHẨN ĐOÁN CHUẨN" VỚI "GỢI Ý THAM KHẢO" (`00:50 – 01:45`)

- **Lõi sản phẩm thể hiện:** Bộ công cụ chỉ-đọc chỉ tóm tắt bất thường kèm mã gốc + nối dữ liệu lần khám trước · Soi **12 hệ cơ quan & bệnh nền ẩn** · Tách biệt **Tri thức đã duyệt** với **Gợi ý mở chưa kiểm chứng (không bịa % xác suất giả tạo)**.
- **[HÌNH ẢNH & THAO TÁC]:**
  1. Trên **Tab `1. Tổng quan & Chẩn đoán`** của bác **Nguyễn Văn An (`ca-01`)**, chỉ vào phần tổng hợp sinh hiệu, xét nghiệm nổi đỏ (`CRP 86 mg/L`, `WBC 14.2`, `eGFR 48`, `INR 2.45`) và **bảng theo dõi 12 hệ cơ quan**.
  2. Nhấn nhanh sang tab phụ mở **`ca-06` (Ông Phan Văn Lượng)** trong 8 giây: ông cụ vào viện tưởng chỉ vì **đau khớp gối**, nhưng bảng 12 cơ quan lôi đủ bệnh nền **suy thận độ 3b + suy tim + rung nhĩ uống Warfarin** để ngăn bác sĩ bỏ sót biến chứng.
  3. Quay lại **Tab `1. Tổng quan`** của bác An, cuộn xuống phần **Chẩn đoán & Biện luận**, zoom rõ **2 ngăn tách rời hoàn toàn**:
     - **Ngăn trên *(Đã đối chiếu phác đồ duyệt)*:** Viêm phổi cộng đồng, liệt kê rõ **Dấu hiệu ủng hộ · Dấu hiệu bác bỏ · Xét nghiệm còn thiếu**.
     - **Ngăn dưới *(Gợi ý mở rộng — Gắn nhãn Chưa kiểm chứng)*:** Các hướng nghi ngờ thêm để bác sĩ không bỏ sót bệnh hiếm hay biến chứng phối hợp — **hoàn toàn không gắn con số phần trăm giả kiểu "AI chắc chắn 87%"**.
     - *(Hoặc bấm thử `Mô phỏng LIS/PACS → AI Vision X-quang 88%` để cho thấy bất kỳ gợi ý nào từ mô hình AI đều phải treo cờ chờ Bác sĩ xác nhận).*
- **[CÚ CẮT X-RAY — 4 giây]:**
  - Minh họa đơn giản: Thay vì nhét cả hồ sơ chữ lộn xộn vào AI, **`7 công cụ chỉ-đọc`** (`Xem tổng quan ca`, `Soi chuỗi xét nghiệm`...) **chỉ nhặt đúng các chỉ số bất thường** + nối cả kết quả thận từ đợt khám trước, rồi khóa cứng ranh giới giữa *Phác đồ đã duyệt* và *Giả thuyết tham khảo*.
- **[LỜI THOẠI (VOICE-OVER)]:**  
  > *"Khi xét nghiệm và chẩn đoán hình ảnh trả về, CarePulse không đổ cả đống chữ rối rắm cho AI tự đoán mò. Các công cụ chỉ-đọc tự động lọc ra đúng những chỉ số bất thường, nối cả kết quả từ đợt khám trước của bệnh nhân để nhận ra biến thiên bất lợi trên **12 hệ cơ quan** — ví dụ như bệnh nhân này tưởng chỉ vào vì đau khớp, nhưng thực chất đang gánh suy thận, suy tim và thuốc chống đông.*  
  > *Ở khung chẩn đoán, hệ thống kẻ một vạch ranh giới cứng: phía trên là nhận định dựa trên phác đồ đã được duyệt, chỉ rõ bằng chứng nào ủng hộ và điểm nào còn thiếu; phía dưới là các gợi ý mở để bác sĩ cân nhắc thêm, gắn nhãn rõ **chưa kiểm chứng** — tuyệt đối không bịa ra những con số phần trăm xác suất thiếu căn cứ."*

---

### HỒI 3 · "6 TẤM KHIÊN AN TOÀN THUỐC" NGAY DƯỚI TAY BÁC SĨ & BỘ LỌC THÔNG MINH (`01:45 – 02:45`)

- **Lõi sản phẩm thể hiện:** Quyền lợi thực tế cho viện ít Dược sĩ — **6 lớp an toàn nằm ngay trên màn hình Bác sĩ** · Dị ứng chéo **theo chuỗi bên hóa học (R1)** chứ không chặn mù quáng cả nhóm · **633 cặp tương tác QĐ 5948** + nâng mức theo điện tim/thận/INR · **Độ bao phủ kháng sinh WISCA** & lý do loại bỏ từng thuốc rõ ràng · Phối hợp vai **Dược sĩ lâm sàng** cho các viện lớn.
- **[HÌNH ẢNH & THAO TÁC]:**
  1. Bác sĩ chuyển sang **Tab `2. Y lệnh & An toàn Thuốc`** trên hồ sơ bác An (`Ceftriaxone 2g` + `Clarithromycin 500mg`, nền `Warfarin 3mg` + `Amlodipine 5mg`, **Dị ứng Penicillin**, **`eGFR 48`**).
  2. Zoom vào khung cảnh báo ngay cạnh từng dòng thuốc và danh sách **Thuốc đã tự động loại / cảnh báo**:
     - **Tương tác thuốc:** Bắt ngay **`Clarithromycin`** làm tăng mạnh tác dụng **`Warfarin`** (nguy cơ xuất huyết) và tương tác với **`Amlodipine`**; đối chiếu 633 cặp tương tác Quyết định 5948 & bảng DDI sâu.
     - **Khoảnh khắc ăn tiền về chuyên môn (Chuỗi bên R1):** Dù bác An **dị ứng nặng Penicillin**, hệ thống **không chặn mù quáng cả họ kháng sinh nhóm Cephalosporin** mà vẫn cho phép dùng **`Ceftriaxone`** an toàn kèm lý do rõ ràng *(khác cấu trúc chuỗi bên R1 với Penicillin)* — trong khi vẫn soi **liều theo thận eGFR 48** và **quy định thanh toán BHYT TT 20/2022**.
     - Hiện cột **Độ bao phủ vi khuẩn nội viện (WISCA)** kèm khoảng tin cậy để bác sĩ chọn phác đồ thay thế tự tin hơn.
  3. *(Lát cắt 12 giây cho viện có Dược sĩ lâm sàng)*: Click đổi vai nhanh sang **Dược sĩ (`doctor_drug`)** → thấy Dược sĩ chỉ có 2 nút **`Xác nhận an toàn`** hoặc **`Đề xuất chỉnh liều 1 chạm`** gửi lại Bác sĩ *(Dược sĩ không tự ý sửa đơn, và hễ Bác sĩ sửa dòng thuốc thì xác nhận của Dược sĩ trên dòng đó tự reset)* → Sau đó đổi về vai **Bác sĩ**.
- **[CÚ CẮT X-RAY — 4 giây]:**
  - Hiện 6 biểu tượng xếp hàng dưới tay Bác sĩ: **① Tương tác thuốc (QĐ 5948) ↔ ② Dị ứng chuỗi bên R1 ↔ ③ Chỉnh liều Thận ↔ ④ Truyền chung dây Y-Site ↔ ⑤ Gan/Thai kỳ ↔ ⑥ Quy chế BHYT**. Nhấn dòng chữ: *"Mọi thuốc bị loại đều ghi rõ lý do sinh lý"*.
- **[LỜI THOẠI (VOICE-OVER)]:**  
  > *"Ở rất nhiều bệnh viện Việt Nam, không phải lúc nào cũng có dược sĩ lâm sàng đi buồng cùng bác sĩ từng ca. Vì vậy, khi mở Tab Y lệnh, CarePulse đặt sẵn **sáu lớp kiểm tra an toàn thuốc ngay dưới tay bác sĩ**.*  
  > *Đây là chỗ thấy rõ sự khác biệt giữa một phần mềm cảnh báo thô sơ và một hệ thống y khoa thực thụ: dù bệnh nhân dị ứng Penicillin, CarePulse kiểm tra chính xác cấu trúc chuỗi bên hóa học — vẫn giữ lại Ceftriaxone an toàn cho bác sĩ dùng, thay vì chặn mù quáng cả nhóm thuốc. Đồng thời, máy bắt ngay tương tác giữa Clarithromycin với Warfarin gây nguy cơ xuất huyết, kiểm tra liều theo thận, bảo hiểm y tế, và hiển thị độ bao phủ kháng sinh nội viện WISCA để bác sĩ chọn thuốc khác. Còn với các bệnh viện có dược sĩ lâm sàng, chỉ cần chuyển vai trên góc màn hình là dược sĩ phối hợp thẩm định ngay trên cùng một phiếu."*

---

### HỒI 4 · CÚ TWIST LÚC SẮP KÝ: CHẶN XUNG ĐỘT CÓ CHỌN LỌC & CHỤP X-RAY BỘ MÁY CHỐNG ẢO GIÁC (`02:45 – 03:50`)

- **Lõi sản phẩm thể hiện:** **Selective 409 (`STALE` + `Idempotency-Key`)** — cập nhật bình thường không làm phiền, chỉ dừng ký khi có biến cố đụng thẳng an toàn · **Hợp đồng Bằng chứng → Kế hoạch khẳng định (`ClaimPlan`) → AI chỉ viết lời nối quanh thẻ giữ chỗ → Kiểm định `V0–V8`**.
- **[HÌNH ẢNH & THAO TÁC]:**
  1. **Cảnh kịch tính nhất video:** Bác sĩ đang chuẩn bị bấm xác nhận đơn thuốc cho bác An trên **Tab `2. Y lệnh`**.
     - *Tình huống A (Nhỏ):* Điều dưỡng cập nhật nhiệt độ bình thường tại giường → Màn hình kê đơn của bác sĩ **hoàn toàn không bị văng hay mất chữ**.
     - *Tình huống B (Nguy hiểm):* Bấm **`⋯ Công cụ ca bệnh → Mô phỏng LIS/PACS trả CLS`** → Chọn kịch bản có sẵn **`Tăng Kali Máu Cấp (Kali = 6.2 mmol/L)`** *(hoặc **`ECG: QTc 515 ms`**)* → Bấm kích hoạt!
     - Ngay lập tức, cơ chế **Chặn xung đột có chọn lọc (`Selective 409`)** bật lên: trạng thái đơn đổi sang **`Cần rà soát lại`**, tô đậm đúng biến cố **Kali 6.2 mmol/L** vừa xuất hiện để bác sĩ không ký nhầm đơn cũ.
  2. Bác sĩ bấm **`Hỏi AI ca này` (`⌘K`)** → khung **`SlideDrawer`** mở gọn bên cạnh, gõ hoặc chọn lối tắt hỏi cơ chế & hướng xử trí khi Kali tăng đột ngột trên nền ca bệnh này.
- **[CÚ CẮT X-RAY — 6 giây (Trái tim an toàn AI của CarePulse)]:**
  - Màn hình tạm dừng nhẹ, mở lớp X-Ray minh họa **4 trạm gác** mà câu trả lời AI vừa đi qua:
    1. **Che danh tính (Zero-PHI):** Tên *Nguyễn Văn An*, SĐT, mã BHYT biến mất trước khi rời viện.
    2. **Hợp đồng Bằng chứng duy nhất:** Đồ thị tri thức khóa chặt danh sách thuốc đang bị cấm để AI không trích nhầm đoạn văn khuyên dùng.
    3. **Khung Khẳng định cố định:** Code chọn sẵn những ý bắt buộc phải nói — **AI chỉ được viết lời nối quanh các thẻ giữ chỗ số liệu `{{FACT-ID}}`**, cấm tự gõ con số hay tự bịa thuốc mới.
    4. **Máy quét 9 chốt kiểm định (`V0–V8`):** Đối chiếu lại từng con số (sai số `<= 0.5%`), kiểm tra xem AI có lỡ lật ngược ý "không dùng" thành "có dùng" hay bỏ sót cảnh báo đỏ không — lọt lỗi là chặn bỏ ngay.
- **[LỜI THOẠI (VOICE-OVER)]:**  
  > *"Đúng giây phút bác sĩ sắp đặt tay bấm ký đơn, một tình huống rất thật ngoài bệnh viện xảy ra. Vài giây trước, điều dưỡng vừa nhập nhiệt độ mới — hệ thống không hề cắt ngang hay làm mất dữ liệu bác sĩ đang kê. Nhưng ngay khoảnh khắc phòng xét nghiệm trả về **Kali máu vọt lên 6.2**, cơ chế **chặn xung đột có chọn lọc** lập tức tạm dừng thao tác ký, tô đậm đúng kết quả nguy hiểm vừa xuất hiện để bác sĩ điều chỉnh kịp thời.*  
  > *Và khi bác sĩ bấm **`⌘K` Hỏi Trợ lý AI** ngay lúc đó, đây là cách CarePulse khóa chặt ảo giác của AI: toàn bộ tên tuổi người bệnh được che sạch; mọi dữ kiện đóng vào một hợp đồng bằng chứng duy nhất; code chọn sẵn các ý chính để mô hình AI chỉ viết lời nối quanh thẻ số liệu — tuyệt đối không tự gõ số hay bịa đơn; rồi bộ kiểm định 9 bước tự rà soát lại toàn bộ câu trả lời trước khi hiện ra màn hình."*

---

### HỒI 5 · SAU CÚ BẤM KÝ: TÁCH Y LỆNH VỚI LỊCH TIÊM THỰC TẾ, TƯƠNG KỴ DÂY TRUYỀN & GIẢM TẢI ĐIỀU DƯỠNG (`03:50 – 04:50`)

- **Lõi sản phẩm thể hiện:** **Chống ký máy móc** (chỉ tô đậm thay đổi, không bắt đọc văn xuôi dài) · **`STAT Break-the-Glass` + Hàng đợi ngoại lệ** · **Y lệnh (`Order`) tách biệt hoàn toàn Thực tiêm (`MAR 24h`)** · **Tương kỵ Y-Site theo độ tuổi** · **Điều dưỡng NANDA/TT 32/2023 + Tách đề nghị vượt thẩm quyền gửi Bác sĩ**.
- **[HÌNH ẢNH & THAO TÁC]:**
  1. Bác sĩ rà nhanh phần thay đổi được tô đậm *(không phải khối chữ dài dòng dễ khiến người duyệt ký lướt)* và bấm xác nhận *(cũng trỏ qua nút **`Cấp cứu Khẩn (STAT)`** để nhắc: trong tình huống sinh tử luôn có đường thông tuyến ngay lập tức kèm lý do hậu kiểm)*. Y lệnh có hiệu lực ngay.
  2. **Chuyển vai sang Điều dưỡng (`nurse`)** ở thanh trên cùng — bật nhẹ **Chế độ Ca đêm (Dark mode)** để thấy giao diện dịu mắt lúc đi buồng đêm.
  3. Mở **Tab `3. MAR 24h & Chăm sóc`**:
     - **Phần 1 (Lịch tiêm MAR 24h & Giường bệnh):** Y lệnh vừa ký đã tự chia sẵn **4 cữ trong ngày**. Zoom vào cữ **`Ceftriaxone`**: nhắc rõ quy tắc tương kỵ **Y-Site với dịch chứa Canxi** *(người lớn nhắc xả dây bằng NaCl 0.9%, còn nháy nhanh 3 giây qua **`ca-007` Bé Vũ Văn Quân** để thấy ở trẻ sơ sinh hệ thống khóa chặn cứng!)*.
     - Điều dưỡng bấm xác nhận một cữ theo **bảng kiểm 5 Đúng** *(hoặc bấm **Hoãn liều** kèm lý do nếu bệnh nhân vừa tăng Kali)* và nhập **Sinh hiệu / Nước tiểu Foley** tại giường.
     - **Phần 2 (`2. Kế hoạch NANDA & SOP` & Phiếu chăm sóc):** Chọn nhanh các vấn đề người bệnh → thử chọn/nhập một việc thuộc quyền Bác sĩ (như *"Truyền thêm dịch..."*) → máy tự tách đẩy thành **Đề nghị gửi Bác sĩ** lên Tab 2, không trộn vào phiếu điều dưỡng. Sau đó bấm **`In biểu mẫu`** xem trước **Phiếu chăm sóc Thông tư 32/2023 (Mẫu 37/BV2 – 38/BV2)** hoàn chỉnh chỉ sau vài giây.
- **[CÚ CẮT X-RAY — 3 giây]:**
  - Vẽ hai cột song song: **`Tờ Y lệnh (Dự kiến kê)` $\neq$ `Bảng MAR (Thuốc đã thực sự vào người lúc mấy giờ)`**, ghi chú: *"Sáng hôm sau bác sĩ nhìn biến thiên xét nghiệm trên đúng những liều thuốc đã thực tiêm, chứ không nhầm với thuốc mới ghi trên giấy"*.
- **[LỜI THOẠI (VOICE-OVER)]:**  
  > *"Vì bản nháp quá dài dòng dễ khiến nhân viên y tế ký lướt và bỏ sót sai sót, CarePulse chỉ tô đậm đúng phần thay đổi để bác sĩ kiểm tra và ký hiệu lực ngay — còn mọi ngoại lệ rủi ro cao tự động lưu vào hàng đợi hậu kiểm.*  
  > *Sang màn hình của **Điều dưỡng** — dù đang trong ca trực đêm — y lệnh được tách bạch khỏi giờ thực tiêm thực tế trên bảng **MAR 24 giờ**, chia sẵn 4 cữ kèm kiểm tra **5 Đúng**. Ngay trước khi tiêm Ceftriaxone, máy nhắc đúng quy tắc tránh tương kỵ với Canxi theo từng độ tuổi: nhắc xả sạch dây ở người lớn và chặn tuyệt đối ở trẻ sơ sinh.*  
  > *Việc ghi nhận sinh hiệu, nước tiểu, lập kế hoạch chăm sóc và xuất **Phiếu chăm sóc chuẩn Thông tư 32/2023** nay chỉ mất vài cú chạm; nếu điều dưỡng đề xuất chỉ định thuộc quyền bác sĩ, hệ thống tự tách gửi thẳng sang màn hình bác sĩ duyệt."*

---

### HỒI 6 · XUẤT VIỆN CHUẨN BỘ Y TẾ & BÀI THỬ LỬA "RÚT PHÍCH AI" (`04:50 – 05:45`)

- **Lõi sản phẩm thể hiện:** Xuống thang kháng sinh **IV-to-PO** / Chuyển khoa **SBAR** · Xuất **Mẫu 01/BV-BYT** & **Tờ dặn dò 4 buổi** giữ nguyên `[___]` không bịa số · **Thử lửa `Kill Switch` + Chế độ Suy giảm (`DEGRADED`) + Ngưỡng 4 giây rơi về bản dựng 100% code** · **Tự xóa dữ liệu tạm sau `48 giờ` xuất viện + Audit mã băm `SHA-256`**.
- **[HÌNH ẢNH & THAO TÁC]:**
  1. Quay lại **Tab `1. Tổng quan`** của bác An: chỉ qua mục **`Xuống thang KS uống`** (nhắc chuyển tiêm sang uống khi đủ chuẩn) và **`Chuyển khoa SBAR`**, sau đó vào **`⋯ Công cụ ca bệnh → Chốt Xuất viện & Mẫu 01`**.
  2. Mở bản xem trước **`7. Giấy Tổng kết Bệnh án (Mẫu 01/BV-BYT)`** và **`8. Tờ Dặn dò Ra viện`** (bảng uống thuốc **Sáng – Trưa – Chiều – Tối** rõ ràng cho người lớn tuổi): zoom cận **ký hiệu `[___]`** ở các mục chưa có số đo và dòng **mã băm `audit_sha256`** ở chân trang, lướt nhanh qua **Tab `4. Nhật ký` (`EventStore` bất biến)**.
  3. **MÀN THỬ LỬA CUỐI VIDEO:** Hiện chữ đậm 1 giây: **`CHUYỆN GÌ XẢY RA NẾU AI MẤT KẾT NỐI HOẶC CHẬM QUÁ 4 GIÂY?`**
     - Mở **`Hệ thống` (góc trên phải) → `Công tắc An toàn`** → Gạt **Tắt Làn 2 LLM** *(hoặc mô phỏng mất kho tìm kiếm văn bản `DEGRADED`)*.
     - Quay lại khung bệnh án:
       1. Biểu ngữ cảnh báo chế độ **Suy giảm (`DEGRADED`)** hiện rõ — hệ thống **từ chối trả lời văn bản tự do** thay vì bịa nguồn.
       2. Quá **4 giây**, khung nhận xét tự chuyển sang bản dựng **100% code thuần**, gắn nhãn rõ **Không dùng LLM**.
       3. Thử kiểm tra tương tác thuốc, tick lịch tiêm MAR 24h và in biểu mẫu ngay lúc đó → **mọi tấm khiên an toàn thuốc và quy trình bệnh viện vẫn chạy mượt mà `100%`**.
  4. **Khép màn (10 giây):** Đồ họa đồng hồ đếm **`TTL 48 giờ sau xuất viện`**: dữ liệu AI tạm tự xóa sạch, chỉ còn hồ sơ gốc bệnh viện (**HIS**) đứng vững cùng logo CarePulse.
- **[LỜI THOẠI (VOICE-OVER)]:**  
  > *"Khi người bệnh ổn định, CarePulse gợi ý chuyển kháng sinh tiêm sang uống, soạn sẵn phiếu bàn giao SBAR nếu chuyển khoa, và xuất trọn **8 biểu mẫu chuẩn Bộ Y tế** lúc ra viện — từ Tổng kết bệnh án đến Tờ dặn dò uống thuốc Sáng–Trưa–Chiều–Tối thật dễ hiểu cho người bệnh. Mục nào chưa có dữ liệu máy giữ nguyên **ô trống `[___]`**, không bao giờ tự điền bừa, kèm mã kiểm chứng không thể sửa xóa.*  
  > *Và đây là câu trả lời cho nỗi lo lớn nhất của mọi bệnh viện: **nếu AI gặp sự cố thì sao?** Khi chúng tôi bấm tắt hẳn AI hoặc khi kết nối tra cứu bị gián đoạn, CarePulse lập tức bật thông báo **Chế độ suy giảm** và từ chối viết văn bản thay vì bịa nguồn; nếu AI chậm quá 4 giây, màn hình tự rơi về bản tổng hợp hoàn toàn bằng code — trong khi toàn bộ 6 lớp bảo vệ thuốc, lịch tiêm điều dưỡng và biểu mẫu vẫn chạy trơn tru một trăm phần trăm.*  
  > *Sau xuất viện 48 giờ, vùng đệm AI tự động dọn sạch, trả lại toàn quyền lưu trữ cho hệ thống HIS bệnh viện. **CarePulse — Lớp phủ trí tuệ trung thực, sát cánh cùng Bác sĩ và Điều dưỡng trên từng quyết định sống còn.**"*

---

## PHẦN C — PHIÊN BẢN RÚT GỌN 90 GIÂY (DÙNG KHI PITCHING SÂN KHẤU)

Dùng duy nhất ca **`ca-01` (Bác Nguyễn Văn An)** đi qua đúng 4 nhịp cắt 2 lớp (*Kịch tính + 3 giây X-Ray*):
1. **`00:00 – 00:22` (Hồi 1+2):** Mở `ca-01` (dị ứng Penicillin, eGFR 48, uống Warfarin) + nháy ca `ca-016` thiếu dữ liệu (**`Fail-Closed`** — không tự chấm xanh, **chạy `< 250 ms` bằng code, `0` AI**) + tách rạch ròi phác đồ duyệt vs gợi ý tham khảo.
2. **`00:22 – 00:48` (Hồi 3+4):** Bác sĩ vào Tab Y lệnh có sẵn **6 tấm khiên dưới tay** (giữ `Ceftriaxone` nhờ khác chuỗi bên **R1**, chặn `Clarithromycin + Warfarin`). Bấm mô phỏng **`Kali 6.2 mmol/L`** → bật **`Selective 409`** tô đậm cảnh báo trước khi bấm ký → **`⌘K` Hỏi AI** kèm X-Ray **Che danh tính + AI chỉ viết lời nối quanh thẻ số liệu + Bộ kiểm định `V0–V8`**.
3. **`00:48 – 01:12` (Hồi 5):** Sang **Điều dưỡng** (lịch **MAR 24h** tách biệt y lệnh, tương kỵ **Y-Site `Ceftriaxone–Canxi`** theo độ tuổi, **Phiếu TT 32/2023** & tách đề nghị gửi Bác sĩ).
4. **`01:12 – 01:30` (Hồi 6):** Mở **Mẫu 01/BV-BYT** (có `[___]` + `SHA-256`) → Gạt **`Công tắc An toàn` tắt AI** → Sàn bảo vệ thuốc vẫn chạy `100%` → Câu chốt.

---

## PHẦN D — BẢNG KIỂM CHỨNG KỸ THUẬT & HƯỚNG DẪN QUAY TRỰC TIẾP TRÊN MÃ NGUỒN HIỆN TẠI

### 1. Bảng đối chiếu để đội kỹ thuật kiểm tra không sót tính năng nào

| Phần lõi kỹ thuật của CarePulse | Xuất hiện ở đâu trong kịch bản? | Vị trí thật trong Codebase (để test trước khi quay) |
|---|---|---|
| **Chạy `< 250 ms` bằng code, `0` LLM; rơi về code sau `4s`** | Hồi 1 (mở ca) & Hồi 6 (timeout `4s`) | `core/agents/turn_engine.py` · `core/agents/claim_plan.py` |
| **`Fail-Closed` 3 trạng thái (`unknown` / `none` / `present`)** | Hồi 1 (`ca-016` thiếu cân nặng/dị ứng) | `frontend/src/ward/bits.tsx` (`CoverageBar`) · `ca-016` |
| **Công cụ chỉ-đọc lọc bất thường & Tách Bậc 2 vs Bậc 0** | Hồi 2 (`ca-01` + `ca-06` + `AI Vision`) | `core/infrastructure/llm/tools.py` · `ClsSimulationModal.tsx` |
| **Sàn 6 lớp dưới tay Bác sĩ, Dị ứng R1, 633 cặp QĐ 5948, WISCA** | Hồi 3 (`ca-01` Tab 2 + lát cắt Dược sĩ) | `core/clinical_domains/pharmacy/safety_grid.py` · `safety_checkers/` |
| **`Selective 409` (`STALE` + `Idempotency-Key`)** | Hồi 4 (nhiệt độ không chặn; `Kali 6.2` bật 409) | `backend/app/presentation/api_v1/routers/ward_router.py` |
| **`EvidenceBundle` → `ClaimPlan` → `{{FACT-ID}}` → `Verifier V0–V8`** | Hồi 4 (Cú cắt X-Ray 6 giây lúc bấm `⌘K`) | `core/agents/claim_plan.py` · `core/infrastructure/llm/verifier.py` |
| **Chống ký máy móc · `Order ≠ MAR` · `Y-Site` theo tuổi · `TT 32`** | Hồi 5 (Điều dưỡng `Tab 3` + `ca-007`) | `frontend/src/ward/Orders.tsx` · `UnifiedNursing.tsx` |
| **Chế độ `DEGRADED`, `Kill Switch`, `[___]` BYT, `TTL 48h`, `SHA-256`** | Hồi 6 (Thử lửa tắt AI & Xuất viện) | `PatientWorkspace.tsx` (`isRetrievalDegraded`) · `PrintShared.tsx` · `KillSwitchModal.tsx` |

### 2. Mẹo chuẩn bị quay nhanh gọn (`2 phút` trước khi bấm máy)
1. **Dùng trình duyệt Zoom `110% – 115%`**, quay `1920×1080` bằng Screen Studio hoặc OBS (bật Auto-zoom khi bấm vào dòng cảnh báo thuốc và bảng `X-Ray`).
2. **Mở sẵn 3 tab trình duyệt** để chuyển mượt không cần chờ gõ tìm lại: Tab 1: `ca-01` (Bác Nguyễn Văn An), Tab 2: `ca-016` (thiếu dữ liệu `Fail-Closed`), Tab 3: `ca-06` & `ca-007`.
3. **Cách kích hoạt màn hình "Thử lửa Rút phích AI" (`DEGRADED` + `4s` Fallback) khi quay thật:** Mở **`Hệ thống → Công tắc An toàn (Quản trị)`** trên giao diện để tắt nóng Làn 2 LLM ngay trên video (hoặc tạm ngắt Qdrant/API key trong môi trường quay thử nếu muốn ghi hình biểu ngữ `DEGRADED` thực tế trên `PatientWorkspace.tsx`).
4. **Trước mỗi lần quay lại (`Take`):** Luôn nhấn **`Hệ thống → Nạp lại dữ liệu mẫu gốc`** để `ca-01` sạch tinh tươm chưa bị dính sự kiện Kali `6.2` hay trạng thái đã xuất viện từ lượt quay nháp trước.
