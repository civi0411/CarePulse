# Phân hệ Bác sĩ Điều trị (`core/clinical_domains/doctor/`) — Đặc tả Kỹ thuật v4.1

Phân hệ Bác sĩ Điều trị (Doctor Workstation Subsystem) là trung tâm ra quyết định chuyên môn và bảo chứng pháp lý trong Kiến trúc **CarePulse (System of Intelligence Overlay v4.1)**. 

Bác sĩ là người giữ quyền tối hậu tại 4 Cổng Kiểm soát Con người (`GATE_3`, `GATE_4`, `GATE_6`, `GATE_5`), đảm bảo nguyên lý bất biến: **"AI Soạn thảo — Bác sĩ Chốt quyền"**.

---

## 1. Năng lực Chuyên môn Cốt lõi của Phân hệ Bác sĩ

Phân hệ Bác sĩ được tổ chức thành 7 năng lực nghiệp vụ lâm sàng mạch lạc:

```mermaid
flowchart TD
    A["1. Tiếp nhận & Triệu chứng<br/>(NLP NegEx + CURB-65 / PSI)"] --> B["2. Chẩn đoán Phân biệt 8 Bước<br/>(13 Gold Cards + PrimeKG DDx)"]
    B --> C["CỔNG GATE_3: Bác sĩ Chốt Chẩn đoán"]
    C --> D["3. Khởi tạo Y lệnh CPOE & WISCA<br/>(Phác đồ Gold Card + Kháng sinh đồ Dự phòng)"]
    D --> E["CỔNG GATE_4: Đồng thuận 3 Bên (BS - DS - ĐD)"]
    E --> F["4. Giám sát Biến thiên & Đánh giá Xuống thang<br/>(ΔLab, Oral Tolerance, IV-to-PO)"]
    F --> G["CỔNG GATE_6: Bác sĩ Duyệt Xuống thang Kháng sinh"]
    G --> H["5. Động cơ Điều chỉnh Y lệnh Hàng ngày<br/>(Daily Order Diff: 5 Hành động QĐ 5631)"]
    H --> I["CỔNG GATE_5: Ký số Tổng kết Bệnh án Xuất viện<br/>(Mẫu số 01/BV-BYT + Dặn dò Bệnh nhân)"]
```

---

## 2. Chi tiết 7 Động cơ Lâm sàng Phục vụ Bác sĩ

### 2.1. NLP Y khoa Nhận diện Phủ định NegEx (`nlp.py`)
- Trích xuất thực thể lâm sàng (triệu chứng cơ năng, thực thể) từ văn bản tự do tiếng Việt.
- Thuật toán NegEx tiền định: nhận diện cụm từ phủ định ("không ho", "không sốt", "chưa phát hiện ran") để loại trừ gán nhầm triệu chứng dương tính.
- Chuẩn hóa triệu chứng theo danh mục `knowledge/doctor/symptom_lexicon.yaml`.

### 2.2. Tính Điểm Phân tầng Lâm sàng Tiền định (`scoring.py`)
- **CURB-65 (Viêm phổi cộng đồng):**
  - **C**onfusion (Lú lẫn: Abbreviated Mental Test $\le 8$ hoặc mất định hướng).
  - **U**rea (Ure máu $> 7\text{ mmol/L}$, LOINC `3094-0`).
  - **R**espiratory Rate (Nhịp thở $\ge 30\text{ lần/phút}$).
  - **B**lood Pressure (Huyết áp: Tâm thu $< 90\text{ mmHg}$ hoặc Tâm trương $\le 60\text{ mmHg}$).
  - **65** (Tuổi $\ge 65$).
  - Phân tầng nguy cơ: Điểm 0-1 (Ngoại trú); Điểm 2 (Nội trú ngắn hạn); Điểm 3-5 (Nội trú nặng / ICU).
- **PSI (Pneumonia Severity Index / Fine Score):** Tính toán chi tiết 20 yếu tố lâm sàng & cận lâm sàng.

### 2.3. Đường ống Chẩn đoán Phân biệt 8 Bước (`hybrid_pipeline.py`)
- **Bước 1 (NLP Triệu chứng):** Bóc tách triệu chứng dương tính và phủ định.
- **Bước 2 (Trọng số Dịch tễ):** Tra cứu trọng số thực nghiệm `symptom_empirical_weights.yaml`.
- **Bước 3 (Truy xuất Tri thức Bệnh học):** Đối chiếu 13 Disease Cards chuẩn hóa (`knowledge/doctor/disease_cards/*.yaml`) và mạng lưới PrimeKG.
- **Bước 4 (Phân tách Phân tầng 2 Nhóm Rõ ràng):**
  - `calibrated_candidates`: Ứng viên bệnh đã được kiểm chứng lâm sàng (`HUMAN_REVIEWED`), có độ tin cậy cao, xác suất định lượng.
  - `broad_uncalibrated_suggestions`: Gợi ý mở rộng (`SYNTHETIC_PRIOR / BROAD_CANDIDATE`) để bác sĩ không bỏ sót bệnh hiếm nhưng không gán xác suất giả.
