# CAREPULSE — KỊCH BẢN DEMO 5 PHÚT (THE 5-MINUTE GOLDEN DEMO)

> **Bệnh nhân mẫu:** Golden Patient `V2611-0042`
> **Thông tin tóm tắt:** Nam, 67 tuổi, nhập viện vì Viêm phổi (J18.9).
> **Bệnh nền & Tiền sử:** Đang dùng Warfarin 3mg, eGFR = 48 mL/min (suy thận độ 3a), Dị ứng Penicillin (Type IV).

---

## MỤC TIÊU DEMO
Chứng minh trực quan trước hội đồng:
1. **GraphRAG vượt trội hơn Vector RAG:** Phát hiện ngay lập tức 3 rủi ro chết người (DDI Warfarin-Levofloxacin, Chỉnh liều theo eGFR, Cảnh báo dị ứng chéo Penicillin) mà Vector RAG thông thường bỏ sót.
2. **Quy trình Human Gate 3 bên:** Bác sĩ, Dược sĩ, Điều dưỡng cùng kiểm tra và đồng thuận trước khi y lệnh có hiệu lực.
3. **Phân rã lịch trình theo giờ:** Điều dưỡng có danh mục công việc theo từng khung giờ rõ ràng trên máy tính bảng.
4. **Hồ sơ xuất viện chuẩn mực:** 85% gom tự động từ FHIR R4, loại bỏ 100% rủi ro bịa đặt thông tin.

---

## DÒNG THỜI GIAN DEMO (TIMELINE 5 PHÚT)

### [0:00 - 0:30] Khởi động & Tiếp nhận ca bệnh
- Mở **Doctor Workstation** trên trình duyệt.
- Chuyển sang Tab **"Nội trú"**, chọn bệnh nhân `V2611-0042`.
- Hệ thống hiển thị bảng tóm tắt: Sốt 39°C, SpO2 93%, Bạch cầu 14.2, CRP 86, eGFR 48.

### [0:30 - 1:00] Giai đoạn Chẩn đoán & Kích hoạt GATE_3
- Bác sĩ gõ câu hỏi lâm sàng: *"Bệnh nhân sốt 3 ngày, ho đờm vàng đục, khó thở, đang dùng Warfarin"*.
- AI tính điểm tự động: `CURB-65 = 2 điểm` (Tuổi 67 + Urea máu tăng) ➔ Khuyến cáo nhập viện nội trú.
- Diagnostic Pipeline trích xuất Hướng dẫn điều trị của Bộ Y tế và xếp hạng chẩn đoán:
  - Hạng 1: Viêm phổi mắc phải cộng đồng (ICD-10: `J18.9`).
- Bác sĩ bấm nút **[Chốt chẩn đoán J18.9]** ➔ Hoàn tất **GATE_3**.

### [1:00 - 2:00] Giai đoạn Kê đơn & Phanh an toàn GraphRAG
- Hệ thống tự động kích hoạt **Therapeutic Pipeline**, hiển thị bản nháp Y lệnh điều trị:
  - ⛔ **Levofloxacin:** **BỊ CHẶN CỨNG (HARD BLOCK)** với cảnh báo đỏ rực: *"Tương tác nghiêm trọng cấp độ CRITICAL với Warfarin: Ức chế CYP2C9 làm tăng nguy cơ xuất huyết đe dọa tính mạng"*.
  - ⚠️ **Ceftriaxone 1g IV:** Được đề xuất thay thế an toàn. Kèm cảnh báo vàng: *"Tiền sử dị ứng Penicillin (nguy cơ chéo ~2%). Tự động thêm task theo dõi phản vệ 30 phút đầu sau tiêm"*.
  - ✅ **Hiệu chỉnh thận:** Ceftriaxone đào thải kép, an toàn ở eGFR 48 không cần giảm liều.
- Bác sĩ bấm **[Duyệt Y Lệnh]** ➔ Trạng thái chuyển sang chờ Dược sĩ & Điều dưỡng xác nhận (**GATE_4**).

### [2:00 - 2:45] Dược sĩ Lâm sàng thẩm định
- Chuyển sang màn hình **Pharmacist Console**.
- Dược sĩ thấy hồ sơ bệnh nhân xuất hiện trên hàng đợi:
  - Xem chi tiết giải trình của AI về cơ chế tương tác Warfarin và quyết định đổi sang Ceftriaxone.
  - Kiểm tra liều phù hợp với mức lọc cầu thận eGFR = 48.
- Dược sĩ bấm **[Xác nhận Dược lâm sàng]** (1/2 đồng thuận còn lại).

### [2:45 - 3:30] Điều dưỡng nhận Lịch trình theo giờ & Ký GATE_4
- Chuyển sang màn hình **Nurse Station** (giao diện Tablet):
  - Lịch trình 24 giờ đã được phân rã tự động:
    - `08:00` Tiêm Ceftriaxone 1g IV
    - `08:30` Đánh giá dấu hiệu dị ứng da & phát ban sau tiêm Ceftriaxone
    - `09:00` Đo SpO2 & Hướng dẫn tập thở/vỗ rung lồng ngực
    - `14:00` Lấy máu kiểm tra lại INR theo khuyến nghị an toàn Warfarin
- Điều dưỡng tick xác nhận nhận ca chăm sóc ➔ **GATE_4 chính thức hoàn tất**, y lệnh chuyển sang trạng thái `ACTIVE`.

### [3:30 - 4:15] Giả lập Diễn biến Ngày 3 (Fast-Forward)
- Giả lập đẩy kết quả xét nghiệm Ngày 3: CRP giảm mạnh từ $86 \rightarrow 18\text{ mg/L}$, SpO2 ổn định 98%, hết sốt 48h.
- **Monitoring Pipeline** tự động phân tích $\Delta\text{Lab}$:
  - Bắn thông báo xanh: *"Bệnh nhân đáp ứng điều trị xuất sắc ($\Delta\text{CRP} = -79\%$). Đề xuất chuyển từ Ceftriaxone tiêm sang Cefuroxime 500mg uống (IV-to-Oral Switch)"*.

### [4:15 - 5:00] Xuất viện & Ký số (GATE_5)
- Bác sĩ bấm nút **[Tạo hồ sơ xuất viện]**.
- Hệ thống xuất bản bản tóm tắt hồ sơ bệnh án chuẩn Bộ Y tế trong vòng 2 giây:
  - 85% trường thông tin (Chẩn đoán, thuốc đã cấp, các mốc chỉ số xét nghiệm) được điền chính xác tuyệt đối từ cơ sở dữ liệu FHIR.
  - 2 câu tóm tắt diễn biến lâm sàng được LLM viết chuẩn văn phong y tế.
- Bác sĩ bấm **[Ký số xuất viện]** ➔ Hoàn tất **GATE_5**.
- **KẾT THÚC DEMO THÀNH CÔNG RỰC RỠ.**

