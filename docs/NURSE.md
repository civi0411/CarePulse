# Phân hệ Điều dưỡng (`core/clinical_domains/nursing/`) — Đặc tả Kỹ thuật v4.1

Phân hệ Điều dưỡng (Nurse Station Subsystem) là tuyến đầu thực thi lâm sàng, bảo đảm an toàn dùng thuốc tại giường và quản lý quy trình chăm sóc người bệnh trong Kiến trúc **CarePulse (System of Intelligence Overlay v4.1)**.

Điều dưỡng viên giữ vai trò chủ chốt trong việc kiểm soát y lệnh thực tế (MAR), giám sát an toàn 5 Đúng, đánh giá khả năng dung nạp thuốc và lập kế hoạch chăm sóc chuẩn quốc tế NANDA-I / NIC / NOC.

---

## 1. Năng lực Chuyên môn Cốt lõi của Phân hệ Điều dưỡng

Phân hệ Điều dưỡng cung cấp 6 năng lực vận hành lâm sàng chuyên biệt:

```mermaid
flowchart TD
    A["Y lệnh Bác sĩ đã duyệt (GATE_4)"] --> B["1. Giám sát 5 Đúng & Cảnh báo Thuốc Nguy cơ cao<br/>(5 Rights of Medication Administration)"]
    B --> C["2. Phân rã Y lệnh thành Lịch Tiêm truyền 24h<br/>(Medication Administration Record - MAR)"]
    C --> D["3. Đánh giá Dung nạp Đường uống & Vi phân tầng<br/>(Oral Tolerance & Micro-Triage phục vụ GATE_6)"]
    A --> E["4. Lập Kế hoạch Chăm sóc Chuẩn Quốc tế<br/>(NANDA-I · NOC · NIC 3 Tầng)"]
    E --> F["5. Phân định Quyền hạn & Đề nghị Chỉ định<br/>(Autonomous vs Order-Required Requests)"]
    D & E --> G["6. Soạn thảo Phiếu Chăm sóc Điều dưỡng<br/>(Mẫu số 09/BV-01 qua CP03 Hybrid RAG)"]
```

---

## 2. Chi tiết 6 Năng lực Lâm sàng Điều dưỡng

### 2.1. Giám sát Quy tắc 5 Đúng (`order_checker.py`)
- Kiểm tra tự động 5 tiêu chí vàng trước khi đưa thuốc vào lịch tiêm truyền:
  1. **Đúng Người bệnh (Right Patient):** Đối chiếu mã bệnh nhân và thông tin giường bệnh.
  2. **Đúng Thuốc (Right Drug):** Đối chiếu hoạt chất, tránh nhầm lẫn các cặp thuốc nhìn giống nhau / đọc giống nhau (LASA - Look-Alike Sound-Alike).
  3. **Đúng Liều (Right Dose):** Soát liều dùng, thể tích pha và nồng độ thuốc.
  4. **Đúng Đường dùng (Right Route):** Phân biệt tiêm bắp (IM), tiêm tĩnh mạch chậm (IV), truyền tĩnh mạch (IV drip) và đường uống (PO).
  5. **Đúng Thời điểm (Right Time):** Khoảng cách đưa liều chuẩn xác (q8h, q12h, q24h) tránh chồng liều gây độc.
- **Quy trình Thuốc Nguy cơ cao (High-Alert Medications):** Bắt buộc cảnh báo kiểm tra chéo độc lập (Double Check) cho Kali Clorid đậm đặc, Insulin, Heparin/thuốc chống đông, Opioid.

### 2.2. Phân rã Y lệnh thành Lịch Tiêm truyền 24h MAR (`nursing_planner.py`)
- Tự động chuyển đổi các dòng y lệnh thuốc của Bác sĩ thành các mốc tiêm truyền cụ thể trong ngày (06:00, 08:00, 14:00, 20:00).
- Tính toán tốc độ truyền dịch (giọt/phút hoặc ml/giờ) và thời gian truyền khuyến nghị.
- Tích hợp kiểm tra tương kỵ đường truyền tĩnh mạch IV Y-Site tiền định: cảnh báo không truyền chung dây truyền hoặc phải tráng dây truyền bằng NaCl 0.9% trước và sau khi tiêm thuốc.

### 2.3. Đánh giá Dung nạp Đường uống & Vi phân tầng Lâm sàng (`micro_triage`)
- Ghi nhận diễn tiến thực tế tại giường bệnh:
  - Khả năng ăn uống qua đường miệng, có buồn nôn/nôn hay không (`oral_tolerance = True/False`).
  - Tình trạng tri giác (Glasgow), nhịp thở, độ bão hòa oxy SpO2, nhiệt độ và lượng nước tiểu.
  - Tình trạng vết mổ, dẫn lưu, vị trí đặt catheter tĩnh mạch ngoại vi.
- **Cầu nối cho Quyết định Xuống thang (IV-to-PO Step-Down):** Chỉ số `oral_tolerance` do Điều dưỡng ghi nhận là điều kiện tiên quyết trong thuật toán đánh giá xuống thang tại `delta_monitoring.py`. Khi thỏa mãn, hệ thống gợi ý Bác sĩ phê duyệt chuyển kháng sinh đường uống tại **CỔNG GATE_6**.

