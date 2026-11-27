# CAREPULSE — BẢN ĐẶC TẢ TỔNG THỂ HỢP NHẤT (MASTER BLUEPRINT v1.0)

> **Định vị cốt lõi:** **CarePulse** là **Hệ thống Lớp phủ Trí tuệ Lâm sàng Không Điểm Nghẽn (*Zero-Bottleneck Clinical System of Intelligence — Sidecar Overlay*)** chạy song song ngay bên cạnh hạ tầng HIS / LIS / PACS / Kho Dược sẵn có của bệnh viện. Sản phẩm được thiết kế theo mô hình **Artifact-First** (*Soạn sẵn phiếu chuyên môn — Không dùng Chatbot làm giao diện chính*), vận hành trên một **Động cơ Tích lũy Trạng thái Tuần tự neo theo toàn bộ hành trình người bệnh**, tách bạch hoàn toàn giữa **Lõi Sản phẩm Đi viện (Production Core — 6 Mặt phẳng)** và **Nhánh Nghiên cứu Đột phá (R&D Lab)**.

> [!NOTE]
> **Quy ước độ tin cậy trong toàn bộ tài liệu:**
> - `[ĐÃ ĐO]`: Đã kiểm chứng trực tiếp trên mã nguồn, dữ liệu hoặc kết quả chạy kiểm thử thực tế trong repository.
> - `[MỤC TIÊU]`: Chỉ tiêu kiến trúc, hiệu năng hoặc tải hệ thống cần đo kiểm chính thức trước khi công bố.
> - `[XÁC NHẬN]`: Quy chế chuyên môn, biểu mẫu hoặc hành lang pháp lý cần Hội đồng bệnh viện và Pháp chế phê duyệt trước khi áp dụng trên người bệnh thật.

---

## Mục lục