- **Bước 5 (Ghim Bệnh Cấp cứu Không được Bỏ sót):** Tự động phát hiện và ghim cứng `must_not_miss_pinned` (vd: Thuyên tắc phổi, Phù phổi cấp, Sốc nhiễm khuẩn).
- **Bước 6 (Chỉ định Cận lâm sàng Tiên quyết):** Đề xuất xét nghiệm/chẩn đoán hình ảnh xác định chẩn đoán (`workup_orders`).
- **Bước 7 (Phân loại Nguy cơ & Nơi Điều trị):** Đề xuất phân tầng (`disposition.py`: Ngoại trú, Khoa Nội, ICU).
- **Bước 8 (Kích hoạt GATE_3):** Chờ Bác sĩ xác nhận chẩn đoán chính thức trước khi sinh y lệnh điều trị.

### 2.4. Kháng sinh đồ và Mô hình Bao phủ Dịch tễ WISCA (`wisca.py`)
- **Weighted Incidence Syndromic Antibiogram (WISCA):**
  - Tính toán xác suất bao phủ vi sinh thực nghiệm của phác đồ kháng sinh:
    $$P(\text{coverage}) = \sum_{i=1}^{N} p_i \cdot s_i$$
    Trong đó: $p_i$ là tỷ lệ phân lập vi khuẩn $i$ tại bệnh viện; $s_i$ là độ nhạy cảm của vi khuẩn $i$ với phác đồ.
  - Khoảng tin cậy Wilson 95% ($CI_{95\%}$) bảo đảm tính chuẩn tắc thống kê y học.
  - Tra cứu trực tiếp theo Tenant Antibiogram (`knowledge/hospital_tenants/<tenant_id>/wisca_antibiogram.yaml`).

### 2.5. Động cơ Khởi tạo Y lệnh CPOE Thông minh (`initial_orders.py` & `order_builder.py`)
- **Nguyên lý Fail-Closed:** Yêu cầu đã xác nhận chẩn đoán (`GATE_3`) mới cho phép sinh y lệnh điều trị. Nếu chưa có chẩn đoán, trả về `status="requires_gate_3"`.
- **Phân tầng Y lệnh 2 Tầng (Tier A & Tier B):**
  - **Tier A (Phác đồ Chuẩn Vàng):** Sinh đơn thuốc định lượng chi tiết từ 13 Disease Cards (hoạt chất, hàm lượng, liều dùng, đường dùng, khoảng cách đưa liều) kết hợp kết quả bao phủ WISCA.
  - **Tier B (Gợi ý Mở rộng):** Với bệnh nằm ngoài 13 Gold Cards, chỉ gợi ý nhóm hoạt chất/mã ATC từ `clinical_recommendations.yaml` và PrimeKG kèm nhãn cảnh báo `BROAD_SUGGESTION / REQUIRE_PHYSICIAN_VERIFY`. **Tuyệt đối không tự suy diễn liều lượng cụ thể.**
- **Tự động kích hoạt Lưới An toàn Thuốc:** Kiểm tra tức thời DDI, suy thận eGFR, dị ứng chuỗi R1 qua `core/clinical_domains/pharmacy/safety_grid.py`.

### 2.6. Theo dõi Biến thiên Cận lâm sàng & Xuống thang Kháng sinh (`delta_monitoring.py`)
- **Theo dõi $\Delta\text{Lab}$ Bi-Temporal:** Đối chiếu các chỉ số sinh hóa/huyết học theo thời gian thực (Bạch cầu, CRP, Procalcitonin, Creatinin, Khí máu động mạch).
- **Tiêu chuẩn Xuống thang Kháng sinh Tiêm sang Uống (IV-to-PO Step-Down):**
  - Đánh giá theo 5 tiêu chí lâm sàng QĐ 5631/QĐ-BYT:
    1. Hết sốt liên tục $\ge 24\text{ giờ}$ (Nhiệt độ $< 37.8^\circ\text{C}$).
    2. Huyết động ổn định, nhịp thở bình thường.
    3. Bạch cầu và chỉ số viêm (CRP/PCT) xu hướng giảm $\ge 30\%$.
    4. Khả năng dung nạp đường uống tốt (`oral_tolerance = True`, do Điều dưỡng ghi nhận).
    5. Không còn chỉ định nhiễm khuẩn sâu/nặng cần duy trì nồng độ đỉnh tĩnh mạch.
  - Đề xuất kích hoạt **CỔNG GATE_6** để Bác sĩ phê duyệt chuyển kháng sinh uống.