### 2.4. Kế hoạch Chăm sóc Chuẩn NANDA-I / NIC / NOC (`care_plan_kb.py`)
- Cơ cấu kế hoạch chăm sóc 3 tầng chuẩn mực:
  - **Tầng 1 (Theo dõi đặc thù mặt bệnh):** Kích hoạt các y lệnh theo dõi riêng biệt được định nghĩa trong Disease Cards (`nursing_monitoring_orders`, vd: theo dõi SpO2 liên tục, vỗ rung lồng ngực cho Viêm phổi).
  - **Tầng 2 (Bộ ba NANDA-I · NOC · NIC):**
    - Chẩn đoán Điều dưỡng NANDA-I (vd: *00031 - Thông khí đường thở không hiệu quả* liên quan đến tăng tiết dịch đờm).
    - Kết quả mong đợi NOC (vd: *0410 - Tình trạng hô hấp: Thông khí*, mục tiêu cải thiện trong 24-48 giờ).
    - Can thiệp Điều dưỡng NIC (vd: *3140 - Quản lý đường thở*, gồm các hành động: hút đờm, hướng dẫn ho khạc, duy trì tư thế Fowler).
  - **Tầng 3 (Lịch MAR 24h):** Lịch tiêm truyền và theo dõi dấu hiệu sinh tồn.

### 2.5. Phân định Ranh giới Quyền hạn: Độc lập vs Phải có Y lệnh
- Thuật toán `authority()` phân loại mọi hành động điều dưỡng thành 2 nhóm rõ ràng:
  - `AUTONOMOUS` (Hành động Điều dưỡng Độc lập): Thay đổi tư thế nằm, vỗ rung dẫn lưu tư thế, hướng dẫn thở sâu, chườm ấm hạ sốt, vệ sinh răng miệng, phòng ngừa loét tì đè theo thang Braden. Điều dưỡng được quyền chủ động thực hiện và lưu vào kế hoạch.
  - `ORDER_REQUIRED` (Phải có Y lệnh Bác sĩ): Dùng thuốc, truyền dịch tĩnh mạch, chỉ định xét nghiệm máu/X-quang, thở oxy liều cao.
- **Cơ chế Đề nghị Chỉ định (`nursing_request`):** Khi Điều dưỡng phát hiện người bệnh cần can thiệp vượt thẩm quyền (vd: SpO2 giảm cần thở oxy, sốt cao cần hạ sốt), hệ thống tạo `nursing_request` gửi thẳng đến Bác sĩ điều trị. Bác sĩ chỉ cần bấm *"Thêm vào y lệnh"* để biến thành dòng y lệnh chính thức.

### 2.6. Soạn thảo Phiếu Chăm sóc Điều dưỡng Mẫu số 09/BV-01 (`CareNoteDrafterAgent`)
- Tự động soạn thảo bản nháp Phiếu Chăm sóc (theo mẫu quy định Thông tư Bộ Y tế):
  - **Cột Diễn tiến:** Tóm tắt tình trạng tri giác, dấu hiệu sinh tồn, triệu chứng thực thể và biến thiên trong ca trực.
  - **Cột Thực hiện Y lệnh & Chăm sóc:** Ghi nhận giờ dùng thuốc, loại thuốc đã tiêm truyền, các can thiệp NIC đã thực hiện và đáp ứng của người bệnh.
- **Công nghệ CP03 Hybrid RAG:**
  - Kết hợp BM25 (sparse từ khóa) + FAISS (dense ngữ nghĩa BGE-M3) + Reciprocal Rank Fusion (RRF).
  - Áp dụng kỹ thuật Lost-in-the-Middle re-ranking: đặt các bằng chứng và quy trình kỹ thuật điều dưỡng quan trọng nhất ở đầu và cuối ngữ cảnh để LLM không bị trôi thông tin.
  - Điều dưỡng viên rà soát, chỉnh sửa và ký xác nhận trước khi lưu vào hồ sơ bệnh án.

---

## 3. Bảng Ánh xạ Tập tin Mã nguồn Phân hệ Điều dưỡng

| Tập tin trong `core/clinical_domains/nursing/` | Chức năng Kỹ thuật |
|---|---|
| `care_plan_kb.py` | Cơ sở tri thức NANDA-I, NOC, NIC và liên kết phác đồ |
| `order_checker.py` | Động cơ kiểm tra an toàn 5 Đúng và thuốc High-Alert |
| `ward/orders.py` | Quản lý phiếu y lệnh, xác nhận ba bên, phân quyền điều dưỡng |
| `ward/service.py` | Dịch vụ buồng bệnh, lưu trữ kế hoạch chăm sóc, xử lý đề nghị y khoa |
| `ward/safety.py` | Cầu nối an toàn buồng bệnh (ủy quyền 100% về `safety_grid.py`) |
| `assistant/agent.py` | Trợ lý kỹ thuật điều dưỡng, tra cứu quy trình SOPs và thư viện CP03 |
| `rag/text_utils.py` | Bộ công cụ phân tách văn bản và xử lý ngôn ngữ tự nhiên điều dưỡng |

| Agent tương ứng trong `core/agents/clinical/` | Chức năng Tác nhân |
|---|---|
| `nursing_planner.py` (`NursingPlannerAgent`) | Phân rã y lệnh thành lịch MAR 24h, lập kế hoạch NANDA/NIC/NOC, quản lý GATE_6 |
| `nurse_assistant.py` (`NurseAssistantAgent`) | Trợ lý tra cứu quy trình kỹ thuật SOP (CP03) và chuẩn hóa thao tác |
| `care_note_drafter.py` (`CareNoteDrafterAgent`) | Soạn thảo Phiếu chăm sóc điều dưỡng Mẫu số 09/BV-01 qua Hybrid RAG |