1. [Định vị Sản phẩm, 10 Nguyên tắc Bất biến & 3 Vòng tròn Đối tượng](#1-định-vị-sản-phẩm-10-nguyên-tắc-bất-biến--3-vòng-tròn-đối-tượng)
2. [Mô hình Toán học Cốt lõi: Động cơ Tích lũy Trạng thái 4 Chiều & Neo Full Bệnh Nhân](#2-mô-hình-toán-học-cốt-lõi-động-cơ-tích-lũy-trạng-thái-4-chiều--neo-full-bệnh-nhân)
3. [Hành trình Ca Bệnh Đầu–Cuối, Rẽ Nhánh & Rà Soát Đa Ngày (100% SI)](#3-hành-trình-ca-bệnh-đầucuối-rẽ-nhánh--rà-soát-đa-ngày-100-si)
4. [Kiến trúc Hệ thống 6 Mặt phẳng: Tách Cứng Production Core vs. R&D Lab](#4-kiến-trúc-hệ-thống-6-mặt-phẳng-tách-cứng-production-core-vs-rd-lab)
5. [Phủ Mọi Chuyên khoa: Độ phủ 3 Bậc, Sàn An toàn 6 Lớp & Tổ chức 2 Trục](#5-phủ-mọi-chuyên-khoa-độ-phủ-3-bậc-sàn-an-toàn-6-lớp--tổ-chức-2-trục)
6. [Trải nghiệm UX/UI Artifact-First, Chống Ký Máy Móc & 8 Biểu mẫu Pháp lý](#6-trải-nghiệm-uxui-artifact-first-chống-ký-máy-móc--8-biểu-mẫu-pháp-lý)
7. [Bốn Mũi nhọn R&D Đột phá & Khung Kiểm chứng Học thuật (DECIDE-AI)](#7-bốn-mũi-nhọn-rd-đột-phá--khung-kiểm-chứng-học-thuật-decide-ai)
8. [Tích hợp HIS Chỉ-Đọc, Hạ tầng Scale 50 → 8.000 Giường & Pháp lý Việt Nam](#8-tích-hợp-his-chỉ-đọc-hạ-tầng-scale-50--8000-giường--pháp-lý-việt-nam)
9. [Trạng thái Codebase Trung thực & Lộ trình Khóa Sổ v1.0](#9-trạng-thái-codebase-trung-thực--lộ-trình-khóa-sổ-v10)

---

## 1. Định vị Sản phẩm, 10 Nguyên tắc Bất biến & 3 Vòng tròn Đối tượng

### 1.1. Bốn trụ cột định vị cốt lõi

1. **Sidecar Overlay Không Xâm Lấn (`Zero-Copy`, `Fail-Open` vận hành):**
   - HIS/EMR của bệnh viện giữ 100% quyền **System of Record** (bệnh án pháp lý 10–20 năm, chữ ký số, kho dược, viện phí, thanh toán BHYT).
   - CarePulse chạy trên mạng LAN nội viện, chỉ đọc từ HIS, không migrate cơ sở dữ liệu, không bắt nhập liệu hai lần. Nếu tắt CarePulse, toàn bộ bệnh viện vẫn chạy bình thường 100%.
2. **Artifact-First (Không phải Chatbot):**
   - Khi mở ca bệnh, toàn bộ thông tin quyết định và bản nháp phiếu chuyên môn đã được dựng sẵn 80–90% để nhân viên y tế quét nhanh, tinh chỉnh và ký/in.
   - Ngăn hỏi đáp AI lùi xuống làm cửa trượt phụ chỉ-đọc (`SlideDrawer`), đóng mặc định bên phải (`⌘K`).
3. **Tách Cứng Ranh Giới Code Tất Định và AI Có Kiểm Soát (*Neuro-Symbolic Split*):**
   - **100% Code Tất định (`0% LLM`):** Toàn bộ phép tính thang điểm, thanh thải thận, lọc tương tác đa thuốc, lưới an toàn 6 lớp, độ bao phủ kháng sinh WISCA, lịch tiêm truyền MAR 24 giờ và dữ liệu xuất bản in chạy bằng code thuần + Đồ thị Tri thức (`KG Engine`).
   - **Lớp AI Có Kiểm Soát (Làn 2 bất đồng bộ):** LLM chỉ đảm nhiệm biện luận ưu/nhược điểm (*Trade-offs*), gợi ý giả thuyết mở bậc 0 (chưa kiểm chứng), OCR phiếu giấy tuyến dưới, giải trình đa chặng (*Patient-Conditioned GraphRAG*) và dịch tờ dặn dò thân nhân — luôn bị khóa chặt qua `EvidenceBundle → ClaimPlan → Verifier V0–V6`.
4. **Fail-Closed về An toàn AI, Yên lặng Mặc định:**
   - Thiếu dữ liệu nền (`unknown`) hoặc hệ thống truy xuất vector bị suy giảm (`DEGRADED`) thì tuyệt đối không chấm xanh *"An toàn"* và không tự tính liều, nhưng **không bao giờ khóa nút cứu người cấp cứu (`STAT`)**.
   - Chỉ ngắt quãng với cảnh báo `CRITICAL` đúng thời điểm tay chạm nút kê hoặc pha/thực hiện thuốc.

### 1.2. Mười Nguyên tắc Bất biến & Ranh giới Trách nhiệm

| # | Nguyên tắc Bất biến (The 10 Hard Invariants) | Hiện thực hóa Kỹ thuật |
|---|---|---|
| **1** | **Code quyết định phần an toàn** | LLM không bao giờ được ghi đè hoặc làm nhẹ cảnh báo `CRITICAL` / `HARD_BLOCK`. |
| **2** | **Truy vết nguồn gốc 100%** | Mọi số liệu bấm 1 chạm về `fact_id`, giờ lấy mẫu (`valid_time`), đơn vị SI, số trang / `source_id` trong [`sources.yaml`](../knowledge/shared_standards/sources.yaml). |
| **3** | **Tri-state trung thực** | Tách rạch ròi `unknown` / `none_confirmed` / `present` — không bao giờ ngầm hiểu *"chưa nhập dị ứng"* là *"không dị ứng"*. |
| **4** | **Fail-Closed an toàn, Fail-Open vận hành** | Thiếu dữ liệu chặn chấm xanh tự động, nhưng luôn mở nút `STAT Break-the-Glass` và không làm treo HIS. |
| **5** | **Yên lặng mặc định** | Không bão popup; áp dụng mật độ `1–3–1` và cảnh báo thụ động có gom nhóm cơ chế. |
| **6** | **Không thêm việc ròng** | Có Ngân sách độ vướng cho mỗi thao tác và công tắc tắt độc lập từng tính năng ([`kill_switch.py`](../core/infrastructure/governance/kill_switch.py)). |
| **7** | **Người hành nghề chốt quyền** | Mọi đầu ra của CarePulse luôn là `DRAFT` cho tới khi Bác sĩ / Điều dưỡng xác nhận ký; chống ký máy móc (*Anti-Automation Bias*). |
| **8** | **Một sự thật duy nhất** | Bác sĩ, Điều dưỡng, Dược sĩ và LLM cùng đọc trên 1 hợp đồng [`EvidenceBundle`](../core/domain/evidence.py) và 1 dòng thời gian [`DerivedTimeline`](../core/domain/timeline.py). |
| **9** | **Tri thức có vòng đời** | Mọi quy tắc trong [`knowledge/`](../knowledge/registry.yaml) đều có phiên bản, ngày hiệu lực (`effective_from`), người phê duyệt và khả năng rollback. |
| **10** | **Đo trước khi tuyên bố** | Mọi mô hình ML/R&D chưa hiệu chuẩn phải tắt mặc định ở Pilot (`enable_experimental_rd = False`) và chỉ bật sau kiểm định thực nghiệm. |

**Ranh giới CarePulse KHÔNG làm:**
- Không tự kê đơn, không tự ký số, không ghi đè CSDL HIS.
- Không hướng dẫn kỹ thuật mổ hay gây mê; AI hình ảnh (`TIER_C`) không tự ra chỉ định phẫu thuật.
- Không tự động hạ bậc hoặc tắt cảnh báo bằng thuật toán ngầm.
- Không bịa số đo bệnh án (chỉ số chưa đo in `[___]`) và không tự nạp dữ liệu bệnh nhân vào kho tri thức chuẩn `knowledge/`.

### 1.3. Ba Vòng tròn Đối tượng (Tối giản còn đúng 2 Vai Vận hành Hằng ngày)

| Vòng tròn | Đối tượng | Nhịp sử dụng | Công việc cốt lõi CarePulse giải quyết |
|---|---|---|---|
| **Vòng 1: Vận hành hằng ngày (2 Vai trò chính)** | **1. Bác sĩ** *(Nội trú, Ngoại trú, Nội khoa quanh mổ)* | Liên tục mỗi ca khám / đi buồng | Nắm ca 3 giây (Thẻ ca / Flashback tiền sử) → Đặt CLS 3 lý do → Duyệt/sửa Chẩn đoán 4 thành phần → Trực tiếp duyệt/sửa Y lệnh & Thuốc (Tác nhân Dược lý Tất định bảo vệ ngầm) → Theo dõi `Order-Diff`, SBAR chuyển khoa, Tổng kết ra viện. **Bác sĩ ký là y lệnh có hiệu lực ngay (`OFFICIAL` · `two_lane`).** |
| **Vòng 1 (tiếp)** | **2. Điều dưỡng** *(Buồng bệnh, Cấp cứu, ICU)* | Liên tục theo giờ ca trực 24/7 | Nhận đầu ra tách sẵn **2 luồng độc lập**: **(a) Luồng Theo dõi** (nhập sinh hiệu, SpO2/O2, nước tiểu Foley, diễn biến — tự chảy ngược cập nhật cho Bác sĩ) và **(b) Luồng Thực hiện theo khung giờ** (`MAR 24h` / `MAR Diff`, 5 Đúng, cảnh báo tương kỵ Y-Site theo tuổi, hoãn liều `DoseHeld` có lý do) + Tra SOP CP03 nguyên văn & Phiếu chăm sóc (TT 32/2023). |
| **Vòng 2: Hậu kiểm ngoại lệ (Bất đồng bộ — không chặn luồng)** | **3. Dược sĩ Lâm sàng** | Chỉ mở khi có ca ngoại lệ *(theo NĐ 131/2020 `[XÁC NHẬN]`)* | **Không chặn giờ tiêm thường quy.** Chỉ xử lý 3 nhóm ngoại lệ trên Hàng đợi Ngoại lệ: **(1)** Bác sĩ chỉ định vượt cảnh báo chặn (`Override`), **(2)** Ca cấp cứu `STAT` cần hậu kiểm, **(3)** Kháng sinh quản lý đặc biệt (QĐ 5631) / suy thận đa thuốc nặng → Gửi khuyến nghị chỉnh liều 1 chạm về Bác sĩ. |
| **Vòng 3: Gián tiếp (Đầu ra & Quản trị)** | **Người bệnh & Thân nhân · Khoa XN · Hội đồng Thuốc (P&T) · IT** | Không thao tác luồng lâm sàng | • **Người bệnh:** Nhận Tờ dặn dò 4 buổi (Sáng–Trưa–Chiều–Tối) + 5 dấu hiệu cờ đỏ (A4/A5 + QR).<br>• **Khoa XN:** Cấp khoảng tham chiếu & ngưỡng nguy kịch theo tuổi/giới/thai kỳ.<br>• **Hội đồng Thuốc & IT:** Duyệt ngưỡng cảnh báo thủ công, vận hành HIS Read-Only Adapter & Kill Switch. |

---

## 2. Mô hình Toán học Cốt lõi: Động cơ Tích lũy Trạng thái 4 Chiều & Neo Full Bệnh Nhân

Toàn bộ dữ liệu sống của người bệnh không được xem là chuỗi văn bản chat, mà là một tập trạng thái có cấu trúc cập nhật liên tục theo thời gian thực, trong đó **trọng số độ tươi luôn được tính động tại thời điểm truy vấn** (không lưu tĩnh vào bản ghi gốc):

$$X(t) = \Bigl\{\,\bigl\langle x_i,\;\tau(x_i \mid t, E_{\text{MAR}}),\;\alpha_i,\;\sigma_i(t)\bigr\rangle \;\Bigm|\; x_i \in \mathcal{H}_{\le t},\;\sigma_i(t) \notin \{\text{superseded},\,\text{retracted}\}\,\Bigr\}$$

- **`x_i` (`FactRecord` bất biến):** Lưu `fact_id`, mã chuẩn (`loinc_code` / `find_code` / `atc`), giá trị quy đổi 100% **đơn vị SI**, `valid_time` (thời điểm sinh lý lấy mẫu), `recorded_time` (thời điểm nhập máy), `supersedes_fact_id` (bản đính chính), `source_system`, `source_ref` và trạng thái nguồn (`preliminary`, `final`, `corrected`, `superseded`, `retracted`).
- **`τ(x_i | t, E_MAR)` (Hàm suy giảm động — bọc trong `EvaluatedFact`):** Tính mỗi lần truy vấn dựa trên hằng số bán rã sinh lý theo LOINC và các mũi thuốc đã thực tiêm (`mar.status == "GIVEN"`) nằm nghiêm ngặt trong khoảng thời gian đã xảy ra `valid_time < administered_time <= query_time` (chặn tuyệt đối rò rỉ dữ liệu tương lai và lệch đồng hồ):

$$\tau(x_i \mid t, E_{\text{MAR}}) = \exp\Bigl(-\lambda_{\text{loinc}}\cdot\max(0,\,\Delta t)\Bigr)\times\prod_{\substack{e \in E_{\text{MAR}}^{\text{GIVEN}}\\ t_{\text{valid}} < t_e \le t}} \gamma_{\text{drug,loinc}}$$

  Nếu trọng số `τ < 0.35` do mũi thuốc can thiệp (ví dụ tiêm Insulin+Glucose hay Furosemide sau khi lấy mẫu Kali máu), dữ kiện tự mang nhãn động `STALE_BY_INTERVENTION` và bị cấm dùng để chỉnh liều tiếp theo.
- **`α_i` (Phân cấp Thẩm quyền):** `TIER_A` (Bác sĩ/LIS/RIS xác nhận chính thức) luôn thắng `TIER_B` (suy dẫn tất định) và `TIER_C` (gợi ý ML/AI Vision/Radar — không bao giờ tự khóa y lệnh).

### 2.1. "Neo Full Bệnh Nhân" Không Vi phạm Pháp lý (`Overlay A` + `NĐ 13/2023`)

CarePulse không tạo Shadow EMR và không tự lưu lịch sử bệnh án nhiều năm trong CSDL riêng:
- **HIS là nơi lưu bền duy nhất** (`X_long` nhiều năm). Khi bệnh nhân vào viện hoặc tái khám, CarePulse đọc chỉ-đọc từ HIS qua Adapter (`< 500 ms` `[MỤC TIÊU]`) để dựng **Flashback Card** gồm 3–5 đợt khám gần nhất liên quan + **4 Cờ Dọc Có Mã Hóa (*Codified Longitudinal Flags*)** hoàn toàn xác định (cấm AI tự suy diễn nhân quả kiểu Risk Pattern Miner từ 1–2 ca):
  1. **Creatinin / eGFR nền cá thể:** Trung vị hoặc giá trị ổn định ngoại trú trong 7–365 ngày trước.
  2. **Lịch sử vi khuẩn đa kháng (MDRO):** Chủng ESBL / MRSA / CRE phân lập trong 90–365 ngày.
  3. **Biến cố thuốc & Dị ứng đã xác nhận (`Verified ADR/Allergy`):** Kèm cơ chế (IgE tức thì vs. SJS/TEN, DRESS).
  4. **Cụm bệnh nền & Thuốc dài hạn có đuôi nguy cơ (`PK Tail`):** Warfarin, SGLT2i, chẹn Beta, Corticoid kéo dài.
- **Chính sách Cache & Xóa dữ liệu:** Dữ kiện tính toán dựng trên RAM khi xử lý request; bản nháp đang dở, `Idempotency-Key` và cache chia sẻ giữa các worker nằm trong `ThinAIStore` (SQLite mã hóa tầng tệp / Redis có TLS) với **TTL tự xóa sau 48 giờ kể từ khi xuất viện (`DISCHARGED`)**. Không dùng mã hóa AES-256 giả tạo trên object RAM trong cùng tiến trình Python.

### 2.2. Thuật toán Nén 3 Tầng (Giữ Context LLM 4–8K Token Mà Không Mất Biến Cố)

1. **Raw Layer (cho Code & ML):** Giữ toàn bộ mốc đo trong đợt nằm viện để tính độ dốc (`Δ`), tổng ngày kháng sinh (`DOT`) và kiểm tra MAR Decay.
2. **Daily Summary Layer (nén cuối mỗi ngày):**
   - *Sinh hiệu:* `min / max / median` theo khung 8 giờ cộng thêm mọi bản ghi thô chạm ngưỡng báo động (`NEWS2 >= 5`, tụt HA, tụt `SpO2/FiO2`).
   - *Xét nghiệm:* Giữ toàn bộ bản ghi thỏa điều kiện `is_abnormal(f) OR is_delta_significant(f, prev_48h)` (bắt buộc giữ biến thiên nhanh kể cả khi giá trị tuyệt đối vẫn trong khoảng tham chiếu — ví dụ Creatinin `60 → 95 µmol/L` đã là AKI KDIGO 1, hoặc Hb tụt `-27 g/L` trong 24 giờ), cộng giá trị cuối của các chỉ số bình thường ổn định.
   - *MAR & Ghi chú:* Giữ nguyên MAR (phục vụ tính `τ` động) và sự kiện lâm sàng chính.
3. **Working Layer (cho LLM chính):** Chỉ nạp **4 Cờ Dọc + 24–48 giờ gần nhất + toàn bộ vấn đề đang hoạt động và bất thường chưa giải thích**.

---

## 3. Hành trình Ca Bệnh Đầu–Cuối, Rẽ Nhánh & Rà Soát Đa Ngày (100% SI)

### 3.1. Luồng 6 bước tuần tự xuyên suốt (`X_0 → X_4`)

1. **Tiếp nhận (`X_0`):** Nhập thông tin cá nhân, sinh hiệu, triệu chứng + Adapter đọc tự động tiền sử/Flashback/4 Cờ Dọc từ HIS → Gợi ý ngay **gói CLS 3 mục đích theo ngưỡng Pauker–Kassirer**:
   - `CONFIRM`: Xác nhận chẩn đoán chính.
   - `RULE_OUT_FATAL`: Loại trừ cờ đỏ nguy kịch.
   - `BASELINE_FOR_THERAPY`: Đo nền cho thuốc BN đang uống (INR cho Warfarin, ECG QTc trước Quinolone/Macrolide).
2. **Tiếp nhận CLS & Tầng Model Chuyên biệt (`X_1 = X_0 ∪ {x_CLS, x_ML}`):** Khi LIS/PACS trả kết quả, các model/diễn giải chuyên biệt (Vision X-quang/CT, ECG QTc/ST, 10 Bộ diễn giải Panel Xét nghiệm) phân tích và gắn nhãn thẩm quyền rõ ràng (`TIER_A` cho kết luận khoa XN/CĐHA vs. `TIER_C` cho tín hiệu AI hỗ trợ) rồi nhập vào `X_1`.
3. **Suy luận Chẩn đoán Chuẩn Lâm sàng:** Toàn bộ `X_1` đi qua **Giao điểm Chẩn đoán 4 Lớp** (*Prior dịch tễ Việt Nam [mùa Dengue, Lao, Whitmore, MDR 90 ngày]* → *Hội chứng hóa NegEx* → *Cập nhật Bayes gom trục chống đếm trùng SIRS* → *Khóa Tiêu chuẩn Vàng tất định như Sepsis-3, KDIGO, IDSA CAP*) + KG để xuất bản nháp **Chẩn đoán 4 thành phần** (*Bệnh chính + Trạng thái `SUSPECTED`/`PROBABLE`/`CONFIRMED` · Mức độ nặng · Biến chứng cấp · Bệnh nền/Căn nguyên*), tách rõ nhóm *Đã hiệu chỉnh* vs *Cần cân nhắc thêm*, **không hiển thị xác suất `%` khi chưa hiệu chuẩn**.
4. **Bác sĩ Duyệt/Sửa Chẩn đoán (`X_2`) — Điểm Rẽ Nhánh Ngoại trú / Nội trú:** Nếu Bác sĩ sửa chẩn đoán, toàn bộ bước sau tự tính lại theo chẩn đoán mới. Dựa trên tiêu chí nhập viện (`CURB-65 >= 2`, `NEWS2 >= 5`, `KDIGO AKI >= Giai đoạn 2`, `Lactate >= 4 mmol/L`, `SpO2 < 90%` khí trời, không uống được), một ca Ngoại trú có thể chuyển 1 chạm sang Nội trú mang theo trọn vẹn `X_2`.
5. **Gợi ý Y lệnh & Bác sĩ Duyệt Trực tiếp Thuốc (`X_3`):** Đề xuất 2–3 phương án phác đồ (kèm độ bao phủ WISCA có khoảng tin cậy Wilson 95%, ưu/nhược điểm, danh sách *Thuốc đã loại* kèm lý do sinh lý, và bảng tạm ngưng thuốc nền `HOLD`). Tác nhân Dược lý Tất định quét ngầm toàn bộ 6 lớp an toàn ngay trên màn hình Bác sĩ → Bác sĩ duyệt/sửa (hoặc ghi đè 1 chạm có lý do mã hóa nếu gặp `CRITICAL`) → **Y lệnh thành `OFFICIAL` ngay lập tức (`two_lane`)**.
6. **Phân tán Đầu ra (`X_4`):**
   - **Nhánh Ngoại trú (`OPD` — TT 52/2017):** 1 chữ ký Bác sĩ → xuất Đơn thuốc, lịch tái khám, Tờ dặn dò 4 buổi; kết thúc lượt khám (không tạo MAR).
   - **Nhánh Cấp cứu (`STAT Break-the-Glass`):** Bỏ qua cảnh báo không nguy kịch, không khóa nút ký ngay cả khi thiếu dữ liệu nền → Điều dưỡng tiêm ngay → tự mở vé hậu kiểm gửi Dược sĩ sáng hôm sau.
   - **Nhánh Nội trú (`IPD` — Vòng lặp đa ngày):** Tự tách thành đúng **2 luồng cho Điều dưỡng**: *(1) Luồng Theo dõi* (sinh hiệu, nước tiểu Foley, diễn biến) và *(2) Luồng Tác vụ Thực hiện theo khung giờ* (`MAR 24h` / `MAR Diff`, 5 Đúng, Y-Site, hoãn liều `DoseHeld`).

### 3.2. Vòng lặp Nội trú Đa ngày & Chuẩn Ngưỡng Y khoa (100% Đơn vị SI)

Sang ngày thứ `d`, tập trạng thái tự cộng gộp dữ liệu ngày trước:

$$X^{(d)} = X^{(d-1)} \cup \bigl\{x_{\text{ĐD-TheoDõi}}^{(d-1)},\;x_{\text{ĐD-ThựcHiện}}^{(d-1)},\;x_{\text{CLS-Mới}}^{(d)}\bigr\}$$

Hệ thống chạy rà soát theo **2 nhịp thời gian tách biệt**:

#### Nhịp 1 — Cảnh báo Suy sụp Cấp (Liên tục theo giờ)
- **AKI KDIGO Giai đoạn 1 (đủ 3 nhánh):** Creatinin tăng `>= 26.5 µmol/L` trong 48 giờ, HOẶC tăng `>= 1.5` lần nền trong 7 ngày, HOẶC nước tiểu Foley `< 0.5 mL/kg/giờ` liên tục `>= 6 giờ` (`< 0.3 mL/kg/giờ` từ 24 giờ là AKI nặng).
- **Hô hấp & Huyết động:** Đánh giá cặp `SpO2` kèm `FiO2` / lưu lượng oxy (tỉ số `SpO2/FiO2` hoặc tăng nhu cầu oxy — không xét tụt `SpO2` đơn độc); `NEWS2 >= 5` (can thiệp) / `>= 7` (cấp cứu); `qSOFA >= 2` (tại giường, không thay `NEWS2`); `Lactate >= 2 mmol/L` (đánh giá) / `>= 4 mmol/L` (sốc nhiễm khuẩn); Troponin theo động học `0h/1h/3h` (ESC).
- **Đông máu, Huyết học & Gan mật (100% SI):**
  - **INR tách 2 nhánh:** Đang chảy máu/mổ khẩn → xử trí đảo ngược khẩn ngay cả ở `INR 2.5–3.5` vs. Không chảy máu → cân nhắc Vitamin K uống khi `INR > 10` (ACCP/CHEST).
  - **Tiểu cầu:** `< 50 G/L` (chặn thủ thuật xâm lấn) / `< 20 G/L` (nguy cơ xuất huyết tự phát).
  - **D-dimer chỉnh theo tuổi:** Phân biệt rõ đơn vị **FEU (`tuổi × 10 µg/L`)** vs. **DDU (`tuổi × 5 µg/L`)** và chỉ dùng để loại trừ khi điểm Wells không ở mức nguy cơ cao.
  - **Bệnh não gan:** Phân độ bằng tiêu chuẩn lâm sàng **West Haven** (`NH3` bình thường chỉ dùng làm bằng chứng phản biện theo AASLD, không dùng nồng độ `NH3` để chấm độ nặng).
  - **Đái tháo đường:** Cân nhắc Insulin sớm khi có biểu hiện dị hóa rõ hoặc `HbA1c > 10%` / đường huyết `>= 16.7 mmol/L` (ADA 2024).

#### Nhịp 2 — Đối chiếu MAR với Đáp ứng Cơ thể & Rà soát Ngược Chẩn đoán (Mốc 48–72 giờ)
- So sánh cữ thuốc thực tiêm trên MAR với biến thiên xét nghiệm/triệu chứng (kèm chốt trực giao chống bỏ sót bệnh lý thật).
- Kiểm tra đáp ứng điều trị (hạ sốt, `SpO2/FiO2`, nhịp thở, CRP/WBC) để đề xuất xuống thang **IV-to-PO** (dựa trên ổn định lâm sàng làm chính, CRP/PCT hỗ trợ) hoặc gắn cờ nhắc Bác sĩ rà soát lại chẩn đoán ban đầu nếu sau 48–72 giờ không cải thiện.

---

## 4. Kiến trúc Hệ thống 6 Mặt phẳng: Tách Cứng Production Core vs. R&D Lab

Kiến trúc CarePulse tách rạch ròi **Lõi Sản phẩm Đi viện 6 Mặt phẳng** (chắc chắn, dưới 200 ms ở Làn 1, không chứa mô hình ML chưa hiệu chuẩn trong đường thực thi chính) và **Nhánh R&D Lab** (tắt mặc định ở Pilot qua cờ [`enable_experimental_rd = False`](../core/infrastructure/governance/kill_switch.py#L43), chỉ bật qua Feature Flag sau khi đo kiểm):

```mermaid
flowchart TB
    HIS["HIS / LIS / PACS / MAR (System of Record - Luu ben 10-20 nam)\nAdapter chi-doc: 3-View Staging · HL7 v2 · FHIR R4 · XML 130 · V-LLM OCR"]

    subgraph PROD ["KIEN TRUC SAN PHAM DI VIEN (PRODUCTION CORE - 6 MAT PHANG)"]
        direction TB
        P1["1. DATA PLANE (core/domain/ + HIS Adapter)\nQuy doi 100% SI · Encounter phang · DerivedTimeline (Bi-temporal, as_of, supersedes_fact_id, Tier A/B/C)\n4 Co Doc tu HIS (Baseline Cr, MDRO, Verified ADR, Comorbidity Tail) · EvaluatedFact · Nen 3 tang"]

        P2["2. KNOWLEDGE PLANE (knowledge/ 1.54 MB + compiled_kb/ SHA-256)\nKG NetworkX (2.092 nodes / 4.884 edges, 0 pickle) · 9+1 He co quan · LOINC SI\n255/255 thuoc QD 5948 · DDInter (320.574 cap) · 74.260 ma ICD-10 · BHYT TT 37/2024"]

        P3["3. DETERMINISTIC REASONING PLANE (core/clinical_domains/ - 0% LLM - duoi 200 ms)\nGiao diem Chan doan 4 Lop · WISCA · Order-Diff / IV-to-PO · 10 Panel CLS Interpreters\nSan An toan 6 Lop Toan vien (3 bac Zero-Cliff) · PrerequisiteOrderChecker · MAR 24h & TT 32"]

        P4["4. EVIDENCE PLANE (1 Hop dong EvidenceBundle Duy nhat)\nHop nhat kenh TABLE / KG / TEXT (5.091 gold chunks Qdrant ONNX Hybrid) / RULE\nPatient-Conditioned GraphRAG (CompositeHybridRetriever, Subgraph tia <= 25 canh) · Co retrieval_mode that"]

        P5["5. GUARDED LLM PLANE (Lan 2 Bat dong bo - Timeout 4s -> Fallback Code duoi 50 ms)\nZero-PHI Airlock (Medical Whitelist) -> ClaimPlan -> LLM noi FACT-ID -> Verifier V0-V6"]

        P6["6. HUMAN & GOVERNANCE PLANE (UX 1-3-1 Artifact-First)\nBac si: 2 cot (7/12 HIS | 5/12 AI), 5 Block CLS, 2-3 PA · Ky = OFFICIAL ngay · Selective 409\nDieu duong: 2 luong (Theo doi + MAR 24h) · Duoc si: Hang doi 3 ngoai le · Copilot phu (/api/v1/chat)\n8 Mau in phap ly (o [___] + audit_sha256 that) · EventStore bat bien · ThinAIStore TTL 48h · Kill Switch"]

        P1 --> P2 --> P3 --> P4 --> P5 --> P6
        P4 -->|"Hien thi tuc thi, khong cho LLM"| P6
    end

    subgraph RD ["NHANH R&D LAB (EXPERIMENTAL - TAT MAC DINH O PILOT VIA enable_experimental_rd=False)"]
        R1["Mui nhon 1: Giai nhieu Thuoc-Lab (DoubleFaultGuard truc giao) & Boc tran Che khuat (Unmasking)\nMui nhon 2: MAR-Intervention Decay + Hierarchical Mondrian Conformal (gop nhom n<30) + EVI\nMui nhon 3: Counterfactual-Stable ClaimPlan & Hoi chan Cau truc KG\nMui nhon 4: Radar Suy sup Som Tang cuong Tin hieu Dieu duong (LightGBM + Foley + RiskSignature)"]
    end

    HIS --> P1
    P1 -.->|"Doc chi-doc / Replay ngoai tuyen"| R1
    R1 -.->|"Chi xuat the thu nghiem TIER_C khi bat Feature Flag"| P4
```

### 4.1. Phân định Rạch ròi Kiến trúc Lai *Neuro-Symbolic* (KG Engine vs. GraphRAG)

| Lớp trong CarePulse | Cơ chế Vận hành | Lý do Bắt buộc Tách Cứng |
|---|---|---|
| **Làn 1 — Chẩn đoán nền, Sàn An toàn 6 lớp, MAR 24h, Bản in** | **100% Knowledge Graph Rules Engine** (Tất định, `0% LLM`) | Tính điểm, chặn QĐ 5948, chỉnh liều thận, tương kỵ Y-site và xuất phiếu pháp lý buộc phải chính xác tuyệt đối, lặp lại như nhau và chạy dưới `200 ms`. |
| **Làn 2 — Giải trình đa cơ quan & Ngăn Tra cứu phụ (`/api/v1/chat`)** | **Patient-Conditioned GraphRAG** (`CompositeHybridRetriever`: Anomaly-Pruned Subgraph `<= 25` cạnh ưu tiên + Qdrant `TEXT` → `EvidenceBundle` → `ClaimPlan` → `Verifier`) | Khi trả lời câu hỏi phức hợp nhiều chặng giữa Bệnh – Thuốc – Lab – NANDA, Vector RAG thuần dễ đứt mạch, còn mảnh đồ thị đã tỉa theo bất thường của bệnh nhân nối đủ quan hệ kèm trích dẫn `source_id` nguyên văn. |

### 4.2. Quy ước Sạch 5 Tầng Mã Nguồn & CI AST (`39` Contract Tests)

| Tầng | Vị trí Thư mục | Trách nhiệm & Ranh giới Cấm |
|---|---|---|
| **Tầng 1 — Presentation & API** | [`frontend/src/`](../frontend/src/), [`backend/app/presentation/`](../backend/app/presentation/) | Phân tách 3 nhóm router trong [`routers/__init__.py`](../backend/app/presentation/api_v1/routers/__init__.py): **Product Core** (`ward`, `pharmacist/exceptions`, `care-plans`, `safety`, `events`, `system/architecture`), **Secondary Copilot Drawer** (`chat`, `nurse`, `pharmacist`), **Headless Engines** (`encounters`, `workflow`, `kg`, `nlp`). Không chứa logic y khoa; Idempotency nằm trong `ThinAIStore`. |
| **Tầng 2 — Orchestration** | [`core/agents/`](../core/agents/) | `WardCoordinator`, `ClinicalOrchestrator`, `ClinicalTurnEngine`, `UnifiedChatOrchestrator`, `ClaimPlanBuilder`, `CLSBlockRegistry` (`CLSBlockSummary` / `UnifiedParaclinicalDTO`). Điểm kết nối duy nhất giữa 3 phân hệ. |
| **Tầng 3 — Clinical Domains** | [`core/clinical_domains/`](../core/clinical_domains/) | `doctor/`, `pharmacy/`, `nursing/`, `scoring/`. **Cấm tuyệt đối import ngang** giữa 3 chuyên khoa (khóa bởi CI AST). |
| **Tầng 4 — Pure Domain Core** | [`core/domain/`](../core/domain/) | `Encounter`, `DerivedTimeline`, `EvidenceBundle`, `DomainEvent`, `GateStatus`, `LOINCCanonicalResolver`, `ports.py` (`CompositeHybridRetriever`). `0` phụ thuộc framework/DB, **không chứa DTO trình diễn giao diện**. |
| **Tầng 5 — Infrastructure & Knowledge** | [`core/infrastructure/`](../core/infrastructure/), [`knowledge/`](../knowledge/), [`data/compiled_kb/`](../data/compiled_kb/), [`datasets/`](../datasets/) | `ClinicalKnowledgeGraphService`, `DrugNormalizer`, `UnifiedQdrantStore`, `ZeroPHIAirlock`, `MultiStagePostLLMVerifier`, `EventStore`, `ThinAIStore`, `KillSwitchManager`. `0` file `.pkl`, `0` FAISS trong luồng chuẩn, `datasets/` tách ly hoàn toàn cho benchmark ngoại tuyến. |

---

## 5. Phủ Mọi Chuyên khoa: Độ phủ 3 Bậc, Sàn An toàn 6 Lớp & Tổ chức 2 Trục

### 5.1. Độ phủ 3 Bậc Không Rơi Vực (*Zero-Cliff*)

1. **Bậc 1 (`GOLD_PATHWAY`):** Bệnh trọng tâm có Gold Disease Card đã duyệt (trong [`knowledge/doctor/disease_cards/`](../knowledge/doctor/disease_cards/) → lộ trình ~30 thẻ phủ ~75% ca nặng) — chạy đầy đủ Chẩn đoán 4 thành phần, Pro/Con, WISCA, 2–3 phương án phác đồ, IV-to-PO.
2. **Bậc 2 (`SPECIALTY_GUIDED`):** 7 Specialty Packs ([`knowledge/specialty_packs/`](../knowledge/specialty_packs/): Nội, Tim mạch, Ngoại quanh mổ, ICU, Lão, Sản, Nhi) + lộ trình theo biểu hiện vào viện + Qdrant BYT trích nguồn nguyên văn.
3. **Bậc 3 (`OPEN_WORLD_GUARDED`):** Khoa ngách / bệnh hiếm ngoài danh mục — **Fail-Closed không tự sinh đơn thuốc**, nhưng vẫn bật **100% Sàn An toàn 6 Lớp** ngay khi Bác sĩ nhập đơn.

### 5.2. Sàn An toàn 6 Lớp Toàn viện (100% Tất định cho cả 3 bậc)

1. **Tương tác thuốc (DDI) & Đa thuốc:** `255/255` hoạt chất QĐ 5948/QĐ-BYT (`633` cặp cấm) + DDInter 2.0 (`320.574` cặp, nâng bậc theo QTc, INR, AKI, K+/Mg2+), *Triple Whammy*, tổng tải xuất huyết, ACB Score, *Bug–Drug Mismatch* (kháng sinh đồ AST).
2. **Dị ứng & Phản ứng chéo:** Theo chuỗi bên **R1** và cơ chế phản ứng (IgE tức thì vs. SJS/TEN, DRESS → chuyển Dị ứng–Miễn dịch), không gom cứng theo thế hệ Cephalosporin.
3. **Thận, AKI & Gan:** CKD-EPI eGFR & Cockcroft-Gault (không tự tính eGFR cho thai phụ); **AKI Guard KDIGO 3 nhánh** (giữ 100% liều nạp đầu kháng sinh trong sốc + AKI, đề xuất tạm ngưng nhóm SADMANS); **Hepatic Guard** (khóa trần Paracetamol tối đa `2 g/ngày`, chặn NSAID khi suy gan/xơ gan).
4. **Tương kỵ IV (`Y-Site`) phân tách theo tuổi:** Ceftriaxone + dịch chứa Canxi **chặn cứng ở trẻ sơ sinh** (`<= 28 ngày`), còn ở người lớn nhắc không pha/truyền đồng thời qua cùng dây (cho phép truyền nối tiếp sau khi xả sạch dây bằng `NaCl 0.9%`).
5. **Đối tượng Đặc biệt & Chống LASA:** Thai kỳ/cho con bú theo mục 8.1–8.3 nhãn thuốc (FDA PLLR, bỏ thang A–X) + LactMed (`410` chuyên khảo); Nhi theo `mg/kg` hoặc BSA có trần `max_adult_dose`; Lão khoa theo Beers / STOPP-START; [`DrugNormalizer`](../core/infrastructure/kg/drug_normalizer.py) **cấm tuyệt đối fuzzy matching tự động** chống nhầm thuốc LASA.
6. **BHYT & Nội khoa Quanh phẫu thuật:** Cập nhật TT 20/2022/TT-BYT sửa đổi bởi TT 37/2024/TT-BYT (bỏ phân hạng bệnh viện từ `01/01/2025` `[XÁC NHẬN]`). Quanh mổ hỗ trợ bảng thuốc dừng/giữ (`SGLT2i` dừng 3–4 ngày, `GLP-1`), `PK Tail` và **5 phác đồ đảo ngược chống đông chuẩn dược lý** (*Warfarin*: Vit K1 + 4F-PCC; *UFH/LMWH*: Protamine; *Dabigatran*: Idarucizumab; *Factor Xa*: Andexanet alfa/4F-PCC; *DAPT*: hội chẩn MDT, cảnh báo không dùng antidote DOAC và tiểu cầu kém hiệu quả với Ticagrelor `[XÁC NHẬN]`).

### 5.3. Tổ chức Dữ liệu 2 Trục: `9+1` Hệ Cơ quan × `5` Block CLS (100% LOINC SI)

- **Trục Lâm sàng (`9+1` Hệ Cơ quan — đặt gọn trong bộ lọc dropdown):**
  *(1)* Tim mạch · *(2)* Hô hấp · *(3)* Tiêu hóa–Gan mật *(tách đúng Xơ gan `K74.6` vs. XHTH trên `K92.2`)* · *(4)* Thận–Tiết niệu · *(5)* Thần kinh · *(6)* Nội tiết–Chuyển hóa · *(7)* Huyết học–Miễn dịch–CXK · *(8)* Nhiễm trùng–Truyền nhiễm · *(9)* Sản–Sơ sinh · *(10)* Ngoại chấn thương–Ung bướu–Khác *(nhóm dự phòng chống lọt ca `S00–T98`, `C00–D48`)*. Mỗi ca có 1 hệ chính + các tag hệ phối hợp.
- **Trục Cận lâm sàng (`5` Block chuyên biệt — chỉ bung Block có kết quả/bất thường):**
  1. **Block 1 — Xét nghiệm LIS:** Gom theo nhóm sinh lý, nhúng thẳng kết luận của 10 Bộ Diễn giải Panel lên đầu từng nhóm con để không lặp thông tin; gắn nhãn `FRESH` / `STALE_BY_AGE` / `STALE_BY_INTERVENTION` và nhiễu thuốc (`ALTERS_LAB`).
  2. **Block 2 — Vi sinh & Kháng sinh đồ:** Bệnh phẩm, bảng `S/I/R + MIC`, cờ đa kháng, *Bug–Drug Mismatch*, **WISCA**:

$$\text{WISCA}(R) = \sum_{i=1}^{M} P(\text{Tác nhân}_i)\times P(\text{Nhạy cảm với } R \mid \text{Tác nhân}_i)$$

  3. **Block 3 — Chẩn đoán Hình ảnh (`X-quang/Siêu âm/CT/MRI`):** Gắn rõ badge `TIER_A` (Bác sĩ/PACS) vs. `TIER_C` (AI Vision chờ duyệt).
  4. **Block 4 — Thăm dò Chức năng & Nội soi:** ECG (`QTc`, nhịp, ST), Hô hấp ký, Nội soi tiêu hóa.
  5. **Block 5 — Theo dõi Giường & Tiền điều kiện (`PrerequisiteOrderChecker`):** Sonde Foley, đường huyết mao mạch, test nhanh; nhắc mềm cấy máu trước kháng sinh (`< 45 phút`, không khóa nút); khóa Metformin/nguy cơ CIN trước CT cản quang; kiểm `INR/PLT` trước thủ thuật xâm lấn. *(VIP score đường truyền tắt mặc định cho tới khi viện cấu hình thay phiếu giấy).*

---

## 6. Trải nghiệm UX/UI Artifact-First, Chống Ký Máy Móc & 8 Biểu mẫu Pháp lý

- **Zero-Chatbot & 0% Thuật ngữ Kỹ thuật:** Không dùng danh sách *"Cuộc trò chuyện gần đây"*, nút *"Hỏi mới"* hay linh vật trang trí trên màn hình chính; sử dụng chuyển ca nhanh theo danh sách giường (`Ward Bed Rail`) và Sticky Patient Safety Banner. Trên giao diện người dùng cuối, thay thế mã kỹ thuật (`GATE_3/4/5/6`, `FAIL-CLOSED`, `Negative Retrieval`, `Structured Override`, `TurnEngine Tk`) bằng tiếng Việt lâm sàng chuẩn Bộ Y tế. Các công cụ quản trị/giả lập gom vào menu ⚙️ *Hệ thống*.
- **Quy tắc Chống Nhiễu 3 Tầng & Mật độ `1–3–1`:**
  - *Tầng 1 (Quét 3 giây):* 1 dòng trạng thái ca + Thanh Độ phủ 3 Đèn (`CoverageBar`) + tối đa 3 mục chú ý xếp theo nguy cơ + 1 hành động chính. Ẩn chỉ số bình thường (bấm mở khi cần); dùng font số `tabular-nums`.
  - *Tầng 2 (Hành động 15 giây):* Cảnh báo không nguy kịch gom theo cơ chế, hiện tối đa 3 thẻ trực tiếp; cấm thuật toán tự hạ bậc cảnh báo.
  - *Tầng 3 (Kiểm chứng 1 chạm):* Click trực tiếp vào số liệu/thuốc mở Popover xem bản ghi gốc & số trang BYT.
- **Hai Không gian Vuông góc Nhau + Ngăn Tra cứu Phụ:**
  - **Bác sĩ:** Bố cục 2 cột tách bạch nguồn pháp lý (`7/12` Sự thật HIS | `5/12` AI Nhận xét & Phương án); áp dụng 1 chạm phác đồ vào y lệnh nháp; **không dùng nút ký hàng loạt vô điều kiện** để phòng chống ký máy móc (*Automation Bias*), kết hợp tô đậm thay đổi, ghi nhận thời gian xem trước khi ký (`dwell_time_ms`) và kiểm thử cấy lỗi định kỳ.
  - **Điều dưỡng:** Mở thẳng 2 luồng tách rõ (*Nhập nhanh Sinh hiệu/Foley tại giường* + *Lịch MAR 24 giờ theo khung giờ* với nhãn `NEW` / `DOSE_CHANGED` / `STOPPED` / `AUTO_HOLD`, nút cảm ứng tối thiểu `44px`; kiểm tra chéo High-Alert & Sổ thiết bị giường tắt mặc định cho tới khi viện cấu hình) + Sub-tab NANDA/SOP + Sub-tab Phiếu Chăm sóc TT 32/2023/TT-BYT (Mẫu 37/BV2 – 38/BV2).
  - **Ngăn Tra cứu phụ (`SlideDrawer`):** Đóng mặc định; cả 3 vai gọi thống nhất 1 endpoint `POST /api/v1/chat` đi qua `CompositeHybridRetriever` (*Patient-Conditioned GraphRAG* với Subgraph tỉa `<= 25` cạnh ưu tiên → `EvidenceBundle` → `ClaimPlan` → `Verifier`).
- **8 Biểu mẫu In/PDF & HL7 FHIR R4:** *(1)* Phiếu CLS · *(2)* Đơn ngoại trú TT 52/2017 · *(3)* Tờ điều trị nội trú · *(4)* Bảng MAR · *(5)* Phiếu Chăm sóc TT 32/2023 · *(6)* Phiếu SBAR kèm `PK Tail` · *(7)* Tổng kết Mẫu 01/BV-BYT · *(8)* Tờ dặn dò 4 buổi A4/A5 + QR. Tuân thủ **3 quy tắc khóa cứng**:
  1. 100% xuất từ dữ liệu cấu trúc đã xác nhận, cấm in văn bản thô từ LLM.
  2. Thông số chưa đo thật bắt buộc in thành ô trống **`[___]`**.
  3. Chân trang gắn phiên bản y lệnh, thời điểm xuất, mã `audit_sha256` thật khớp `ThinAIStore` và ghi rõ trách nhiệm pháp lý thuộc về chữ ký người hành nghề.

---

## 7. Bốn Mũi nhọn R&D Đột phá & Khung Kiểm chứng Học thuật (DECIDE-AI)

Nhánh R&D Lab tập trung giải quyết trực diện các khoảng trống của AI y khoa hiện đại (MAI-DxO, AMIE, MedAction, Chong et al., Rao et al.) dưới dạng module độc lập tắt mặc định ở Pilot:

1. **Giải nhiễu Thuốc–Lab có Chốt Trực Giao (`DoubleFaultGuard`) & Bóc trần Che Khuất (`Unmasking`):** Đối chiếu MAR với ma trận `Drug -[ALTERS_LAB]-> LabTest` (từ `21` cạnh hiện hữu mở rộng `80–120` cặp). Chỉ gắn nhãn `PROBABLE_DRUG_EFFECT` khi có bằng chứng trực giao âm tính (ví dụ Corticoid + WBC tăng phải có PCT & Lactate bình thường — nếu thiếu sẽ đề xuất đặt xét nghiệm trực giao đó, không tự xóa cảnh báo nhiễm khuẩn); đồng thời hiệu chỉnh ngược ngưỡng khi thuốc che triệu chứng (Beta-blocker che mạch nhanh khi sốc, SGLT2i che toan ceton đường huyết bình thường).
2. **Suy giảm Theo Can thiệp MAR & Quyền Im lặng Conformal Có Bảo chứng:** Kết hợp `τ(x_i | t, E_MAR)` với *Hierarchical Mondrian Conformal Prediction* (phân tầng theo hội chứng/độ nặng, gộp về tầng cha khi cỡ mẫu nhóm `n < 30`) đảm bảo mức phủ `1 - α`; khi tập chẩn đoán quá rộng do dữ liệu cũ/thiếu, Làn 2 tự động `ABSTAIN` (không chạm Làn 1) và gợi ý xét nghiệm tối ưu theo *Giá trị Thông tin Kỳ vọng (EVI)*.
3. **Tổng hợp Văn bản Bảo toàn Nhân quả (`ClaimPlan` + `Verifier V0–V6` + Hội chẩn Cấu trúc):** Đảm bảo *20-Run Claim Invariance*, `0%` ảo giác số/liều và *Counterfactual Flip Accuracy* khi dữ kiện đảo chiều; `CrossSpecialtyOrchestrator` hợp nhất bằng cấu trúc `KG + CONFLICT_RESOLUTION + ClaimPlan` (cấm LLM tranh luận tự do).
4. **Radar Suy sụp Sớm Tăng cường Tín hiệu Điều dưỡng:** Kết hợp `LightGBMEarlyWarning` trên CPU với chuỗi vận tốc đa biến (`RiskSignature`) và tín hiệu giường bệnh (Foley, `DoseHeld`, nhịp đo sinh hiệu) để tăng *Lead Time* trong giới hạn *Alert Budget*.

**Khung kiểm chứng học thuật (cần chấp thuận Hội đồng Đạo đức IRB/IEC & tuân thủ DECIDE-AI / STROBE / TRIPOD+AI):**
1. *Offline Ablation* trên MIMIC-IV Demo + DDXPlus trong `evals/rd_lab/`.
2. *Pha 1 Hồi cứu câm* trên 200–500 hồ sơ ẩn danh XML 130 đo tỷ lệ phát hiện pADE.
3. *Pha 2 Multi-Reader Vignette Study* (12–20 BS/DS/ĐD chấm mù có cấy lỗi bản nháp đo *Automation Bias*, *Confirmation Bias*, Cohen's/Fleiss' `κ`, NASA-TLX, Time-Motion).
4. *Pha 3 Chạy bóng Tiến cứu (Silent Shadow Trial)* 4–8 tuần.

---

## 8. Tích hợp HIS Chỉ-Đọc, Hạ tầng Scale 50 → 8.000 Giường & Pháp lý Việt Nam

- **Tích hợp HIS chỉ-đọc:** Hợp đồng **3-View Staging** (`v_cp_encounter_context`, `v_cp_lab_results`, `v_cp_imaging_orders`) + `mapping_rules.yaml` theo từng bệnh viện + HL7 v2 / HL7 FHIR R4; XML 130/4750 cho hồi cứu/BHYT; V-LLM OCR cho phiếu giấy tuyến dưới.
- **Bảo mật NĐ 13/2023/NĐ-CP:** Màn hình LAN giữ họ tên thật để bảo đảm quy tắc *Đúng người bệnh*; **Zero-PHI Airlock** (lọc Tên, SĐT, CCCD, Email, thẻ BHYT 15 ký tự + `MEDICAL_EPONYMS_WHITELIST`) chốt cứng tại đúng 2 cửa ra: cửa gọi LLM và cửa ghi Audit Log (`EventStore` append-only chặn `UPDATE/DELETE`).
- **Kiến trúc Scale không đổi code lõi (4 container: `Web`, `API`, `DB`, `Qdrant Server`):**
  - KG bất biến dùng chung `O(1)` RAM (`~40 MB`); xử lý tăng dần theo sự kiện chỉ tính lại đúng 1 `encounter_id` bằng code (`< 200 ms` `[MỤC TIÊU]`, không gọi LLM) để giờ cao điểm `07:30` sáng trăm bác sĩ mở cùng lúc vẫn tải tức thì.
  - *Pilot (50–300 giường):* 1 VM CPU (`8 vCPU`, `16 GB RAM`), SQLite WAL, Qdrant Server.
  - *Toàn viện / Chuỗi BV (800–8.000 giường):* PostgreSQL 16 + PgBouncer + cụm FastAPI stateless workers sau Load Balancer + Qdrant Server riêng (+ 1 GPU `16–24 GB` VRAM chạy vLLM nếu yêu cầu 100% Air-Gapped).
- **Khung Pháp lý Việt Nam:** Luật KCB 2023 · NĐ 13/2023/NĐ-CP · NĐ 131/2020/NĐ-CP `[XÁC NHẬN]` · QĐ 5948, QĐ 2147 `[XÁC NHẬN]`, QĐ 5631/QĐ-BYT · TT 20/2022 & TT 37/2024/TT-BYT · TT 52/2017 · TT 23/2011 · TT 31/2021 · TT 32/2023 `[XÁC NHẬN khớp mẫu EMR]` · TT 33/2025 (lưu trữ 10–20 năm thuộc HIS `[XÁC NHẬN]`). *(Bản quyền tri thức: loại bỏ hoàn toàn NICE và StatPearls khỏi pipeline AI).*

---

## 9. Trạng thái Codebase Trung thực & Lộ trình Khóa Sổ v1.0

| Trụ cột | Đã kiểm chứng thật `[ĐÃ ĐO]` | Lượt vá chốt hạ còn lại *(Trước Feature Freeze)* | Kiểm chứng Thực địa `[MỤC TIÊU]` |
|---|---|---|---|
| **Lõi Tất định, Kiến trúc & Dữ liệu** | • **`681` pytest PASS**, `39` test hợp đồng AST trong `test_architecture_contracts.py`; `npm run build` `0` lỗi TS.<br>• **KG `2.092` nodes / `4.884` edges** (`0` pickle); `knowledge/` = **`1.576 KB`** (`< 2 MB`).<br>• **`255/255` thuốc QĐ 5948** (`compiled_kb/` SHA-256) · **`320.574` cặp DDInter** · **`74.260` mã WHO ICD-10** · `21` cạnh `ALTERS_LAB`.<br>• Chế độ `two_lane` mặc định; `IdempotencyStore` dùng `ThinAIStore`; `enable_experimental_rd=False` (tắt R&D mặc định ở Pilot); `CLSBlockSummary` / `UnifiedParaclinicalDTO` đã rút khỏi `core/domain/paraclinical.py`; phân hoạch Backend 3 lớp qua `GET /api/v1/system/architecture`. | • Vá `_compute_lab_freshness` trong [`timeline.py`](../core/domain/timeline.py#L67-L105) (chặn `mar_dt <= query_time`, nhận `status == "GIVEN"`, bọc `EvaluatedFact`), thêm `is_delta_significant` vào nén ngày.<br>• Chốt 100% ngưỡng SI lâm sàng trong `panels.py` / `panels_extended.py` (`NH3` West Haven/AASLD, `INR` 2 nhánh, `ADA 2024` `16.7 mmol/L`, `D-dimer` FEU/DDU + Wells, tách `K74.6` vs `K92.2`).<br>• Rút hẳn module Điều phối chung khỏi `nursing/ward/service.py` để khớp sạch `Contract 22`. | • Thử tải thật `800` & `8.000` bệnh nhân trên PostgreSQL + PgBouncer.<br>• Chạy bóng hồi cứu (200–500 ca XML 130) & đo HIS Read-Only 3-View Adapter (`< 500 ms`). |
| **GraphRAG, UX & R&D** | • **`5.091` gold chunks** (`318` BS + `3.126` Dược + `1.647` ĐD) trong [`qdrant_store.py`](../core/infrastructure/vector/qdrant_store.py), đã chuẩn hóa alias `pharmacist`/`pharmacy` và nối `retrieval_mode` thật (`DEGRADED` không bị che).<br>• Đã nối ống **`CompositeHybridRetriever`** (Anomaly-Pruned Subgraph `<= 25` cạnh + Qdrant `TEXT` → `EvidenceBundle` → `ClaimPlan` → `Verifier V0–V6`) cho cả 3 vai trên `POST /api/v1/chat`.<br>• Đã gỡ nút ký hàng loạt `confirm-all-safe` khỏi [`Orders.tsx`](../frontend/src/ward/Orders.tsx) và ẩn thẻ R&D chưa hiệu chuẩn khỏi [`Overview.tsx`](../frontend/src/ward/Overview.tsx) khi Pilot. | • Hoàn thiện UX *Zero-Chatbot / Zero-Tech-Jargon*: bỏ `vit.svg`, chuyển chọn ca nhanh sang `Ward Bed Rail` thu gọn được, xóa hẳn mã kỹ thuật `GATE_*` khỏi chuỗi hiển thị từ `task_scheduler.py` / `ward/service.py`.<br>• Chuẩn bị bộ chạy Ablation độc lập trong `evals/rd_lab/` trên MIMIC-IV Demo + DDXPlus cho 4 mũi nhọn R&D trước khi bật `enable_experimental_rd`. | • Chạy Ablation trong `evals/rd_lab/` và xuất báo cáo định lượng.<br>• Thẩm định 60 phút với Bác sĩ, Điều dưỡng, Dược sĩ, Pháp chế trên 3 ca chuẩn & xin duyệt IRB/IEC theo chuẩn `DECIDE-AI`. |