### 2.7. Động cơ Điều chỉnh Y lệnh Hàng ngày (`order_diff.py`)
- Tự động so sánh y lệnh ngày hôm trước với tình trạng lâm sàng hiện tại, đề xuất 5 hành động chuẩn mực theo Hướng dẫn Quản lý Kháng sinh QĐ 5631/QĐ-BYT:
  1. `CONTINUE`: Tiếp tục y lệnh khi diễn tiến phù hợp và chưa đủ ngày điều trị tối thiểu.
  2. `ADJUST_DOSE`: Điều chỉnh liều khi chức năng thận eGFR thay đổi hoặc biến thiên cân nặng.
  3. `STEP_DOWN`: Xuống thang kháng sinh từ đường tĩnh mạch sang đường uống khi thỏa mãn 5 tiêu chí IV-to-PO.
  4. `DISCONTINUE`: Ngừng thuốc khi đã đủ thời gian điều trị (DOT - Days of Therapy) hoặc có độc tính cận lâm sàng.
  5. `ADD_NEW`: Bổ sung thuốc điều trị biến chứng mới phát sinh.

### 2.8. Tổng kết Bệnh án Xuất viện (`discharge.py`)
- Soạn thảo bản nháp Tổng kết bệnh án xuất viện theo Mẫu số 01/BV-BYT của Bộ Y tế:
  - Tóm tắt quá trình bệnh lý, chẩn đoán ra viện kèm mã ICD-10 chính và phụ.
  - Tóm tắt kết quả cận lâm sàng có giá trị chẩn đoán.
  - Phương pháp điều trị và danh sách thuốc đã dùng (kèm tổng thời gian DOT).
  - Tình trạng người bệnh lúc ra viện.
  - Đơn thuốc ngoại trú xuất viện (tự động kiểm tra an toàn và BHYT).
  - Hướng dẫn chế độ ăn uống, vận động và dặn dò dấu hiệu cảnh báo tái khám khẩn cấp (Red Flags).
- Trình Bác sĩ trưởng ca ký số tại **CỔNG GATE_5**.

---

## 3. Bảng Ánh xạ Tập tin Mã nguồn Phân hệ Bác sĩ

| Tập tin trong `core/clinical_domains/doctor/` | Chức năng Kỹ thuật |
|---|---|
| `scoring.py` | Tính điểm lâm sàng tiền định CURB-65 và PSI |
| `nlp.py` | NLP tiếng Việt y khoa, bóc tách thực thể và phủ định NegEx |
| `hybrid_pipeline.py` | Đường ống chẩn đoán phân biệt 8 bước, phân tách calibrated và broad suggestions |
| `disposition.py` | Động cơ phân tầng nguy cơ và quyết định nhập viện / ngoại trú / ICU |
| `wisca.py` | Động cơ kháng sinh đồ dịch tễ WISCA ($P(\text{cover}) = \sum_i p_i s_i$ + Wilson CI) |
| `initial_orders.py` | Khởi tạo y lệnh CPOE tiên quyết và phác đồ điều trị ban đầu |
| `order_diff.py` | Động cơ điều chỉnh y lệnh hàng ngày (Daily Order Diff 5 hành động QĐ 5631) |

| Agent tương ứng trong `core/agents/clinical/` | Chức năng Tác nhân |
|---|---|
| `diagnostic.py` (`DiagnosticAgent`) | Trích xuất triệu chứng, tính CURB-65, gợi ý ICD-10, quản lý GATE_3 |
| `order_builder.py` (`OrderBuilderAgent`) | Soạn thảo phác đồ điều trị 2 tầng (Gold Cards & Tier B), quản lý GATE_4 |
| `delta_monitoring.py` (`DeltaMonitoringAgent`) | Theo dõi $\Delta\text{Lab}$, tiêu chí IV-to-PO, quản lý GATE_6 |
| `discharge.py` (`DischargeAgent`) | Soạn thảo Tổng kết bệnh án Mẫu 01/BV-BYT và đơn thuốc xuất viện, quản lý GATE_5 |

