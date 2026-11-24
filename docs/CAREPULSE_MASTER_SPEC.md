# CAREPULSE — ĐẶC TẢ TỔNG THỂ SẢN PHẨM, KIẾN TRÚC OOP & PHÂN BỔ CẬN LÂM SÀNG (MASTER SPECIFICATION v1.0)

> **Định vị cốt lõi:** CarePulse là **Hệ thống Lớp phủ Trí tuệ Lâm sàng Không Điểm Nghẽn (Zero-Bottleneck Clinical System of Intelligence — Sidecar Overlay)** chạy song song bên cạnh HIS / LIS / RIS / PACS / Kho Dược sẵn có của bệnh viện. Sản phẩm vận hành theo mô hình **Artifact-First (Soạn sẵn Phiếu chuyên môn — Không bắt gõ Chat)**, lấy **Trạng thái Bệnh nhân (Patient State)** và **Vòng đời Sự kiện Cận lâm sàng Khép kín (Closed-Loop Paraclinical Lifecycle)** làm trục neo, tổ chức xoay quanh cặp cộng sự số cốt lõi **Trợ lý Bác sĩ AI $\leftrightarrow$ Trợ lý Điều dưỡng AI**, được bảo vệ ngầm bởi **Tác nhân An toàn Dược lý Tất định**.
>
> **Quy ước độ tin cậy trong tài liệu:**
> - `[ĐÃ ĐO]`: Đã kiểm chứng trực tiếp trên mã nguồn tại commit `dc46464` (branch `research`).
> - `[MỤC TIÊU]`: Chỉ tiêu thiết kế / kiến trúc v1.0 cần đo bằng thực nghiệm hoặc thử tải.
> - `[XÁC NHẬN]`: Nội dung chuyên môn / quy trình cần Bác sĩ, Dược sĩ, Điều dưỡng hoặc Pháp chế bệnh viện thẩm định trước khi vận hành trên người bệnh thật.

---

## MỤC LỤC

1. [Tầm nhìn, Định vị, 10 Nguyên tắc Bất biến & Ranh giới Trách nhiệm](#1-tầm-nhìn-định-vị-10-nguyên-tắc-bất-biến--ranh-giới-trách-nhiệm)
2. [Mô hình Vận hành Toàn Bệnh viện "Cấm Nghẽn" (Zero-Bottleneck 2-Lane Model)](#2-mô-hình-vận-hành-toàn-bệnh-viện-cấm-nghẽn-zero-bottleneck-2-lane-model)
3. [Trải nghiệm Người dùng (UX Chống Nhiễu 3 Tầng) & Bộ Phiếu Dựng Sẵn](#3-trải-nghiệm-người-dùng-ux-chống-nhiễu-3-tầng--bộ-phiếu-dựng-sẵn)
4. [Kiến trúc Cận Lâm Sàng Khép Kín & Phân Bổ Đa Chiều 5 Đích](#4-kiến-trúc-cận-lâm-sàng-khép-kín--phân-bổ-đa-chiều-5-đích)
5. [Đường ống AI Đa Chuyên Khoa (6 Chặng — 3 Bậc Không Rơi Vực)](#5-đường-ống-ai-đa-chuyên-khoa-6-chặng--3-bậc-không-rơi-vực)
6. [Lưới An toàn 6 Lớp, WISCA & Quản trị Cảnh báo (100% Tất định)](#6-lưới-an-toàn-6-lớp-wisca--quản-trị-cảnh-báo-100-tất-định)
7. [Thiết kế OOP System Design & Phân Hoạch 4 Trụ Cột Clean/Hexagonal Architecture](#7-thiết-kế-oop-system-design--phân-hoạch-4-trụ-cột-cleanhexagonal-architecture)
8. [Kiến trúc Dữ liệu (DATA), Tri thức (KG), RAG, Tích hợp HIS & Scale 800–8.000 BN](#8-kiến-trúc-dữ-liệu-data-tri-thức-kg-rag-tích-hợp-his--scale-8008000-bn)
9. [Tuân thủ Pháp lý Việt Nam & Bảo mật Zero-PHI](#9-tuân-thủ-pháp-lý-việt-nam--bảo-mật-zero-phi)
10. [Kiểm toán Hiện trạng Trung thực (`dc46464` vs v1.0) & Lộ trình Triển khai](#10-kiểm-toán-hiện-trạng-trung-thực-dc46464-vs-v10--lộ-trình-triển-khai)
11. [Kiến trúc Mở rộng Đa Chuyên Khoa (Luồng Khám Nhập Chữ) & Tổ Hợp Bác Sĩ – Điều Dưỡng](#11-kiến-trúc-mở-rộng-đa-chuyên-khoa-luồng-khám-nhập-chữ--tổ-hợp-bác-sĩ--điều-dưỡng)

---

## 1. Tầm nhìn, Định vị, 10 Nguyên tắc Bất biến & Ranh giới Trách nhiệm

### 1.1. Bản chất khác biệt: Không phải HIS mới, không phải Chatbot RAG

1. **Lớp phủ Không xâm lấn (Sidecar & Zero-Copy):**
   - HIS/EMR của bệnh viện giữ 100% quyền **System of Record** (lưu bệnh án pháp lý 10–20 năm, chữ ký số, kho dược, viện phí, thanh toán BHYT).
   - CarePulse chạy trong mạng nội bộ bệnh viện (LAN), không migrate cơ sở dữ liệu, không bắt nhân viên y tế nhập liệu hai lần. Nếu tắt CarePulse, bệnh viện vẫn vận hành bình thường 100% (**Fail-Open về vận hành**).
2. **Trí tuệ Neo theo Trạng thái Bệnh nhân (Patient-Anchored Intelligence):**
   - Chatbot RAG thông thường chỉ trả lời câu hỏi văn bản rời rạc.
   - CarePulse tính giao điểm giữa **Đồ thị Tri thức Y khoa bất biến (KG)** và **Hồ sơ Sinh lý – Diễn tiến động của từng người bệnh ($T_0 \to T_1 \to T_k$)** để chủ động phân bổ cảnh báo, phương án phác đồ, lịch lấy mẫu CLS và lịch thực hiện thuốc tại giường đúng thời điểm.
3. **Artifact-First: Soạn sẵn Phiếu $\to$ Tinh chỉnh 5–15 giây $\to$ Ký số / Xuất Bản in:**
   - Vừa mở hồ sơ ca bệnh, toàn bộ phiếu chuyên môn (Đánh giá nhập viện, Gói CLS 3 lý do, 2–3 Phương án y lệnh, Lịch MAR 24h, SBAR chuyển khoa, Phiếu chăm sóc, Tổng kết ra viện, Tờ dặn dò 4 buổi) đã dựng sẵn 80–90%.
   - Ngăn Chatbot chỉ là cửa phụ chỉ-đọc, đóng mặc định ở cạnh phải.
4. **Ranh giới Tuyệt đối giữa Code Tất định và Lớp AI (LLM):**
   - **100% Code Tất định (0% LLM):** Toàn bộ tính toán thang điểm lâm sàng, thanh thải thận, AKI Guard KDIGO 3 nhánh, Hepatic Guard, quét tương tác đa thuốc DDI, lọc chống chỉ định/thai kỳ/dị ứng chuỗi R1, xác suất bao phủ kháng sinh WISCA, phân xử xung đột liên chuyên khoa, phân bổ kết quả CLS đi 5 đích, kiểm tra xuống thang IV-to-PO, rã lịch MAR 24h, tương kỵ Y-Site và điền dữ liệu cấu trúc lên biểu mẫu pháp lý.
   - **Lớp AI Có kiểm soát (`ClaimPlan` + LLM + `Verifier V0–V4`, chạy bất đồng bộ ở Làn 2):** Tuyệt đối không tính toán và không tự chọn liều. Chỉ thực hiện đúng 4 việc:
     1. Diễn giải ưu/nhược điểm (Trade-offs) giữa 2–3 phương án đã được Code xác nhận an toàn.
     2. Tổng hợp diễn biến đa cơ quan & mở rộng góc nhìn chẩn đoán ở Bậc 0 (gắn nhãn rõ chưa kiểm chứng).
     3. OCR phiếu xét nghiệm/ECG giấy từ tuyến dưới chuyển lên (gắn nhãn `TIER_C` chờ người xác nhận).
     4. Dịch đơn thuốc xuất viện sang ngôn ngữ đời thường cho người bệnh và thân nhân.

### 1.2. Mười Nguyên tắc Bất biến (The 10 Hard Invariants)

1. **Code quyết định phần an toàn:** LLM chỉ diễn đạt và mở rộng góc nhìn ở bậc chưa kiểm chứng; không bao giờ được làm nhẹ hoặc ghi đè cảnh báo `CRITICAL`/`HARD_BLOCK`.
2. **Truy vết nguồn gốc 100%:** Mọi con số và tên thuốc đều truy được về `fact_id`, nguồn EMR/BYT (`source_id` đăng ký trong `sources.yaml`), phiên bản, thời điểm đo (`valid_time`) và bậc thẩm quyền (`TIER_A > TIER_B > TIER_C`).
3. **Thiếu thì nói thiếu (Tri-state):** Luôn tách bạch 3 trạng thái `unknown` / `none_confirmed` / `present` — không bao giờ ngầm hiểu *"chưa nhập dị ứng"* là *"không dị ứng"*.
4. **Fail-Closed về an toàn AI, Fail-Open về vận hành bệnh viện:** Thiếu dữ liệu nền (dị ứng `unknown`, thiếu cân nặng, thiếu eGFR) $\to$ không chấm xanh "An toàn" và không tự tính liều, nhưng **tuyệt đối không khóa nút ký cấp cứu `STAT Break-the-Glass`** và không làm treo HIS.
5. **Yên lặng mặc định:** Không tạo bão popup; chỉ ngắt quãng với cảnh báo `CRITICAL` đúng thời điểm tay chạm nút kê đơn hoặc pha/thực hiện thuốc.
6. **Không thêm việc ròng:** Mỗi tính năng đều có ngân sách độ vướng (thời gian thao tác) và công tắc tắt độc lập (**Feature Kill Switch**).
7. **Con người chốt quyền (Zero Auto-Approve):** Mọi đầu ra của CarePulse luôn là **Bản nháp (`DRAFT`)** cho đến khi người hành nghề có thẩm quyền xác nhận.
8. **Một sự thật, nhiều góc nhìn:** Bác sĩ, Điều dưỡng, Dược sĩ cùng đọc trên 1 bó bằng chứng thống nhất (`EvidenceBundle`) và 1 dòng thời gian thống nhất (`DerivedTimeline`).
9. **Tri thức có vòng đời:** Mọi quy tắc trong `knowledge/` đều có phiên bản, ngày hiệu lực (`effective_from`), người phê duyệt và cơ chế rút lui (rollback) về bản cũ.
10. **Đo trước khi tuyên bố:** Chỉ công bố hiệu năng, độ nhạy/đặc hiệu và khả năng chịu tải sau khi đo kiểm thực tế trên dữ liệu thật.

### 1.3. Ranh giới Trách nhiệm (Scope Boundary)

| CarePulse LÀM | CarePulse KHÔNG LÀM |
|---|---|
| • Tổng hợp hồ sơ sống của bệnh nhân theo thời gian, phát hiện biến cố sớm và dựng sẵn bản nháp có nguồn. | • Không tự kê đơn, không tự ký số, không ghi đè cơ sở dữ liệu HIS. |
| • Chặn bấm nhầm bằng Hard-Stop có cơ chế **Ghi đè 1 chạm kèm lý do mã hóa (Structured Override)**. | • Không khóa chết quyền cứu người và không tự động hạ bậc/tắt cảnh báo bằng thuật toán ngầm. |
| • Hỗ trợ nội khoa quanh phẫu thuật (thuốc dừng/giữ, 5 phác đồ đảo ngược chống đông, theo dõi sau mổ). | • Không hướng dẫn kỹ thuật mổ hay gây mê; AI hình ảnh không tự ra chỉ định phẫu thuật. |
| • Tự thừa nhận giới hạn khi thiếu nguồn hoặc gặp bệnh hiếm; in ô trống `[___]` cho chỉ số chưa đo. | • Không đoán mò phác đồ, không bịa số liệu vào hồ sơ bệnh án, không tự nạp dữ liệu bệnh nhân vào KG chuẩn. |

---

## 2. Mô hình Vận hành Toàn Bệnh viện "Cấm Nghẽn" (Zero-Bottleneck 2-Lane Model)

Để không bao giờ làm chậm quy trình điều trị dù chỉ 1 giây ở Cấp cứu, Ngoại trú hay Nội trú, CarePulse thiết kế kiến trúc **2 Làn Độc lập** — **Làn 2 tuyệt đối không bao giờ được phép chặn Làn 1**:

```mermaid
flowchart TB
    subgraph L1 ["LÀN 1: ĐƯỜNG CHÍNH THỰC THI (ĐỒNG BỘ · KHÔNG CHỜ ĐỢI · MỤC TIÊU < 200ms)"]
        direction LR
        IN["TIẾP NHẬN / KHÁM (T0)<br/>Cấp cứu · Ngoại trú · Nội trú<br/>(Đọc HIS/LIS/RIS — 0 nhập liệu lại)"]
        DOC["BÁC SĨ AI + BÁC SĨ KÝ<br/>• Lưới An toàn Dược 6 lớp quét tức thì<br/>• Sạch hoặc Ghi đè 1 chạm có lý do<br/>→ Y LỆNH OFFICIAL NGAY LẬP TỨC"]
        NUR["ĐIỀU DƯỠNG AI + ĐIỀU DƯỠNG<br/>• Rã MAR 24h / MAR Diff ngay lập tức<br/>• 5 Đúng, Y-Site & MAR Soft-Hold tại giường<br/>• SBAR 1 chạm khi có bất thường"]
        OUT["CHUYỂN KHOA / RA VIỆN<br/>• Auto-SBAR + PK Tail · Mẫu 01/BV<br/>• Bản in / PDF / Ký số / HL7 FHIR R4"]

        IN --> DOC --> NUR --> OUT
        NUR -.->|"Sinh hiệu / Nước tiểu / CLS mới (T1..Tk)"| DOC
    end

    subgraph L2 ["LÀN 2: TRÍ TUỆ & GIÁM SÁT SONG SONG (BẤT ĐỒNG BỘ · KHÔNG CHẶN LÀN 1)"]
        direction LR
        LLM["LLM Giải trình (Stream + ClaimPlan + Verifier V0–V4)<br/>• So sánh Trade-offs · OCR · Chat chỉ-đọc<br/>• Timeout > 4s = Bản dựng bằng Code (< 50ms)"]
        PHARM_Q["HÀNG ĐỢI DƯỢC SĨ LÂM SÀNG (NĐ 131/2020)<br/>Chỉ nhận 5 nhóm ngoại lệ:<br/>1. Bác sĩ ghi đè Hard-Stop (Override)<br/>2. Ca cấp cứu STAT cần hậu kiểm<br/>3. Kháng sinh QĐ 5631 / AST đa kháng<br/>4. Tính liều TDM (Vancomycin/AG)<br/>5. AKI khởi phát trên ca đa thuốc (≥ 5 thuốc)"]
        AUD["Audit Log Bất biến (Append-Only Zero-PHI SHA-256)<br/>& Báo cáo định kỳ Hội đồng Thuốc (P&T)"]
    end

    DOC -.->|"Không chờ LLM để ký"| LLM
    DOC -.->|"Chỉ đẩy ca ngoại lệ"| PHARM_Q
    PHARM_Q -.->|"Gửi khuyến nghị chỉnh liều 1 chạm"| DOC
    DOC & NUR -.->|"Ghi ngầm bất biến"| AUD
```

### 2.1. Ba Chế độ Vận hành Khớp Thực tế Bệnh viện

1. **Chế độ Cấp cứu (`STAT Break-the-Glass`):**
   - Áp dụng cho sốc nhiễm khuẩn, suy hô hấp, trực đêm, giờ vàng (*Hour-1 Bundle*).
   - Lõi tất định hiện ngay, bỏ qua toàn bộ popup không nguy kịch, không chờ LLM, **không khóa nút ký ngay cả khi thiếu dữ liệu nền** (`allergy_status == "unknown"` hoặc thiếu cân nặng).
   - Bác sĩ ký 1 chạm $\to$ Y lệnh thành `OFFICIAL` tức thì ($< 300\text{ ms}$) $\to$ Điều dưỡng thực hiện ngay; hệ thống tự động tạo `PharmacistPostAuditTicket` gửi Dược sĩ hậu kiểm vào sáng hôm sau. *(Chi tiết quy trình pháp lý nội viện cần `[XÁC NHẬN]`)*
2. **Chế độ Ngoại trú (`OPD` — Thông tư 52/2017/TT-BYT):**
   - Khớp vòng khám trong ngày: **Thẻ Flashback** tiền sử trước khám $\to$ khám $T_0$ + gói CLS có lý do $\to$ bệnh nhân quay lại $T_1$ $\to$ **1 chữ ký Bác sĩ** chốt đơn + Tờ dặn dò 4 buổi (không sinh MAR 24h, không đẩy sang điều dưỡng buồng bệnh).
3. **Chế độ Nội trú (`IPD` — Vòng lặp 24/7):**
   - Bác sĩ ký là y lệnh thành `OFFICIAL` ngay $\to$ Điều dưỡng nhận lịch MAR 24h ngay lập tức $\leftrightarrow$ mỗi khi có kết quả CLS mới hoặc diễn tiến tại giường ($T_1 \dots T_k$), hệ thống tính và tô sáng duy nhất phần thay đổi (`DiagnosisDiff`, `OrderDiff`, `MAR Diff`) cho đến lúc xuống thang IV-to-PO và xuất viện.

### 2.2. Vai trò & Giá trị Cụ thể cho 9 Nhóm Liên quan trong Bệnh viện

| Nhóm liên quan | Nỗi đau thực tế | CarePulse hỗ trợ trực tiếp điều gì? |
|---|---|---|
| **1. Bác sĩ Nội trú / Điều trị**<br>*(Không gian chính 1)* | Quản lý 40–60 giường, hồ sơ dày, dễ sót tương tác trên ca nhiều bệnh nền, tốn 20–30 phút viết tổng kết ra viện. | Hàng đợi xếp theo ngoại lệ (`Triage-by-Exception`); Thẻ ca 3 giây; Chẩn đoán phản biện `Pro / Con`; Gói CLS 3 lý do; 2–3 phương án phác đồ + Thuốc đã loại; Đối soát tạm ngưng thuốc nhà (`HOLD`); `OrderDiff` hằng ngày; Auto-SBAR chuyển khoa; Biểu mẫu tổng kết ra viện điền sẵn. |
| **2. Bác sĩ Ngoại trú** | Chỉ có vài phút mỗi bệnh nhân để nắm lịch sử. | Thẻ Flashback ngắn trước khám (bất thường nền, dị ứng, thuốc đang uống, việc cần làm) + Đơn TT 52 + Tờ dặn dò 4 buổi. |
| **3. Bác sĩ Ngoại khoa (Quanh mổ)** | Cần rà thuốc nền phải dừng/giữ trước mổ, nguy cơ chu phẫu, theo dõi biến chứng sau mổ. | Gói Nội khoa quanh phẫu thuật: đánh giá nguy cơ (RCRI/NSQIP), bảng thuốc dừng/giữ (SGLT2i dừng 3–4 ngày, GLP-1, chống đông), theo dõi **Đuôi dược động học (PK Tail)**, **5 phác đồ đảo ngược cầm máu cấp cứu chuẩn dược lý**, theo dõi sau mổ (AKI, mê sảng, VTE). *(Không hướng dẫn kỹ thuật mổ/gây mê)*. |
| **4. Điều dưỡng Buồng bệnh**<br>*(Không gian chính 2)* | Thiếu nhân lực, chép tay sổ thuốc, rủi ro nhầm ven/tương kỵ dịch truyền, dễ bỏ lỡ cữ thuốc nguy hiểm khi có CLS bất thường ca đêm. | Lịch **MAR 24h & MAR Diff** tự sinh từ y lệnh đã ký (0 nhập thêm); Kiểm tra 5 Đúng & High-Alert; Cảnh báo Y-Site đúng lúc pha; **Phanh tạm giữ cữ thuốc tại giường (`MAR Soft-Hold`)** khi CLS báo nguy kịch; Nhắc mềm lấy cấy máu trước KS ($< 45\text{ phút}$); Ngưỡng nước tiểu cá thể hóa ($0.5\text{ mL/kg/h}$); SBAR 1 chạm; Tra SOP nguyên văn có số trang; Phiếu chăm sóc dựng 100% bằng code. |
| **5. Dược sĩ Lâm sàng** | Tỷ lệ nhân lực mỏng, không thể duyệt đồng bộ từng đơn thường quy. | Tác nhân Dược lý Tất định chạy ngầm bảo vệ 100% đơn; Dược sĩ làm việc trên **Hàng đợi Ngoại lệ Bất đồng bộ** (Override, STAT, KS QĐ 5631, TDM, AKI đa thuốc) và gửi khuyến nghị chỉnh liều 1 chạm về Bác sĩ. |
| **6. Khoa Xét nghiệm / CĐHA** | Cần truyền tải nhanh giá trị nguy kịch, biến thiên ($\Delta$) và lệnh thu hồi mẫu tới đúng bác sĩ & điều dưỡng phụ trách. | Hiện cờ nguy kịch và $\Delta\text{Lab}$ kèm độ cũ ngay trên Thẻ ca; khi có `Retraction` từ LIS lập tức cảnh báo cả Bác sĩ và Điều dưỡng nếu thuốc đã tiêm trên MAR. |
| **7. Hội đồng Thuốc & Điều trị (P&T)** | Quá tải cảnh báo, khó kiểm soát chính sách kháng sinh và lý do ghi đè. | Báo cáo định kỳ tỷ lệ cảnh báo / 100 y lệnh, lý do ghi đè dạng mã hóa để hội đồng duyệt chỉnh ngưỡng thủ công (**cấm tự hạ bậc bằng code**). |
| **8. Phòng IT & Quản trị** | HIS nhiều nhà cung cấp, lo ngại sập hệ thống hoặc lộ dữ liệu bệnh nhân. | Adapter chỉ-đọc không xâm lấn (3-View Staging / HL7 / FHIR), giám sát sức khỏe (`REAL_HYBRID` vs `DEGRADED`), **Kill Switch** theo từng tính năng và toàn viện. |
| **9. Người bệnh & Thân nhân** | Khó nhớ cách uống nhiều thuốc sau ra viện, không nhận ra dấu hiệu nguy kịch. | **Tờ Dặn dò Ra viện** (đầu ra, không phải người dùng phần mềm): chia 4 buổi Sáng – Trưa – Chiều – Tối, lưu ý ăn uống, 5 dấu hiệu cờ đỏ quay lại cấp cứu, lịch tái khám (A4/A5 + QR). |

### 2.3. Năm Luật "Cấm Nghẽn" Khóa Cứng ở Tầng Hệ thống

1. **Bác sĩ ký là `OFFICIAL` ngay:** Không bắt Điều dưỡng chờ chữ ký đồng bộ thứ 2/thứ 3 trước khi nhận lịch MAR 24h.
2. **Không bao giờ đợi LLM để ký:** Lõi tất định chạy đồng bộ `[MỤC TIÊU < 200 ms]`; LLM stream giải trình bất đồng bộ sau.
3. **Selective 409 Conflict & Idempotency-Key:** Chỉ trả mã `409 Conflict` khi sự kiện mới vừa vào chạm vào **dữ kiện an toàn kê đơn** (dị ứng mới, cờ đỏ, đột biến AKI/Kali/INR/QTc, thuốc gây DDI) — nhập sinh hiệu bình thường không làm văng phiên ký của bác sĩ; gắn `Idempotency-Key` chống bấm đúp trên mạng Wi-Fi bệnh phòng chập chờn.
4. **Không khóa chết quyền cứu người:** Cảnh báo `CRITICAL` luôn có cơ chế ghi đè 1 chạm kèm lý do mã hóa (`Structured Override`); thiếu dữ liệu nền không khóa nút `STAT Break-the-Glass`.
5. **Ngân sách Độ vướng & Kill Switch:** Mọi tính năng mới đều đo phút thao tác và tắt độc lập được nếu gây tăng gánh nặng cho nhân viên y tế.

---

## 3. Trải nghiệm Người dùng (UX Chống Nhiễu 3 Tầng) & Bộ Phiếu Dựng Sẵn

### 3.1. Quy tắc Chống Nhiễu: 3 Tầng Hiển thị & Luật Mật độ 1–3–1

Bác sĩ và Điều dưỡng không đọc đoạn văn AI — họ quét màn hình trong **3–5 giây**. Toàn bộ dữ liệu vẫn đầy đủ 100% nhưng được xếp lớp theo nguyên tắc **Progressive Disclosure**:

| Tầng | Mục tiêu | Nội dung hiển thị | Luật cắt nhiễu bắt buộc |
|---|---|---|---|
| **Tầng 1 — Tín hiệu Quyết định** | 3 giây | 1 dòng trạng thái ca + Thanh **CoverageBar 3 Đèn** + tối đa **3 mục chú ý** xếp theo nguy cơ + **1 hành động chính**. | Ẩn chỉ số bình thường (có nút gạt xem lại); cấm đoạn văn $> 2$ dòng; dùng Ngôn ngữ Điện tín: `[Tín hiệu] — [Giá trị] → [Hành động]`. |
| **Tầng 2 — Bối cảnh Hành động** | 15 giây | Bảng so sánh 2–3 phương án phác đồ, thẻ **Thuốc đã loại (`RejectedOptionsCard`)**, đối chiếu **Pro / Con (`FalsificationCard`)**, bảng duyệt nhanh tạm ngưng thuốc nhà (`HOLD`). | Dùng bảng và chip màu theo nguyên tắc **Delta-First** (Đỏ = sinh tử/chặn, Vàng = chờ/lưu ý, Xanh dương = phần thay đổi mới). |
| **Tầng 3 — Bằng chứng Pháp lý** | 1 click | **Fact Popover tại chỗ** (không rời màn hình) khi bấm vào bất kỳ con số hay `[FACT-xxx]` nào: hiện bản ghi EMR gốc, giờ lấy mẫu, đơn vị gốc, bậc thẩm quyền (`TIER_A`/`TIER_C`), số trang văn bản BYT. | Giấu toàn bộ trích dẫn dài khỏi mặt tiền; tối đa 1–2 cú chạm cho mọi thao tác lặp lại. |

### 3.2. Hai Bố cục Vuông góc nhau: Màn hình Bác sĩ vs. Màn hình Điều dưỡng

#### A. Bác sĩ — Quét theo TRỤC QUYẾT ĐỊNH (5 màn hình gọn)
1. **Danh sách ca (`Triage-by-Exception`):** Xếp thứ tự ngoại lệ (`🔴 Sinh tử` $\to$ `🟡 CLS mới / Đủ chuẩn IV-to-PO` $\to$ `🔵 Chờ duyệt` $\to$ `🟢 Ổn định`); không ẩn bất kỳ ca nào.
2. **Thẻ ca (Mặc định khi mở — Artifact-First):** 1 dòng trạng thái, tối đa 3 mục chú ý, 1 đề xuất chính + nút *Vì sao?*, Thanh **CoverageBar 3 Đèn** (đèn xanh chỉ có nghĩa *"kiểm tra X đã chạy và đạt"*, kèm chú thích *"không phát hiện không đồng nghĩa an toàn"*), và dòng thời gian chỉ hiện dữ kiện bất thường.
3. **Chẩn đoán:** Tách rõ 2 nhóm *Đã hiệu chỉnh* (13 Gold Cards) và *Cần cân nhắc thêm* (gợi ý rộng Bậc 0, không hiển thị xác suất số chưa hiệu chỉnh); ghim bệnh không được bỏ sót (`must_not_miss`); đối chiếu **Pro (Ủng hộ) – Con (Phản bác/Thiếu) – Bất thường chưa giải thích (đã trừ bệnh nền)**; Gói CLS 3 nhóm có lý do (*Xác nhận · Loại trừ cờ đỏ · Đo nền an toàn thuốc*).
4. **Y lệnh:** 2–3 phương án kèm **WISCA** (có khoảng tin cậy Wilson $95\%$) và Trade-offs; thẻ **Thuốc đã loại**; danh sách duyệt nhanh tạm ngưng thuốc nhà (`HOLD`); cảnh báo `CRITICAL` ngắt quãng 1 lần/vấn đề có ghi đè 1 chạm, tối đa 3 thẻ cảnh báo thường ở khung thụ động (gom theo cơ chế).
5. **Hằng ngày & Ra viện:** `OrderDiff` 5 hành động (`CONTINUE` / `ADJUST_DOSE` / `DISCONTINUE` / `STEP_DOWN` / `ADD_NEW`) chỉ hiện khi có thay đổi; Xuống thang IV-to-PO theo ổn định lâm sàng (kiểm tra 7 loại trừ cứng); Biểu mẫu Tổng kết xuất viện điền sẵn kèm danh sách kiểm sót (dị ứng, CLS đang chờ, hẹn kiểm tra INR).

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ BÀ LAN (74t · 50kg) · NGÀY 1 · VIÊM PHỔI NẶNG (CONFIRMED) · CURB-65: 5/5     │
│ [🟢 Dược BYT]  [🟡 Chờ: Cấy máu]  [🟢 Đủ: Dị ứng, 50kg, eGFR]                │
├──────────────────────────────────────────────────────────────────────────────┤
│ CẦN XỬ TRÍ NGAY (3)                                                          │
│ 🔴 AKI + Tụt HA    Cr 95→165 (+70) · HA 88/55   → Giữ 100% liều nạp KS       │
│ 🔴 QTc 508 ms      + INR 3.2 (Warfarin)         → Đã loại: Levoflox, Azithro │
│ 🟡 Thuốc nhà (3)   Metformin · Empaglif · Perin → [✓] Tạm ngưng (HOLD)       │
├──────────────────────────────────────────────────────────────────────────────┤
│ CHỌN PHƯƠNG ÁN (ĐÃ LỌC AN TOÀN)                         [Xem 2 thuốc bị loại]│
│ (●) PA 1: Ceftriaxone 2g IV + Doxycycline 100mg  | Tránh QTc · Theo dõi INR  │
│ ( ) PA 2: Mở rộng phổ ICU (WISCA 88% [81–93%])   | Cân nhắc nếu nghi MDR     │
│                                                                              │
│ [⚡ Ký STAT ngay]   [✓ Ký y lệnh]   [🖨 Xem trước & In]       [💬 Hỏi AI ▸]   │
└──────────────────────────────────────────────────────────────────────────────┘
```

#### B. Điều dưỡng — Quét theo TRỤC THỜI GIAN CA TRỰC ($08:00 \to 12:00 \to 16:00 \to 20:00$)
- Mở thẳng **Lịch Việc Theo Giờ (MAR 24h)** sinh tự động từ y lệnh đã ký; hôm sau chỉ tô sáng **MAR Diff** (`[MỚI]`, `[ĐỔI LIỀU]`, `[NGỪNG]`, `[TẠM GIỮ DO CLS]`).
- Nhắc **5 Đúng**, đối kiểm **High-Alert** (danh sách ngắn bệnh viện chọn), cảnh báo **Y-Site** ngay dưới dòng thuốc IV, nhắc mềm lấy cấy máu trước kháng sinh ($< 45\text{ phút}$, không khóa nút), ngưỡng theo dõi nước tiểu cá thể hóa ($< 25\text{ mL/giờ}$ cho BN $50\text{ kg}$), thao tác 1 chạm: `Đã tiêm` / `Hoãn liều (DoseHeld)` / `Báo BS khẩn (SBAR)`.
- Sổ thiết bị giường (VIP score, tuổi kim luồn): Mặc định tắt, chỉ bật khi thay thế hẳn phiếu giấy sẵn có của khoa.

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ BUỒNG 402 · GIƯỜNG 03 · BÀ LAN (74t · 50kg)            [🚨 Báo BS 1 chạm]    │
├──────────────────────────────────────────────────────────────────────────────┤
│ 08:00  🧪 Lấy cấy máu 2 chai  (Nên lấy trước KS, không trì hoãn >45p) [Xong] │
│ 08:15  💉 Ceftriaxone 2g IV   [MỚI]                                   [5 Đúng]│
│        └─ ⚠ Y-SITE: Đang chạy Ringer Lactate → Đổi dây/Xả dây NaCl 0.9%     │
│ 09:00  💧 Đo nước tiểu Foley  (Báo BS nếu < 25 mL/giờ)             [Nhập số] │
│ 12:00  🩸 Đường huyết mao mạch (Do mới ngưng thuốc ĐTĐ)            [Nhập số] │
│ 18:00  🛑 Warfarin 2mg PO     [TẠM GIỮ DO CLS: INR = 3.2 → Chờ BS xác nhận]  │
├──────────────────────────────────────────────────────────────────────────────┤
│ [📋 Xem nháp Phiếu CS (TT 32)]   [📖 Tra SOP]   [⏸ Hoãn liều]   [🖨 In MAR]  │
└──────────────────────────────────────────────────────────────────────────────┘
```

#### C. Ngăn Copilot Phụ trợ (Chỉ-đọc, Đóng mặc định ở cạnh phải)
Một ngăn duy nhất dùng chung cho cả 3 vai, định tuyến theo `(role, has_case_id, intent)`:
- Câu hỏi bảng tra (liều, thận, DDI, BHYT) $\to$ đi thẳng vào bảng cứng.
- Câu hỏi chẩn đoán của Bác sĩ $\to$ đi vào kênh Bác sĩ (không rơi sang trợ lý Dược).
- Câu hỏi SOP Điều dưỡng $\to$ trả trích đoạn nguyên văn kèm mã văn bản & số trang (`src-nurse-cp03`).
- Thiếu nguồn $\to$ từ chối thẳng, không tự suy diễn.

### 3.3. Bộ 8 Biểu mẫu Bản in / PDF / Ký số & Cơ chế Chống Ký Máy móc

- **8 Biểu mẫu chuẩn hỗ trợ:**
  1. Phiếu chỉ định Cận lâm sàng (kèm 3 lý do chỉ định).
  2. Đơn thuốc Ngoại trú (Thông tư 52/2017/TT-BYT).
  3. Tờ Điều trị / Phiếu Y lệnh Nội trú.
  4. Bảng Thực hiện Thuốc (MAR) & Phiếu Công khai thuốc.
  5. Phiếu Theo dõi & Chăm sóc Điều dưỡng cấp I / II–III (đối chiếu mẫu EMR viện & TT 32/2023 `[XÁC NHẬN]`).
  6. Phiếu Bàn giao Chuyển khoa SBAR (kèm `PK Tail` & danh sách CLS đang chờ kết quả).
  7. Giấy Tổng kết Bệnh án Xuất viện (Mẫu số 01/BV-BYT).
  8. Tờ Dặn dò Ra viện 4 buổi Sáng – Trưa – Chiều – Tối + 5 cờ đỏ (khổ A4/A5 + mã QR) và gói tin chuẩn quốc tế **HL7 FHIR R4**.
- **3 Quy tắc khóa cứng cho Bản in/PDF:**
  1. 100% tên thuốc, liều, đường dùng, giờ, sinh hiệu, xét nghiệm xuất trực tiếp từ dữ liệu cấu trúc đã xác nhận (cấm in văn bản thô từ LLM).
  2. Thông số chưa đo thật bắt buộc in thành ô trống **`[___]`** (0% giả mạo hồ sơ bệnh án).
  3. Chân trang luôn có phiên bản y lệnh, thời điểm xuất, mã băm kiểm toán (**Audit Hash SHA-256**) và ghi chú giá trị pháp lý thuộc về chữ ký người hành nghề.
- **Chống ký máy móc (Automation Bias):** Tô đậm phần thay đổi và phần thiếu chắc chắn trên bản nháp; ghi nhận thời gian xem trước khi ký; triển khai kiểm thử cấy lỗi định kỳ trên bộ ca thử nghiệm để đánh giá mức độ phát hiện lỗi của người duyệt.

### 3.4. Kịch bản Minh họa Xuyên suốt (Bà Lan — 74 tuổi, 50 kg)

- **Bối cảnh:** Rung nhĩ (Warfarin), ĐTĐ2 (Metformin, Empagliflozin), Tăng huyết áp (Perindopril), tiền sử loét dạ dày. Vào viện vì sốt $39^\circ\text{C}$, ho đờm vàng 3 ngày, nhịp thở $30\text{ lần/phút}$, HA $88/55\text{ mmHg}$, mạch $112$, lơ mơ nhẹ.
- **$T_0$ (Tiếp nhận):** Chấm `CURB-65 = 5/5`, `Shock Index = 1.27`; tự gắn Hub Nội + Lão khoa + ICU; đề xuất gói CLS 3 lý do (Cấy máu/đờm lấy trước KS, XQ ngực, Creatinin/Điện giải, INR do dùng Warfarin, ECG đo QTc & loại trừ NMCT ẩn) và đẩy ngay task lấy cấy máu trước kháng sinh xuống lịch Điều dưỡng.
- **$T_1$ (Sau 45 phút có CLS):** XQ đông đặc đáy phổi (`TIER_A`) $\to$ `CONFIRMED` Viêm phổi nặng. Creatinin $95 \to 165\ \mu\text{mol/L}$ ($+70$) + HA $88/55$ $\to$ bật **AKI Guard** (giữ đủ 100% liều nạp đầu kháng sinh, đề xuất `HOLD` nhóm thuốc SADMANS: Metformin, Empagliflozin, Perindopril). ECG $\text{QTc} = 508\text{ ms}$, $\text{INR} = 3.2$ $\to$ mục *Đã loại* chặn Levofloxacin & Azithromycin. Hiện 2 phương án an toàn (PA 1: Ceftriaxone 2g IV + Doxycycline kèm theo dõi INR; PA 2: Mở rộng phổ ICU theo WISCA). Bác sĩ ký `STAT` $\to$ `OFFICIAL` ngay.
- **Phút 50 (Điều dưỡng AI):** Rã MAR 24h; phát hiện đường truyền đang chạy Ringer Lactate $\to$ bật cảnh báo đỏ **Y-Site** đổi dịch/xả dây $\text{NaCl } 0.9\%$; gắn thẻ **MAR Soft-Hold** trên cữ Warfarin 18:00 do INR 3.2; cài ngưỡng báo nước tiểu $< 25\text{ mL/giờ}$ ($0.5 \times 50\text{ kg}$) và lịch đo đường huyết mao mạch mỗi 4 giờ.
- **Biến cố đột ngột (Nếu RIS báo liềm hơi dưới hoành `TIER_A`):** `TurnEngine` kích hoạt **PIVOT** chuyển Ngoại khoa mổ cấp cứu; luật `CONFLICT_RESOLUTION` phát hiện bệnh nhân đang dùng Warfarin ($\text{INR } 3.2$) $\to$ dựng sẵn đề xuất đảo ngược Vitamin K1 + 4F-PCC và Phiếu SBAR bàn giao phòng mổ kèm `PK Tail` & mẫu cấy máu đang chờ kết quả.
- **Ngày 3–5 ($T_k$):** Hết sốt 48h, huyết động ổn, ăn uống được, CRP giảm $\to$ `OrderDiff` gợi ý xuống thang IV-to-PO, cập nhật MAR Diff; xuất viện 1 chạm ra Mẫu 01/BV-BYT + Tờ dặn dò 4 buổi & 5 cờ đỏ.

---

## 4. Kiến trúc Cận Lâm Sàng Khép Kín & Phân Bổ Đa Chiều 5 Đích

> **Nguyên lý kiến trúc cốt lõi:** Cận lâm sàng (CLS) **không phải** là dữ liệu tĩnh chỉ để mớm vào prompt LLM gợi ý cho Bác sĩ. Trong CarePulse, CLS là một **Động cơ Sự kiện Khép kín 3 Pha (Pre-Analytical $\to$ 5 Modalities $\to$ Post-Analytical 5-Way Deterministic Fan-Out)** giúp đồng bộ tức thì cả 5 phân hệ của bệnh viện trong $< 50\text{ ms}$ mà không phụ thuộc LLM.

```mermaid
flowchart TB
    subgraph PHASE1 ["PHA 1: TRƯỚC XÉT NGHIỆM — PRE-ANALYTICAL ALLOCATION (T0)"]
        ORD["Bác sĩ duyệt Gói CLS (ServiceRequest)<br/>3 nhóm: Xác nhận · Loại trừ Cờ đỏ · Đo nền An toàn Thuốc"]
        ORD --> PRE_NUR["Phân bổ Đích A: ĐIỀU DƯỠNG LẤY MẪU<br/>• Cấy máu 2 vị trí → Ràng buộc TRƯỚC mũi KS đầu (<45p)<br/>• Định lượng đáy Vancomycin (TDM) → Rút máu 30p trước liều 4<br/>• Nhịn ăn (NPO) trước nội soi / siêu âm bụng / đường huyết đói"]
        ORD --> PRE_SAFE["Phân bổ Đích B: PHANH AN TOÀN THỦ THUẬT & CẢN QUANG<br/>• CT có thuốc cản quang I-ốt → Kiểm eGFR + HOLD Metformin 48h<br/>• Chọc dò / Sinh thiết / Nội soi → Kiểm INR, Tiểu cầu & PK Tail chống đông"]
    end

    subgraph PHASE2 ["PHA 2: KẾT QUẢ CLS TRẢ VỀ THEO 5 PHƯƠNG THỨC (T1 .. Tk)"]
        EV(["ParaclinicalEvent (Tier A: LIS/RIS/AST vs Tier C: AI Vision/ECG)<br/>Trạng thái: preliminary | final | corrected | retracted"])
    end

    subgraph PHASE3 ["PHA 3: BỘ PHÂN BỔ TẤT ĐỊNH 5 ĐÍCH (DETERMINISTIC 5-WAY FAN-OUT < 50ms)"]
        DISP["ParaclinicalImpactDispatcher (100% Code · 0% LLM)"]
        
        DISP --> D1["ĐÍCH 1: CHẨN ĐOÁN & CHUYỂN KHOA<br/>(Doctor Diagnostic & Hub Pivot)<br/>• WORKING → CONFIRMED / RULED_OUT / PIVOTED<br/>• Tự gắn Specialty Hub (Ngoại / ICU / Tim mạch)<br/>• Cập nhật Pro / Con / Unexplained"]
        
        DISP --> D2["ĐÍCH 2: Y LỆNH & PHANH DƯỢC LÝ<br/>(OrderDiff & Safety Grid)<br/>• OrderDiff 5 hành động + Bug-Drug Mismatch<br/>• AKI / K+ / QTc / INR / Hepatic Brake<br/>• 5 Phác đồ đảo ngược chống đông khi mổ cấp cứu<br/>• Selective 409 nếu bác sĩ đang ký dở đơn"]
        
        DISP --> D3["ĐÍCH 3: ĐIỀU DƯỠNG TẠI GIƯỜNG<br/>(Nursing MAR Diff & Bedside Guard)<br/>• AUTO_HOLD_DOSE trên cữ thuốc sắp tiêm/uống<br/>• Chèn task đo nước tiểu Foley / Đường huyết mao mạch<br/>• Bật cờ Cách ly tiếp xúc/giọt bắn khi Vi sinh MDR/Lao<br/>• Báo động đỏ tại giường nếu CLS bị RETRACTED"]
        
        DISP --> D4["ĐÍCH 4: HÀNG ĐỢI NGOẠI LỆ DƯỢC SĨ<br/>(Async Pharmacist Exception Queue)<br/>• Vé TDM (Vancomycin / Aminoglycoside)<br/>• Vé AKI khởi phát trên ca đa thuốc (≥ 5 thuốc)<br/>• Vé duyệt KS hạn chế (QĐ 5631) khi AST đa kháng"]
        
        DISP --> D5["ĐÍCH 5: BÀN GIAO SBAR & XUẤT VIỆN<br/>(Continuity & Legal Artifacts)<br/>• Gỡ khỏi Pending Workup khi đã có kết quả<br/>• Đính kèm CLS đang chờ vào SBAR chuyển khoa<br/>• Chặn sót kết quả chưa về & điền Mẫu 01/BV-BYT"]
    end

    PRE_NUR & PRE_SAFE -.-> EV
    EV --> DISP
    D1 & D2 & D3 & D4 & D5 --> BUNDLE["Hội tụ vào EvidenceBundle duy nhất<br/>→ Làn 2: ClaimPlan → LLM chỉ diễn giải lời nối"]
```

### 4.1. Phân loại 5 Phương thức CLS & Xử lý Đặc thù

| Phương thức (Modality) | Bản chất Dữ liệu & Nhịp Thời gian | Luật Phân bổ Tất định |
|---|---|---|
| **1. Xét nghiệm Định lượng (LIS)** | `LabValue` (LOINC/UCUM), trả sau $30\text{--}90\text{ phút}$. | Quy đổi SI 1:1, kiểm Sanity Bounds (chặn lỗi gõ nhầm), tính $\Delta\text{Lab}$, tốc độ biến thiên và độ cũ (`staleness`). |
| **2. Vi sinh & Kháng sinh đồ (Microbiology/AST)** | Trả theo **3 nhịp thời gian** ($2\text{h} \to 24\text{h} \to 72\text{h}$). | • **Nhịp 1 (Nhuộm Gram):** Định hướng phổ kinh nghiệm.<br>• **Nhịp 2 (Định danh/PCR gen kháng):** Phát hiện MRSA, CRE, ESBL, AFB(+) $\to$ bắn lệnh **Cách ly** xuống Điều dưỡng.<br>• **Nhịp 3 (Kháng sinh đồ MIC `S/I/R`):** Bắt lỗi **Bug-Drug Mismatch** (kháng sinh đang truyền bị `R`) hoặc mở cổng **Xuống thang `EMPIRICAL` $\to$ `TARGETED`**. |
| **3. Chẩn đoán Hình ảnh (RIS/PACS)** | Báo cáo BS CĐHA (`TIER_A`) vs AI Vision (`TIER_C`), mã hóa `FIND_*`. | `TIER_C` chỉ dựng thẻ vàng chờ BS xác nhận; `TIER_A` có `surgical_urgency=True` kích hoạt **Emergency Pivot** chuyển khoa + đảo ngược chống đông. |
| **4. Thăm dò Chức năng & POC (ECG, Siêu âm tim, ABG)** | `QTc`, nhịp, `EF%`, `pH`, `PaCO2`, `Lactate`. | `QTc >= 500 ms` chặn Quinolone/Macrolide; `EF < 40%` khóa tốc độ dịch truyền cao & NSAID; `Lactate > 3.0` báo động sốc/tưới máu mô. |
| **5. Theo dõi Xâm lấn tại Giường (Bedside Telemetry)** | Dòng dữ liệu từ Sonde Foley, CVC, đường truyền ngoại vi. | Thiểu niệu Foley $< 0.5\text{ mL/kg/h}$ trong $\ge 6\text{h}$ kích hoạt nhánh 3 KDIGO AKI ngay cả khi chưa kịp lấy máu sáng. |

### 4.2. Hợp đồng Dữ liệu OOP cho Kế hoạch Phân Bổ CLS (`ParaclinicalAllocationPlan`)

Để tách bạch hoàn toàn trách nhiệm giữa 3 phân hệ mà không tạo phụ thuộc ngang (tuân thủ Luật AST #4), `ClinicalTurnEngine` xuất ra một gói phân bổ có kiểu chặt:

```python
class NursingMARDiffInstruction(BaseModel):
    """Chỉ thị phân bổ trực tiếp xuống màn hình MAR 24h của Điều dưỡng tại giường."""
    instruction_type: Literal[
        "AUTO_HOLD_DOSE",           # Tạm giữ cữ thuốc sắp tiêm/uống chờ BS xác nhận (K+ > 5.5, INR > 4.0)
        "SPAWN_MONITORING_TASK",    # Chèn lịch đo nước tiểu Foley q1h / đường huyết mao mạch q4h
        "PRE_ANTIBIOTIC_DRAW_GATE", # Nhắc rút 2 chai cấy máu trước mũi kháng sinh đầu (< 45 phút)
        "ISOLATION_PRECAUTION",     # Bật cờ Cách ly tiếp xúc / giọt bắn khi Vi sinh báo MDR / AFB(+)
        "URGENT_RETRACTION_CHECK",  # Báo động đỏ kiểm tra BN khi LIS thu hồi CLS sau khi đã tiêm thuốc trên MAR
    ]
    target_drug_or_device: Optional[str] = None
    scheduled_slot: Optional[str] = None
    bedside_banner_vi: str
    supporting_fact_ids: List[str] = Field(default_factory=list)


class PharmacistExceptionTicket(BaseModel):
    """Vé ngoại lệ đẩy bất đồng bộ sang Hàng đợi Dược sĩ Lâm sàng (Làn 2 — không chặn Làn 1)."""
    ticket_id: str
    category: Literal[
        "TDM_DOSING_REQUIRED",       # Tính liều Vancomycin / Aminoglycoside theo nồng độ đáy & eGFR
        "AKI_POLYPHARMACY_REVIEW",   # AKI khởi phát trên bệnh nhân đang dùng >= 5 thuốc
        "AMS_RESTRICTED_ANTIBIOTIC", # Kháng sinh đồ đa kháng (MDR) cần duyệt kháng sinh QĐ 5631
        "DOCTOR_HARD_STOP_OVERRIDE", # Bác sĩ ghi đè cảnh báo CRITICAL có lý do mã hóa
        "STAT_POST_AUDIT",           # Hậu kiểm ca cấp cứu STAT Break-the-Glass
    ]
    priority: Literal["HIGH", "CRITICAL"] = "HIGH"
    summary_vi: str
    proposed_one_click_action: Optional[str] = None
    supporting_fact_ids: List[str] = Field(default_factory=list)


class ContinuityAndDischargeGateItem(BaseModel):
    """Chỉ thị phân bổ vào Phiếu SBAR chuyển khoa và Chốt chặn Tổng kết ra viện (Mẫu 01/BV-BYT)."""
    gate_type: Literal[
        "PENDING_CRITICAL_WORKUP",   # CLS đã chỉ định (cấy máu, GPB) chưa về → đính vào SBAR / chặn sót khi ra viện
        "OUTPATIENT_FOLLOWUP_LAB",   # Hẹn kiểm tra lại INR / Creatinine sau xuất viện 3–5 ngày
        "PERIOPERATIVE_HANDOVER",    # Bàn giao phòng mổ kèm trạng thái đảo ngược chống đông & PK Tail
    ]
    description_vi: str
    request_id_or_code: str
```

> **Lưu ý Pháp lý & Thẩm quyền (Bất biến số 6):** Chỉ thị `AUTO_HOLD_DOSE` gửi xuống màn hình MAR của Điều dưỡng luôn hiển thị nhãn *"Cảnh báo tạm giữ cữ thuốc khẩn cấp chờ Bác sĩ xác nhận lại"*, không tự ý hủy y lệnh của Bác sĩ.

---

## 5. Đường ống AI Đa Chuyên Khoa (6 Chặng — 3 Bậc Không Rơi Vực)

Để hỗ trợ ổn định mọi khoa (Nội, Ngoại, ICU, Sản, Nhi, Lão cho đến các chuyên khoa sâu như Da liễu, Mắt, TMH, Ung bướu) mà không phải viết luồng code riêng lẻ cho từng khoa, mọi sự kiện đi qua **1 Đường ống 6 Chặng duy nhất**:

```mermaid
flowchart TD
    IN(["SỰ KIỆN BỆNH NHÂN (T0 / T1..Tk)<br/>Sinh hiệu · Triệu chứng · CLS (Tier A/B/C) · Y lệnh · MAR"]) --> S1

    subgraph LANE1 ["LÀN 1: ĐƯỜNG ỐNG TẤT ĐỊNH DÙNG CHUNG MỌI KHOA (MỤC TIÊU < 200ms · 0% ẢO GIÁC)"]
        S1["CHẶNG 1 · CHUẨN HÓA & TIMELINE HAI LỚP (DerivedTimeline)<br/>• 5 Bộ mã chuẩn (ICD-10, ATC+R1, LOINC/UCUM, FIND_*, NANDA) — Cấm fuzzy LASA<br/>• Lọc fact bị đính chính (supersedes_fact_id) · Phân cấp Tier A > B > C<br/>• Truy vấn as_of · Tính ΔLab, DOT, 6 trục cơ quan, AKI KDIGO 3 nhánh, Shock Index, PK Tail"]

        S2["CHẶNG 2 · LẮP GHÉP CHUYÊN KHOA ĐỘNG (Dynamic Hub Mounting)<br/>• Nạp Hub theo SINH LÝ + BIỂU HIỆN + SỰ KIỆN (7 Specialty Packs: Nội · Ngoại · ICU · Tim · Lão · Sản · Nhi)<br/>• Phân xử xung đột liên khoa cố định qua cạnh CONFLICT_RESOLUTION"]

        S3{"CHẶNG 3 · ĐỊNH TUYẾN ĐỘ PHỦ 3 BẬC (ZERO-CLIFF)"}
        B1["BẬC 1 · GOLD PATHWAY<br/>13 Gold Cards → lộ trình ~30 bệnh<br/>Full Pro/Con · WISCA · 2–3 PA · IV-to-PO"]
        B2["BẬC 2 · SPECIALTY & PRESENTATION<br/>7 Specialty Hubs + 30–50 Đường biểu hiện<br/>Gợi ý neo nguồn Qdrant BYT"]
        B3["BẬC 3 · OPEN-WORLD GUARDED<br/>Khoa/bệnh hiếm ngoài danh mục<br/>Fail-Closed: KHÔNG tự sinh đơn"]

        S4["CHẶNG 4 · SÀN AN TOÀN 6 LỚP & PHÂN BỔ CLS 5 ĐÍCH (Chạy 100% cho cả 3 Bậc)<br/>DDI (QĐ 5948 + DDInter) · Dị ứng R1/SJS · Thận/AKI/Gan · IV Y-Site · Sản/Nhi/Lão · BHYT<br/>→ Alert Budget (tối đa 3 thẻ thường) + Negative Retrieval (rejected_options) + MAR Soft-Hold"]

        S5["CHẶNG 5 · HỢP ĐỒNG BẰNG CHỨNG DUY NHẤT (EvidenceBundle)<br/>coverage_status · rejected_options · falsifications · facts · retrieval_mode"]

        S1 --> S2 --> S3
        S3 --> B1 & B2 & B3
        B1 & B2 & B3 --> S4 --> S5
    end

    subgraph LANE2 ["LÀN 2: SINH VĂN BẢN CÓ RÀNG BUỘC (ASYNC STREAM)"]
        S6["CHẶNG 6 · CLAIMPLAN → ZERO-PHI AIRLOCK → LLM → BỘ DỰNG → VERIFIER V0–V4<br/>• Code chọn ClaimPlan (tập khẳng định bắt buộc); LLM chỉ viết lời nối + thẻ {{FACT-ID}}<br/>• Verifier V0–V4 (PHI · Fact-ID · Unit 1:1 · Negation/KG · Critical)<br/>• Trượt / Timeout > 4s = Bản dựng 100% bằng Code (< 50ms)"]
    end

    S5 -->|"Hiển thị tức thì"| UI["Phiếu dựng sẵn (Bác sĩ AI & Điều dưỡng AI)"]
    S5 -.-> S6 -.->|"Stream diễn giải"| UI
```

### 5.1. Thứ bậc Phân xử Xung đột Liên chuyên khoa & 5 Phác đồ Cầm máu Khẩn

**Thứ bậc ưu tiên cứng:** `Tính mạng cấp cứu (EMERGENCY / STAT)` $>$ `Chống chỉ định cứng (QĐ 5948, AKI, Dị ứng R1, Sơ sinh)` $>$ `Bao phủ vi sinh (WISCA)` $>$ `Khả thi điều dưỡng (MAR, Y-Site)` $>$ `Tối ưu BHYT` $>$ `Gợi ý LLM (đứng thấp nhất)`.

**5 Phác đồ Cầm máu Ngoại khoa Khẩn (`CONFLICT_RESOLUTION` — tách chuẩn dược lý, `[XÁC NHẬN]`):**
1. **Warfarin ($\text{INR} > 1.5$):** Vitamin K1 tĩnh mạch + Phức hợp 4F-PCC (hoặc FFP nếu thiếu PCC).
2. **Heparin (UFH) / LMWH:** Kiểm tra `PK Tail` + CrCl $\to$ cân nhắc Protamine sulfate (lưu ý chỉ trung hòa một phần LMWH).
3. **Dabigatran (DOAC Direct Thrombin):** Idarucizumab (Praxbind) 5g IV.
4. **Thuốc ức chế yếu tố Xa (Rivaroxaban / Apixaban):** Andexanet alfa hoặc 4F-PCC.
5. **Kháng tiểu cầu kép DAPT (Aspirin + Clopidogrel / Ticagrelor / Prasugrel):** Cảnh báo cứng **KHÔNG CÓ CHẤT GIẢI ĐỘC ĐẶC HIỆU** (tuyệt đối không dùng Idarucizumab/Andexanet/Protamine); hội chẩn khẩn Tim mạch – Ngoại – Gây mê; cân nhắc truyền tiểu cầu nếu xuất huyết đe dọa tính mạng (cảnh báo hiệu quả rất kém với Ticagrelor).

### 5.2. Cơ chế `ClaimPlan` + `MultiStagePostLLMVerifier` (V0–V4)

- **V0 (Zero-PHI & Foreign Script):** Quét SĐT, CCCD, Email, thẻ BHYT 15 ký tự (`[A-Z]{2}\d{13}`), tên thật bệnh nhân và ký tự ngoại lai trên cả `<thinking>` lẫn câu trả lời.
- **V1 (Fact-ID Audit):** Mọi `[FACT-xxx]` được trích dẫn bắt buộc phải tồn tại trong `active_fact_catalog` (đã loại bỏ fact bị `superseded`).
- **V2 (1:1 Number & Unit Normalization):** Quy đổi đơn vị chuẩn (`1 g = 1000 mg = 10^6 mcg`, `1 L = 1000 mL`, dung sai $\le 0.5\%$); cấm khớp chuỗi con.
- **V3 (Entailment & Negation Polarity):** Kiểm tra độ chồng lấp từ vựng và đối chiếu cực tính phủ định giữa câu LLM sinh và nguồn gốc (chống "rửa trích dẫn" hoặc đảo ngược ý *chống chỉ định* thành *chỉ định*).
- **V4 (Safety Omission Check):** Bắt buộc 100% cảnh báo `CRITICAL` phải xuất hiện đủ (`all(kw)` hoặc đúng `fact_id`); nếu trượt $\to$ Fallback về bản mẫu dựng 100% bằng Code ($< 50\text{ ms}$).

---

## 6. Lưới An toàn 6 Lớp, WISCA & Quản trị Cảnh báo (100% Tất định)

### 6.1. Sáu Lớp Phanh An toàn Cắt ngang (Áp dụng cho mọi chuyên khoa)

1. **Tương tác thuốc (DDI) & Bug-Drug Mismatch:**
   - Tầng 1: 633 cặp chống chỉ định tuyệt đối theo **QĐ 5948/QĐ-BYT** + cặp nguy hiểm tuyển chọn + **Triple Whammy** (ACEi/ARB + Lợi tiểu + NSAID).
   - Tầng 2: **DDInter 2.0** (`ddinter.sqlite`: **320.470 dòng** `[ĐÃ ĐO]`), nâng bậc cảnh báo theo ngữ cảnh bệnh nhân ($\text{QTc} \ge 500\text{ ms}$, INR cao, AKI, $\text{K}^+ < 3.5$).
   - Quét tổng tải xuất huyết, tổng tải kháng cholinergic (ACB) và **Bug-Drug Mismatch** (kháng sinh đang dùng bị kháng `R` trên AST).
2. **Dị ứng & Phản ứng chéo chuỗi bên R1:**
   - Phân tách theo cấu trúc chuỗi bên R1 và cơ chế phản ứng (IgE tức thì vs phản ứng muộn nặng SJS/TEN, DRESS $\to$ chuyển Dị ứng–Miễn dịch), không gom thô theo thế hệ Cephalosporin.
3. **Thận, AKI KDIGO 3 Nhánh & Gan (`Hepatic Guard`):**
   - Tính CKD-EPI eGFR và Cockcroft-Gault CrCl (không tự tính eGFR cho thai phụ).
   - **AKI Guard KDIGO 3 nhánh:** $\Delta\text{Cr} \ge 50\%$, HOẶC $\Delta\text{Cr} \ge 26.5\ \mu\text{mol/L}$ trong 48h, HOẶC thiểu niệu Foley $< 0.5\text{ mL/kg/h}$ $\to$ giữ đủ 100% liều nạp đầu kháng sinh cấp cứu khi sốc + AKI, đề xuất `HOLD` nhóm SADMANS; chỉnh liều Pregabalin 4 bậc; chặn cứng NSAID khi $\text{eGFR} < 45$.
   - **Hepatic Guard:** Khóa trần Paracetamol $\le 2\text{ g/ngày}$ và chặn NSAID khi có suy gan/xơ gan.
4. **Tương kỵ Đường truyền IV (Y-Site) theo Độ tuổi:**
   - Ví dụ Ceftriaxone + dịch chứa Canxi: **chặn cứng ở trẻ sơ sinh**; ở trẻ lớn/người lớn nhắc không pha/truyền đồng thời chung một dây (cho phép truyền nối tiếp sau khi xả sạch dây $\text{NaCl } 0.9\%$).
5. **Đối tượng Đặc biệt (Sản · Nhi · Lão) & Chống Nhầm thuốc LASA:**
   - **Sản khoa & Cho con bú:** Theo FDA PLLR (mục 8.1–8.3 nhãn thuốc, bỏ thang A–X) và LactMed.
   - **Nhi khoa:** Tính liều theo $\text{mg/kg}$ hoặc BSA có khóa trần `max_adult_dose`, khóa phác đồ người lớn.
   - **Lão khoa:** Beers / STOPP-START, cảnh báo tổng tải an thần/nguy cơ té ngã.
   - **Chống LASA:** `DrugNormalizer` cấm tuyệt đối fuzzy matching (Levenshtein) tự động; tên biệt dược lạ không khớp danh mục thì dừng lại hỏi người dùng xác nhận hoạt chất.
6. **Quyền lợi BHYT:**
   - Đối chiếu Thông tư 20/2022/TT-BYT và cập nhật sửa đổi theo **Thông tư 37/2024/TT-BYT** (hiệu lực 01/01/2025, bỏ phân hạng bệnh viện `[XÁC NHẬN]`), luôn gắn `effective_from`.

### 6.2. Công thức Bao phủ Kháng sinh WISCA & Ma trận Fail-Closed

- **WISCA (`core/clinical_domains/doctor/wisca.py`):** Tính xác suất bao phủ phác đồ kinh nghiệm theo kháng sinh đồ nội viện kèm khoảng tin cậy **Wilson 95%** (cảnh báo cỡ mẫu $n < 30$ theo CLSI M39) và biên cận dưới/cận trên chống bẫy đồng đề kháng đa kháng (MDR):

  $$\text{WISCA}(R) = \sum_{i=1}^{M} P(\text{Tác nhân}_i) \times P(\text{Nhạy cảm với } R \mid \text{Tác nhân}_i)$$

- **Alert Budget & Cấm tự hạ bậc:** `CRITICAL` hiển thị 100%; từ `MAJOR` trở xuống gom theo cơ chế, hiện trực tiếp tối đa 3 thẻ ở khung thụ động. **Cấm tuyệt đối** thuật toán tự động hạ bậc cảnh báo theo tỷ lệ bỏ qua; mọi tinh chỉnh ngưỡng phải qua Hội đồng Thuốc & Điều trị (P&T).
- **Ma trận Fail-Closed:**

| Tình huống thiếu dữ liệu / lỗi | Hành vi của CarePulse |
|---|---|
| Dị ứng `unknown` | Bật đèn đỏ Đèn 3 (`FAIL-CLOSED`), từ chối dán nhãn "An toàn", yêu cầu BS xác nhận với đơn thường quy — **KHÔNG khóa nút ký `STAT Break-the-Glass`**. |
| Thiếu cân nặng (`weight_kg`) ở Nhi / liều `mg/kg` | Không tự tính liều, hiện ô yêu cầu nhập cân nặng. |
| Thiếu `eGFR` | Không tự chỉnh liều thận, gắn cờ `UNVERIFIED_RENAL`. |
| Bệnh hiếm ngoài 13 Gold Cards | Không tự soạn nháp y lệnh thuốc, chỉ hiển thị tài liệu tham khảo và phanh an toàn khi BS tự nhập đơn. |
| Thiếu Embedder thật / Qdrant lỗi | Bật cờ `retrieval_mode="DEGRADED"` kèm biểu ngữ đỏ trên UI, cấm fallback im lặng ở môi trường pilot. |

---

## 7. Thiết kế OOP System Design & Phân Hoạch 4 Trụ Cột Clean/Hexagonal Architecture

Toàn bộ tầng nghiệp vụ lõi (`core/`) tuân thủ nghiêm ngặt kiến trúc **Event-Driven Hexagonal Modular Monolith** với **đúng 4 thư mục trụ cột** (`domain`, `agents`, `clinical_domains`, `infrastructure`) và quy tắc phụ thuộc một chiều, được bảo vệ tự động bởi **28 bài kiểm toán AST (`tests/architecture/test_architecture_contracts.py`)**.

```mermaid
classDiagram
    direction TB

    namespace CORE_DOMAIN {
        class Encounter {
            +String encounter_id
            +VitalSigns vitals
            +List~LabValue~ lab_values
            +List~ServiceRequest~ service_requests
            +List~DiagnosticReport~ diagnostic_reports
            +List~MicrobiologyAST~ microbiology_ast
            +List~ClinicalOrder~ orders
            +List~MedicationAdministration~ mar_records
            +List~NursingTask~ nursing_tasks
        }
        class DerivedTimeline {
            +String as_of
            +Dict~String,DerivedFact~ fact_catalog
            +Dict~String,LabTrend~ lab_trends
            +String renal_stability
            +List~PKTailEntry~ active_pk_tails
            +List~String~ pending_workup_ids
            +build(Encounter, as_of) DerivedTimeline
        }
        class EvidenceBundle {
            +CoverageStatus coverage_status
            +List~RejectedOption~ rejected_options
            +List~HypothesisFalsification~ falsifications
            +List~FactItem~ facts
            +String retrieval_mode
        }
        class ParaclinicalAllocationPlan {
            +DiagnosisDiff diagnosis_diff
            +List~OrderDiffItem~ order_diffs
            +List~NursingMARDiffInstruction~ nursing_mar_diffs
            +List~PharmacistExceptionTicket~ pharmacy_tickets
            +List~ContinuityAndDischargeGateItem~ continuity_gates
            +Boolean triggers_selective_409
        }
        class IDrugSafetyChecker {
            <<interface>>
            +check_drug_safety()*
            +check_allergy()*
        }
        class BaseKnowledgeRetriever {
            <<abstract>>
            +retrieve(query, top_k, filters) List~RetrievedChunk~
            #_do_retrieve()*
        }
    }

    namespace CORE_CLINICAL_DOMAINS {
        class HybridRAGFilterPipeline {
            +execute_diagnostic_pipeline(FilterContext) Dict
            +evaluate_falsification(icd, symptoms, labs, comorbidities) HypothesisFalsification
            +evaluate_encounter(Encounter) ClinicalDecisionPackage
        }
        class SpecialtyHubMountEngine {
            +mount_active_hubs(Encounter, DerivedTimeline) List~SpecialtyPack~
            +resolve_cross_specialty_conflicts() List~OrderDiffItem~
        }
        class DeterministicSafetyGrid {
            +check_drug_safety() Dict
            +check_allergy() Dict
            +check_iv_y_site() Dict
            +check_pregnancy_and_lactation_safety() Dict
            +check_hepatic_guard() Dict
        }
        class NursingTaskScheduler {
            +schedule_tasks(Encounter) List~NursingTask~
            +apply_mar_diff_holds(List~NursingMARDiffInstruction~)
            +schedule_pre_analytical_specimen_draws()
        }
    }

    namespace CORE_AGENTS {
        class ClinicalTurnEngine {
            +process_cls_event(Encounter, CLSEvent, DerivedTimeline) ParaclinicalAllocationPlan
        }
        class ClinicalOrchestrator {
            +build_clinical_brief(Encounter) Dict
            +execute_workflow_stage(Encounter, stage) Dict
        }
        class ClaimPlanBuilder {
            +build_claim_plan(EvidenceBundle, ParaclinicalAllocationPlan) ClaimPlan
        }
    }

    namespace CORE_INFRASTRUCTURE {
        class KnowledgeGraphService {
            +MultiDiGraph graph
            +retrieve_drug_graph_facts()
        }
        class UnifiedQdrantStore {
            +search_chunks(query, domain, doc_type) List~Dict~
            +ingest_all() Dict
        }
        class MultiStagePostLLMVerifier {
            +verify_or_fallback(llm_text, fact_catalog, critical_facts) VerificationReport
        }
        class ZeroPHIAirlock {
            +scrub(text) ScrubResult
            +redact_patient_context(dict) Dict
        }
    }

    DerivedTimeline ..> Encounter : reconstructs as_of
    ClinicalTurnEngine --> DerivedTimeline : reads
    ClinicalTurnEngine --> HybridRAGFilterPipeline : Target 1 (DDx / Pro-Con)
    ClinicalTurnEngine --> SpecialtyHubMountEngine : Target 1 (Hub Pivot)
    ClinicalTurnEngine --> IDrugSafetyChecker : Target 2 & 4 (Safety/Tickets)
    ClinicalTurnEngine --> NursingTaskScheduler : Target 3 (MAR Soft-Hold/Tasks)
    ClinicalTurnEngine --> ParaclinicalAllocationPlan : produces
    DeterministicSafetyGrid ..|> IDrugSafetyChecker : implements
    UnifiedQdrantStore --|> BaseKnowledgeRetriever : extends
    ClinicalOrchestrator --> ClinicalTurnEngine : orchestrates Lane 1
    ClinicalOrchestrator --> ClaimPlanBuilder : feeds Lane 2
    ClaimPlanBuilder --> ZeroPHIAirlock : scrubs PHI
    ClaimPlanBuilder --> MultiStagePostLLMVerifier : guards LLM output
```

### 7.1. Bảng Phân Hoạch Trách Nhiệm & Ranh Giới AST Cứng

| Phân vùng Vật lý | Trách nhiệm Đơn nhất (Single Responsibility) | Design Patterns OOP Chủ đạo | Luật Cấm Cứng (AST Contracts) |
|---|---|---|---|
| **`core/domain/`** | Thực thể miền thuần túy (`Encounter`, `DerivedTimeline`, `EvidenceBundle`, `DomainEvent`, `GateStatus`) và Hexagonal Ports (`ports.py`). | Aggregate Root, Snapshot (`as_of`), Port/Interface | Cấm phụ thuộc vào FastAPI, Qdrant, SQLite, LLM SDK, `agents/`, `clinical_domains/`, `infrastructure/`. |
| **`core/clinical_domains/doctor/`** | Pipeline chẩn đoán F0–F7, Phản nghiệm `Pro/Con`, Thang điểm lâm sàng (`CURB-65`, `PSI`, `qSOFA`, `Shock Index`), `WISCA`, `DailyOrderDiffEngine`, `DepartmentHubService`. | Chain of Responsibility, Strategy, Specification | **Cấm import ngang** `pharmacy` hoặc `nursing` (Luật AST #4). Mọi soát thuốc đi qua `get_drug_safety_checker()`. |
| **`core/clinical_domains/pharmacy/`** | Lưới an toàn thuốc 6 lớp (`DeterministicSafetyGrid`), bảng tra QĐ 5948 / DDInter / QĐ 2147 / BHYT, RAG dược & Hàng đợi Ngoại lệ Dược sĩ. | Composite Specification, Rule Engine | **Cấm import ngang** `doctor` hoặc `nursing`. Cấm LLM quyết định `HARD_BLOCK`. |
| **`core/clinical_domains/nursing/`** | `NursingTaskScheduler` (MAR 24h & MAR Diff), 5 Đúng & Double-check High-Alert, `WardService`, Kế hoạch NANDA/NIC/NOC, Phiếu chăm sóc Mẫu 09 & Tra SOP CP03. | State Machine, Command & Audit, Template Method | **Cấm import ngang** `doctor` hoặc `pharmacy`. Cấm điều dưỡng tự sửa dòng y lệnh thuốc của bác sĩ. |
| **`core/agents/`** | Điểm kết nối **duy nhất** giữa 3 phân hệ: `ClinicalOrchestrator`, `ClinicalTurnEngine` (Phân bổ CLS 5 đích), `EncounterBlackboard`, 8 Clinical Agents và `ClaimPlanBuilder`. | Mediator / Blackboard, Event Dispatcher (Fan-Out), Builder | Cấm khởi tạo LLM SDK trực tiếp ngoài `infrastructure/llm/`. Mọi `source_id` bắt buộc nằm trong `sources.yaml` (Luật AST #11). |
| **`core/infrastructure/`** | `KnowledgeGraphService` (NetworkX RAM), `DrugNormalizer` (cấm fuzzy LASA), `UnifiedQdrantStore` (FastEmbed ONNX 384-dim), `ZeroPHIAirlock`, `MultiStagePostLLMVerifier`, `SqliteEventStore` (Append-Only), `FHIRMapper`. | Adapter / Repository, Proxy / Airlock, Interceptor | Cấm `pickle` (`.pkl`), cấm `faiss`, cấm SQL `UPDATE/DELETE` trên bảng Event Store (Luật AST #2, #7, #16). |

---

## 8. Kiến trúc Dữ liệu (DATA), Tri thức (KG), RAG, Tích hợp HIS & Scale 800–8.000 BN

### 8.1. Phân tầng 4 Trụ cột Dữ liệu & Lưu trữ

1. **TRỤ CỘT 1 — DATA Plane (`data/`, không commit PHI vào Git):**
   - Mô hình phẳng theo trục thời gian của 1 người bệnh (không chia bảng theo từng khoa để chống vỡ hồ sơ khi chuyển khoa): đủ Bi-temporal (`valid_time` / `recorded_time`), `preliminary | final | corrected | retracted`, `supersedes_fact_id`, `authority_tier` (`TIER_A > TIER_B > TIER_C`), Tri-state (`unknown / none_confirmed / present`), `weight_kg`, `bsa`, `trimester`, `is_lactating`, `PKTailEntry`, `BedsideDevice`, cờ di truyền cụ thể (`G6PD`, `HLA-B*1502`, thalassemia — cấm dùng chủng tộc làm điểm số).
   - **Chính sách lưu trữ Pilot (Phương án A — Overlay thật):** Dựng `DerivedTimeline` trong RAM khi mở ca; chỉ lưu bền trong `ThinAIStore` 4 bảng gọn (`tenant_mappings`, `ai_proposals` mã hóa có TTL tự xóa 24–72h sau `DISCHARGED`, `ai_audit_events` Zero-PHI băm SHA-256, `ai_feedback_metrics`). `patients.db` hiện có đóng vai trò EMR Sandbox cho phát triển & kiểm thử.
2. **TRỤ CỘT 2 — KNOWLEDGE Plane (`knowledge/`, 1.5 MB 100% text Git `[ĐÃ ĐO]`):**
   - **4 Bậc chắc chắn:**
     - *Bậc 0 (`LLM_PROPOSED_UNVERIFIED`):* Mở rộng giả thuyết rộng, luôn gắn nhãn chưa kiểm chứng.
     - *Bậc 1 (`SOURCE_*`):* PrimeKG, HPO/Orphanet, ICD-10, DailyMed, LactMed (loại bỏ NICE và StatPearls vì bản quyền).
     - *Bậc 2 (`HUMAN_REVIEWED`):* **13 Gold Disease Cards**, **7 Specialty Packs YAML** (`cardiology`, `geriatrics`, `icu_critical_care`, `internal_medicine`, `obgyn`, `pediatrics`, `surgery`), 6 kho ràng buộc an toàn (lộ trình mở rộng 30–50 đường đi theo biểu hiện & ~30 Gold Cards theo tần suất bệnh viện).
     - *Bậc 3 (`OBSERVED_LOCAL`):* Kháng sinh đồ / ngưỡng cục bộ học từ dữ liệu ẩn danh qua duyệt Hội đồng (tuyệt đối không nạp thẳng từ hồ sơ bệnh nhân vào KG chuẩn).
   - Nạp trực tiếp vào NetworkX RAM: **2.211 nodes / 5.188 edges** (`[ĐÃ ĐO]`, 0 file `.pkl`), kết hợp bảng tra phẳng (`ddinter.sqlite`, `qd5948_ccd.json`, `renal_dosing.json`, `bhyt_tt20_2022.json`, `formulary.db`).
3. **TRỤ CỘT 3 — UNIFIED RETRIEVAL & AI Plane (`core/infrastructure/vector/` & `llm/`):**
   - **1 kho Qdrant duy nhất (`carepulse_clinical_v1`):** Đã nâng cấp lên **FastEmbed ONNX INT8** (`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, 384 chiều), gồm **4.786 chunks** (3.126 Dược + 1.647 Điều dưỡng tách rõ `sop_procedure` vs `nanda_care_plan` + 13 Disease Cards Bác sĩ `[ĐÃ ĐO]`). Dev/test dùng Qdrant Local; pilot & production chạy **Qdrant Server**.
   - **Zero-PHI Airlock:** Đặt đúng 2 cửa ra (cửa gọi LLM ngoài & cửa ghi Audit Log; giữ nguyên họ tên bệnh nhân trên màn hình LAN nội viện để bảo đảm quy tắc số 1 của 5 Đúng), tích hợp `MEDICAL_EPONYMS_WHITELIST` để không che nhầm dấu hiệu lâm sàng mang tên danh nhân y học (*Babinski, Murphy, Brudzinski, Cockcroft-Gault...*).
   - **8 Công cụ Đọc có Kiểu cho LLM (`core/infrastructure/llm/tools.py`):** `get_snapshot`, `get_lab_trend`, `get_med_timeline`, `get_encounter_events`, `get_guideline_rules`, `check_constraints`, `search_evidence`, kèm `data_quality`, `coverage`, `fact_ids`.
4. **TRỤ CỘT 4 — DATASETS & EVALS (`datasets/` & `evals/`):**
   - Cách ly tuyệt đối dữ liệu nghiên cứu ngoại tuyến (DDXPlus, WHO ICD-10 full, MIMIC-IV Demo) và bộ Golden QA khỏi đồ thị vận hành lâm sàng.

### 8.2. Tích hợp HIS & Chiến lược Scale 800 – 8.000 Bệnh nhân

- **Kết nối HIS mỏng:** Đọc chỉ-đọc qua **Hợp đồng 3-View Staging** (`v_cp_encounter_context`, `v_cp_lab_results`, `v_cp_imaging_orders`) + `mapping_rules.yaml` theo từng viện + HL7 v2 / FHIR R4; hỗ trợ XML 130/4750 cho Shadow Mode/BHYT và V-LLM OCR cho phiếu giấy tuyến dưới.
- **4 Nguyên lý Scale 800 – 8.000 bệnh nhân/ngày:**
  1. **KG Bất biến dùng chung ($O(1)$ RAM):** Dù 80 hay 8.000 bệnh nhân, bộ nhớ KG vẫn cố định ~40 MB RAM.
  2. **Đánh giá tăng dần theo sự kiện (Incremental Event-Driven):** Mỗi sự kiện CLS/sinh hiệu mới chỉ chạy lại đúng 1 `encounter_id` bằng Code tất định (`[MỤC TIÊU < 200 ms]`, không gọi LLM) và cập nhật sẵn bảng hàng đợi `Triage-by-Exception` $\to$ 07:30 sáng hàng trăm bác sĩ mở cùng lúc vẫn tải tức thì.
  3. **Vòng lặp đầu ngày (`Daily Order-Diff`):** Chỉ quét song song các ca đang nội trú có biến động trong 24h hoặc đạt mốc $\text{DOT} \ge 48\text{h}$; LLM chỉ chạy theo yêu cầu khi bác sĩ bấm mở ca.
  4. **2 Bậc hạ tầng không đổi code lõi:**
     - *Pilot (50–300 giường):* SQLite WAL trên 1 máy chủ CPU (8 vCPU / 16 GB RAM) + 4 container (API, Web, DB, Qdrant Server).
     - *Toàn viện / Chuỗi BV (800–8.000 giường):* Chuyển connection string sang **PostgreSQL + PgBouncer** và nhiều worker stateless sau Load Balancer (bổ sung GPU riêng nếu triển khai LLM nội viện Air-Gapped).

---

## 9. Tuân thủ Pháp lý Việt Nam & Bảo mật Zero-PHI

| Văn bản pháp lý | Hiện thực hóa trong CarePulse |
|---|---|
| **Luật Khám bệnh, chữa bệnh 2023** | HIS giữ quyền bệnh án pháp lý; Bác sĩ chốt quyền ra y lệnh; AI chỉ dựng bản nháp truy vết được. |
| **Nghị định 13/2023/NĐ-CP** | Tối thiểu hóa dữ liệu (Phương án A Overlay + TTL tự xóa sau xuất viện), Zero-PHI Airlock trước LLM/Audit, xóa dữ liệu dẫn xuất khi thu hồi `[XÁC NHẬN đánh giá tác động]`. |
| **Nghị định 131/2020/NĐ-CP** | Dược sĩ lâm sàng duyệt qua Hàng đợi Ngoại lệ Bất đồng bộ, không làm chậm giờ tiêm `[XÁC NHẬN pháp chế]`. |
| **QĐ 5948 · QĐ 2147 · QĐ 5631/QĐ-BYT** | 633 cặp tương tác cấm, phác đồ & chỉnh liều thận (xác minh hiệu lực thay QĐ 4815 `[XÁC NHẬN]`), quản lý kháng sinh & xuống thang IV-to-PO. |
| **TT 20/2022 & TT 37/2024/TT-BYT** | Danh mục & điều kiện thanh toán BHYT gắn `effective_from` (cập nhật bỏ phân hạng BV từ 01/01/2025 `[XÁC NHẬN]`). |
| **TT 52/2017 · TT 23/2011 · TT 31/2021 · TT 32/2023 · TT 33/2025** | Đơn ngoại trú 1 chữ ký BS; quy tắc 5 Đúng; hoạt động điều dưỡng; mẫu phiếu chăm sóc hiện hành `[XÁC NHẬN mẫu EMR]`; thời hạn lưu trữ bệnh án 10–20 năm thuộc HIS `[XÁC NHẬN]`. |

---

## 10. Kiểm toán Hiện trạng Trung thực (`dc46464` vs v1.0) & Lộ trình Triển khai

### 10.1. Bảng Đối chiếu Thực tế trên Mã nguồn (`HEAD = dc46464`)

| Hạng mục | Đã hoàn thiện & kiểm chứng thật `[ĐÃ ĐO]` | Khoảng trống cần hoàn thiện để khớp v1.0 | Bằng chứng Thực nghiệm Cần chạy `[MỤC TIÊU]` |
|---|---|---|---|
| **Nền tảng Codebase & Kiến trúc** | **534 tests PASS** (0 fail, 0 skip); **28/28 AST contracts PASS**; Frontend TypeScript build 0 lỗi; `knowledge/` = **1.5 MB**; 0 `.pkl`, 0 `faiss`. | Chuyển `ward/orders.py` từ khóa 3 chữ ký đồng bộ sang **2 Làn Cấm Nghẽn** (BS ký = `OFFICIAL` ngay) + **Structured Override 1 chạm**; nâng cấp `ward_router.py` từ strict version 409 sang **Selective 409**. | Thử tải thật 800 & 8.000 BN trên PostgreSQL + PgBouncer (đo throughput, p95/p99 latency, dung lượng lưu trữ). |
| **Lõi Tất định, KG & CLS** | KG **2.211 nodes / 5.188 edges**; `ddinter.sqlite` **320.470 cặp**; QĐ 5948 (633 cặp); AKI KDIGO 3 nhánh + `supersedes_fact_id` + `wisca.py`; `verifier.py` (V0–V4 đã vá 100%); `evidence.py` (`EvidenceBundle`, `RejectedOption`, `HypothesisFalsification` trừ bệnh nền); `turn_engine.py` (5 phác đồ cầm máu Ngoại). | Mở rộng `turn_engine.py` thành **Phân bổ CLS 5 Đích** (`AUTO_HOLD_DOSE` xuống MAR, `PharmacistExceptionTicket`, `Bug-Drug Mismatch`, `Pre-Antibiotic Gate`, `Contrast Gate`); thêm `Hepatic Guard`, `Shock Index`, `ClaimPlan`, regex thẻ BHYT trong `pii_redactor.py`, bảng BHYT TT 37/2024. | Blind Review 20+ ca phức tạp (gồm ca bẫy & ca "không nên chặn" để đo Recall lẫn Precision) đối chứng CarePulse với Pure RAG Baseline ẩn danh. |
| **RAG, UX & Bản in** | `carepulse_clinical_v1` **4.786 chunks** dùng **FastEmbed ONNX INT8 384-dim** (Smoke Test A & B đạt Top-1); tách `sop_procedure` vs `nanda_care_plan`; tách câu hỏi Bác sĩ khỏi Dược; nối `TurnEngine`, `CoverageBar` 3 đèn, `RejectedOptionsCard`, `FalsificationCard` lên UI. | Gắn `retrieval_mode: DEGRADED` có biểu ngữ đỏ khi thiếu embedder; đảo `PatientWorkspace.tsx` từ Chat-First sang **Artifact-First**; gắn `FactChip` click-through vào từng con số/y lệnh; hoàn thiện đủ **8 Biểu mẫu Bản in/PDF** có ô `[___]` và Audit Hash chân trang; viết Adapter HIS 3-View Staging & Feature Kill Switch. | Thẩm định 60 phút với Bác sĩ, Dược sĩ, Điều dưỡng; Chạy bóng (**Shadow Mode**) & Kiểm thử cấy lỗi bản nháp trước khi bật cho ca thật. |

### 10.2. Kế hoạch Phẫu thuật 4 Gói Sprint (Hoàn thiện Khớp v1.0 trên Repo Hiện tại)

1. **Sprint 1 — Phân bổ Cận lâm sàng 5 Đích Khép kín (`turn_engine.py`, `evidence.py`, `task_scheduler.py`):**
   - Bổ sung `NursingMARDiffInstruction` (`AUTO_HOLD_DOSE`, `PRE_ANTIBIOTIC_DRAW_GATE`, `ISOLATION_PRECAUTION`), `PharmacistExceptionTicket`, `ContinuityAndDischargeGateItem`, `Bug-Drug Mismatch` và `Contrast/Procedure Safety Gate`.
2. **Sprint 2 — Vận hành 2 Làn "Cấm Nghẽn" & Chốt chặn Lâm sàng (`orders.py`, `ward_router.py`, `safety_grid.py`, `scoring.py`):**
   - Chuyển nội trú sang BS ký = `OFFICIAL` ngay + `Structured Override` có lý do mã hóa đẩy sang Hàng đợi Ngoại lệ Dược sĩ; nâng cấp `Selective 409`; bổ sung `Hepatic Guard`, `Shock Index`, regex BHYT trong `pii_redactor.py` và `ClaimPlanBuilder`.
3. **Sprint 3 — UX Artifact-First, Click-Through & 8 Biểu mẫu Bản in (`frontend/src/`):**
   - Đảo bố cục `PatientWorkspace.tsx` mở thẳng Thẻ ca / MAR 24h (đóng Chat ở ngăn phải); gắn `FactChip` click-through và cờ `DEGRADED`; hoàn thiện 8 biểu mẫu in/PDF có quy tắc `[___]` và Audit Hash chân trang.
4. **Sprint 4 — Tích hợp HIS 3-View Staging, Kill Switch & Thử tải Production:**
   - Adapter 3-View Staging + `mapping_rules.yaml`; Feature Kill Switch; chuyển Qdrant Server + PostgreSQL/PgBouncer và chạy benchmark tải 800–8.000 bệnh nhân.

### 10.3. Lộ trình 4 Giai đoạn Triển khai tại Bệnh viện

1. **Giai đoạn 0 — Nền & Chạy bóng (Shadow Mode):** Adapter chỉ-đọc, `DerivedTimeline`, chạy bóng không hiển thị cho bác sĩ để đo số liệu nền (thời gian, tỷ lệ cảnh báo, độ khớp so với quyết định thực).
2. **Giai đoạn 1 — MVP Nội trú (1 Khoa Nội):** Triển khai cặp **Bác sĩ AI $\leftrightarrow$ Điều dưỡng AI** trên nhóm bệnh trọng tâm (CAP và các Gold Cards nền), y lệnh 2 làn không nghẽn, MAR Diff & `AUTO_HOLD_DOSE`, biểu mẫu in/PDF; chỉ mở rộng sau khi đạt ngưỡng đo và được Hội đồng chuyên môn + Pháp chế duyệt.
3. **Giai đoạn 2 — Mở rộng Nội khoa & Ngoại trú:** Phủ thêm các khoa Nội, Flashback ngoại trú, 6 lớp phanh theo cơ quan, 30–50 đường đi theo biểu hiện và lớp giả thuyết Bậc 0.
4. **Giai đoạn 3 & 4 — Quanh mổ, Sản, Nhi & Đa bệnh viện:** Kích hoạt gói nội khoa quanh phẫu thuật, thai kỳ (PLLR/LactMed), nhi khoa (`mg/kg`), ánh xạ mã năng lực đa viện (`tenant`), và quy trình học kháng sinh đồ cục bộ qua duyệt hội đồng.

---

## 11. Kiến trúc Mở rộng Đa Chuyên Khoa (Luồng Khám Nhập Chữ) & Tổ Hợp Bác Sĩ – Điều Dưỡng

> **Bài toán thực tế tại các khoa có luồng khám nhập chữ (Toàn bộ Khối Nội, Cấp cứu, Khám bệnh Đa khoa, Lão khoa, Truyền nhiễm, Thần kinh, Cơ xương khớp):**
> 1. Bệnh nhân vào viện **không mang sẵn mã ICD-10**, mà bắt đầu bằng một **đoạn văn khám lâm sàng tự do (Free-Text Clinical Narrative)** do Bác sĩ hoặc Điều dưỡng gõ nhanh (*lý do vào viện, bệnh sử, tiền sử, thuốc đang uống ở nhà, khám cơ quan, sinh hiệu, CLS ban đầu*).
> 2. Một bệnh nhân Nội khoa thực tế thường mắc **3–5 vấn đề cùng lúc across nhiều chuyên khoa** (ví dụ: *Xuất huyết tiêu hóa cao + Xơ gan rượu + Đái tháo đường type 2 + Suy thận cấp*).
> 3. Nếu hệ thống thiết kế theo kiểu *"1 mã ICD-10 = 1 kịch bản cố định (Monolithic Disease Script)"* (như hiện tại mới có 13 Gold Disease Cards cho Bác sĩ và 3 quy trình `qt01, qt03, qt04` đã số hóa trong 21 quy trình CP03 cho Điều dưỡng `[ĐÃ ĐO]`), hệ thống sẽ bị **"rơi vực" (Cliff Drop)** ngay khi gặp mặt bệnh thứ 14 hoặc quy trình điều dưỡng thứ 4!

Để phủ toàn diện **hàng trăm mặt bệnh đa khoa** cho **cả Bác sĩ lẫn Điều dưỡng** mà vẫn giữ `knowledge/ < 2.0 MB` và 100% tính tất định, CarePulse sử dụng **Kiến trúc Tổ hợp Lâm sàng 3 Tầng (3-Tier Compositional Clinical Architecture)**:

```mermaid
flowchart TB
    subgraph INPUT ["ĐẦU VÀO LUỒNG KHÁM NHẬP CHỮ TỰ DO (FREE-TEXT NARRATIVE INTAKE)"]
        TXT["Đoạn văn Khám bệnh / Bệnh sử / Diễn biến ca trực<br/>'BN nam 68t, xơ gan, ĐTĐ2 (Glucophage, Jardiance), nôn máu tươi 2 lần,<br/>phân đen, HA 85/50, mạch 115, SpO2 91%, Hb 72, INR 2.8, Kali 5.7...'"]
    end

    subgraph PARSER ["TẦNG 1: BỘ BÓC TÁCH BỆNH ÁN CHỮ TỰ DO (NarrativeClinicalIntakeEngine < 15ms)"]
        P1["Medical NegEx & Lexicon (541 thuật ngữ)<br/>→ Triệu chứng (+) & Triệu chứng (-)"]
        P2["Regex Sinh hiệu & CLS inline<br/>→ Vitals (HA, Mạch, SpO2) & Labs (Hb, INR, K+, Cr)"]
        P3["DrugNormalizer (Cấm fuzzy LASA)<br/>→ Thuốc nhà đang uống (ATC + Nhóm nguy cơ)"]
        P4["Antecedent & Comorbidity Extractor<br/>→ Tiền sử bệnh nền & Dị ứng (Tri-state)"]
    end

    subgraph COMP ["TẦNG 2: ĐỘNG CƠ TỔ HỢP ĐA KHOA (SYNDROME × ORGAN GUARD × NURSING MODULE)"]
        direction LR
        DOC_COMP["TỔ HỢP PHÍA BÁC SĨ (30 Hội chứng × 10 Chuyên khoa)<br/>1. Kích hoạt Hội chứng: SYND_UPPER_GI_BLEED + SYND_CIRRHOSIS + SYND_SHOCK<br/>2. Gói CLS 3 Lý do tổ hợp từ các hội chứng đang bật<br/>3. Lưới Phanh Cơ quan: HepaticGuard + RenalAKIGuard + BleedingGuard<br/>4. Rà soát HOLD thuốc nhà (Metformin, SGLT2i, Hạ áp, Chống đông)<br/>5. Phác đồ: Gold Card (nếu khớp) HOẶC Guideline Retrieval BYT theo Hội chứng"]

        NUR_COMP["TỔ HỢP PHÍA ĐIỀU DƯỠNG (12 Mô-đun Chăm sóc Cơ sở NANDA-NIC-NOC)<br/>Không trói cứng vào 1 tên bệnh — Tự lắp ghép theo Hội chứng & Sinh hiệu:<br/>• Mô-đun Huyết động/Sốc (NANDA 00029/00200) do HA 85/50<br/>• Mô-đun Xuất huyết (NANDA 00206) do Nôn máu + INR 2.8<br/>• Mô-đun Hô hấp/Hít sặc (NANDA 00030/00039) do SpO2 91% + Nôn máu<br/>• Mô-đun Đường huyết (NANDA 00179) do NPO + Ngưng thuốc ĐTĐ<br/>• Mô-đun MAR 24h + 5 Đúng + Y-Site + Nháp Phiếu CS Mẫu 09/BV-01"]
    end

    TXT --> P1 & P2 & P3 & P4
    P1 & P2 & P3 & P4 --> DOC_COMP & NUR_COMP
```

### 11.1. Tầng 1 — Động cơ Bóc tách Bệnh án Chữ Tự do (`NarrativeClinicalIntakeEngine`)

Ở mọi khoa khám nhập chữ, Bác sĩ và Điều dưỡng chỉ cần gõ hoặc dán ghi chú khám bệnh tự do, bộ parser tất định (`core/clinical_domains/doctor/nlp.py` mở rộng) sẽ bóc tách tức thì thành `StructuredPatientState`:

| Thành phần trong đoạn chữ tự do | Công cụ Bóc tách Tất định (0% LLM) | Đầu ra Cấu trúc hóa vào `Encounter` |
|---|---|---|
| **1. Triệu chứng cơ năng & thực thể** (*"sốt 3 ngày, ho đờm vàng, không đau ngực, bụng mềm, cổ trướng vừa"*) | `ClinicalNLPExtractor` (`symptom_lexicon.yaml` 541 mục + thuật toán `NegEx` tiếng Việt + ` Qualifier/Duration`). | `positive_symptoms` (`E_91`, `E_77`...), `negated_symptoms` (dùng cho cột `CON` trong Phản nghiệm), `physical_signs`. |
| **2. Sinh hiệu & Chỉ số CLS viết liền trong chữ** (*"M 115, HA 85/50, NT 28, SpO2 91%, T 38.8, Hb 72, Cr 180, K+ 5.8"*) | `InlineVitalsAndLabsRegexParser` (nhận diện viết tắt lâm sàng Việt Nam trong `medical_acronyms.yaml` + quy đổi đơn vị SI). | `VitalSigns` (`hr=115, sbp=85, dbp=50, rr=28, spo2=91, temp=38.8`) + `LabValue` gắn cờ `TIER_B` (chờ LIS `TIER_A` đối chiếu). |
| **3. Tiền sử bệnh nền & Dị ứng** (*"TS: THA, ĐTĐ2, suy thận mạn độ 3, dị ứng Penicillin"*) | `AntecedentAndAllergyLinker` đối chiếu danh mục ICD-10 & `allergy_taxonomy.yaml`. | `comorbidities=["I10", "E11.9", "N18.3"]` (dùng để trừ báo động giả trong `unexplained_findings`), `allergies=["penicillin"]`. |
| **4. Thuốc đang uống ở nhà** (*"đang dùng Glucophage 850, Jardiance 25, Sintrom 4mg, Amlodipin 5mg"*) | `DrugNormalizer` (ánh xạ biệt dược $\to$ hoạt chất ATC + nhóm dược lý SADMANS / Chống đông / QT). | `active_medications` $\to$ kích hoạt bảng **Duyệt nhanh Tạm ngưng Thuốc nhà (`HOLD`)** và tính `PKTailEntry`. |

### 11.2. Tầng 2 (Phía Bác sĩ) — Ma trận 10 Chuyên khoa Khối Nội & 30 Hội chứng Tổ hợp (Zero-Cliff Multi-Specialty Coverage)

Thay vì đòi hỏi mỗi mã ICD-10 phải có 1 file code riêng, CarePulse phủ toàn bộ **10 chuyên khoa có luồng khám nhập chữ** bằng cách tổ hợp **30 Hội chứng Lâm sàng Cốt lõi (`SyndromeArchetype`)** với **6 Lớp Phanh Cơ quan (`OrganSafetyGuard`)**:

| Chuyên khoa Khối Nội / Đa khoa | Các Hội chứng Cốt lõi (`SyndromeArchetype`) được nhận diện từ chữ tự do | Gói CLS 3 Lý do & Phanh Cơ quan Tự động Kích hoạt |
|---|---|---|
| **1. Nội Hô hấp** | • Nhiễm khuẩn hô hấp dưới (CAP / HAP)<br>• Đợt cấp tắc nghẽn đường thở (COPD / Hen)<br>• Suy hô hấp cấp / Tràn dịch – Tràn khí màng phổi | • **Chấm điểm:** `CURB-65`, `PSI`, `SMART-COP`, `Anthonisen`.<br>• **CLS:** XQ ngực, Cấy đờm/máu trước KS, CRP/PCT, Khí máu động mạch (ABG).<br>• **Phanh:** Cảnh báo an thần gây ức chế hô hấp trên COPD tăng $\text{CO}_2$; chặn Beta-blocker không chọn lọc trên Hen. |
| **2. Nội Tim mạch** | • Đau ngực cấp / Hội chứng vành cấp (ACS)<br>• Suy tim cấp / Mạn mất bù (ADHF)<br>• Loạn nhịp (Rung nhĩ / Nhịp nhanh / QTc dài)<br>• Cơn Tăng huyết áp cấp cứu / Thuyên tắc phổi (PE) | • **Chấm điểm:** `Killip`, `NYHA`, `CHA2DS2-VASc`, `HAS-BLED`, `Wells`.<br>• **CLS:** ECG 12 chuyển đạo (đo QTc, ST), Troponin động học 0h–3h, NT-proBNP, Siêu âm tim (EF), D-Dimer.<br>• **Phanh:** Khóa truyền dịch nhanh & chặn NSAID/Corticoid khi suy tim; chặn thuốc kéo dài QT khi $\text{QTc} \ge 500\text{ ms}$. |
| **3. Nội Tiêu hóa – Gan mật** | • Xuất huyết tiêu hóa (Cao / Thấp)<br>• Đau bụng cấp / Viêm tụy cấp / Viêm đường mật<br>• Xơ gan mất bù (Cổ trướng, Não gan, Gan-thận)<br>• Viêm loét dạ dày – Trào ngược – Tiêu chảy cấp | • **Chấm điểm:** `Glasgow-Blatchford`, `Forrest`, `Child-Pugh`, `MELD`.<br>• **CLS:** CTM (Hb, Tiểu cầu), Nhóm máu, INR, AST/ALT/Bilirubin/Albumin, Amylase/Lipase, Siêu âm/CT bụng, Nội soi.<br>• **Phanh (`HepaticGuard`):** Khóa trần Paracetamol $\le 2\text{ g/ngày}$, chặn cứng NSAID, dừng chống đông/kháng tiểu cầu khi XHTH, tránh Morphin/Benzodiazepine gây hôn mê gan. |
| **4. Nội Thận – Tiết niệu & Điện giải** | • Tổn thương thận cấp (AKI) / Đợt cấp CKD<br>• Nhiễm khuẩn tiết niệu / Viêm thận bể thận<br>• Rối loạn điện giải nặng ($\text{K}^+, \text{Na}^+$, Toan chuyển hóa) | • **Chấm điểm:** `KDIGO AKI 3 nhánh`, `CKD-EPI eGFR`, `Cockcroft-Gault CrCl`.<br>• **CLS:** Creatinine/Urea động học, Điện giải đồ, Tổng phân tích & Cấy nước tiểu, Siêu âm hệ niệu.<br>• **Phanh (`RenalAKIGuard`):** Giữ 100% liều nạp KS giờ đầu khi sốc, chỉnh liều duy trì theo eGFR (QĐ 2147), `HOLD` nhóm SADMANS, chặn thuốc giữ Kali khi $\text{K}^+ > 5.0$. |
| **5. Nội tiết – Chuyển hóa** | • Cấp cứu tăng đường huyết (DKA / HHS)<br>• Hạ đường huyết cấp tính<br>• Đái tháo đường đa biến chứng (Hội chứng CKM)<br>• Nhiễm độc giáp / Cơn bão giáp / Suy thượng thận | • **CLS:** Đường huyết mao mạch & tĩnh mạch, HbA1c, Ceton máu/niệu, Khí máu & Khoảng trống Anion, Điện giải ($\text{K}^+$ trước khi truyền Insulin), TSH/FT4.<br>• **Phanh:** Không truyền Insulin khi $\text{K}^+ < 3.3\text{ mmol/L}$; tự động `HOLD` Metformin & SGLT2i khi bệnh cấp tính/nhịn ăn/cản quang. |
| **6. Nội Thần kinh – Đột quỵ** | • Đột quỵ cấp (Nhồi máu não / Xuất huyết não / TIA)<br>• Lú lẫn cấp / Mê sảng (Delirium) / Hôn mê<br>• Co giật / Động kinh / Viêm màng não cấp | • **Chấm điểm:** `Glasgow (GCS)`, `AVPU`, `CAM (Confusion Assessment)`.<br>• **CLS:** CT sọ não không cản quang khẩn (loại trừ xuất huyết trước khi dùng chống kết tập tiểu cầu/tiêu sợi huyết), Đường huyết tại giường (loại trừ hạ ĐH giả đột quỵ), Điện giải, Chọc dịch não tủy.<br>• **Phanh:** Cấm cho uống/ăn đường miệng khi chưa test nuốt (chống sặc); loại trừ cứng IV-to-PO đối với nhiễm trùng thần kinh trung ương (`G00–G06`). |
| **7. Cơ xương khớp – Lão khoa** | • Cơn Gút cấp / Viêm khớp nhiễm khuẩn<br>• Đau khớp mạn / Thoái hóa khớp trên nền đa bệnh lý<br>• Hội chứng Suy yếu Lão khoa & Đa thuốc ($\ge 5$ thuốc) | • **Chấm điểm:** `Beers / STOPP-START`, Tổng tải kháng Cholinergic (`ACB`), `Morse`, `Braden`.<br>• **CLS:** Acid uric, CRP, eGFR (trước khi kê Colchicine/NSAID), Chọc hút dịch khớp.<br>• **Phanh:** Chặn bẫy "Tam chứng suy thận" (*Triple Whammy*: bệnh nhân già đang uống thuốc HA + Lợi tiểu được kê thêm NSAID đau khớp); giảm liều Colchicine khi suy thận/dùng chung Macrolide. |
| **8. Truyền nhiễm – Nhiệt đới** | • Nhiễm khuẩn huyết & Sốc nhiễm khuẩn (Sepsis)<br>• Sốt xuất huyết Dengue (theo ngày bệnh N1–N7)<br>• Lao phổi / Nhiễm khuẩn đa kháng (MDR) | • **Chấm điểm:** `qSOFA`, `SOFA`, `Shock Index` ($\text{HR}/\text{SBP}$).<br>• **CLS:** Lactate máu, Cấy máu 2 vị trí trước KS, Công thức máu theo dõi $\text{Hct}$ & Tiểu cầu mỗi 6–12h (Dengue), NS1/IgM, AFB đờm / GeneXpert.<br>• **Phanh:** Tuyệt đối cấm Ibuprofen/Aspirin/tiêm bắp trên bệnh nhân nghi Sốt xuất huyết; nhắc gói *Hour-1 Bundle*. |
| **9. Huyết học – Ung bướu Nội** | • Sốt giảm bạch cầu hạt (`ANC < 0.5 G/L`)<br>• Thiếu máu nặng / Xuất huyết giảm tiểu cầu<br>• Quá liều thuốc chống đông (`INR > 4.0`) | • **CLS:** Công thức máu toàn phần, Hồng cầu lưới, Đông máu toàn bộ (PT/INR, aPTT, Fibrinogen), Nhóm máu & Phản ứng chéo.<br>• **Phanh:** Khóa cứng không cho xuống thang IV-to-PO khi `ANC < 0.5 G/L`; kích hoạt phác đồ Vitamin K1 / PCC khi quá liều Warfarin có chảy máu. |
| **10. Dị ứng – Miễn dịch – Da liễu** | • Phản vệ (Anaphylaxis độ I–IV)<br>• Dị ứng thuốc nặng (SJS / TEN / DRESS) | • **Phanh & Xử trí:** Ngừng ngay lập tức 100% thuốc nghi ngờ trên bảng MAR; hiển thị phác đồ Adrenalin tiêm bắp theo Thông tư 51/2017/TT-BYT; khóa vĩnh viễn nhóm kháng nguyên gây SJS/TEN trong hồ sơ dị ứng. |

### 11.3. Tầng 2 (Phía Điều dưỡng) — Động cơ Tổ hợp 12 Mô-đun Chăm sóc Cơ sở (`CompositionalNursingCareEngine`)

> **Phát hiện cốt lõi từ kiểm toán repo:** Hiện tại trong 21 quy trình của sách CP03 (`qt01` $\to$ `qt21`), mới có 3 quy trình (`qt01` COPD, `qt03` Suy tim, `qt04` Mạch vành) được số hóa thành 24 mã NANDA `[ĐÃ ĐO]`. Nếu chờ số hóa từng bệnh đơn lẻ thì khi gặp bệnh nhân Xơ gan, Viêm tụy, Sốt xuất huyết hay Thận mạn, Điều dưỡng sẽ không có kế hoạch chăm sóc!
>
> **Giải pháp Kiến trúc Chuẩn:** Điều dưỡng lâm sàng không chăm sóc theo tên bệnh ICD-10 đơn lẻ, mà chăm sóc theo **Đáp ứng Sinh lý, Triệu chứng, Thiết bị tại giường và Thuốc đang truyền**. Ta tổ chức toàn bộ thư viện NANDA-I / NIC / NOC và SOP CP03 thành **12 Mô-đun Chăm sóc Cơ sở (12 Compositional Nursing Modules)** tự động bật/tắt theo trạng thái bệnh nhân ở **BẤT KỲ KHOA NÀO**:

| Mô-đun Chăm sóc Điều dưỡng Cơ sở | Tín hiệu Kích hoạt Tự động (Từ chữ khám, Sinh hiệu, CLS, Y lệnh) | Bộ Đầu ra Tự động Sinh cho Điều dưỡng (MAR + Kế hoạch NANDA/NIC/NOC + Phiếu CS Mẫu 09) |
|---|---|---|
| **M1. Đường thở & Trao đổi khí**<br>*(NANDA 00030, 00031, 00032)* | Khó thở, ho đờm, $\text{SpO}_2 < 94\%$, $\text{RR} > 22$, thở oxy / HFNC / máy thở. | • **Task 24h:** Theo dõi $\text{SpO}_2$ & nhịp thở q2h–q4h, kê cao đầu $30\text{--}45^\circ$, vỗ rung/hút đờm.<br>• **SOP đính kèm:** Quy trình liệu pháp oxy & hút đờm kín. |
| **M2. Huyết động & Tưới máu mô**<br>*(NANDA 00029, 00200, 00240)* | $\text{SBP} < 90$ hoặc $> 160$, $\text{HR} > 100$, $\text{Shock Index} \ge 0.9$, đau ngực, suy tim, dùng vận mạch/hạ áp IV. | • **Task 24h:** Theo dõi mạch, HA q1h–q4h, đánh giá chi ấm/ẩm, thời gian đổ đầy mao mạch (CRT).<br>• **Phanh MAR:** Kiểm tra HA & mạch trước khi cho uống/tiêm thuốc hạ áp hoặc Digoxin. |
| **M3. Nguy cơ Chảy máu & Đông máu**<br>*(NANDA 00206)* | Đang dùng Warfarin/Heparin/DOAC/DAPT, $\text{INR} > 1.5$, Tiểu cầu $< 100$, nôn máu/phân đen, sốt xuất huyết. | • **Task 24h:** Theo dõi dấu hiệu xuất huyết da/niêm mạc/chân răng/phân/nước tiểu mỗi ca trực; hạn chế tiêm bắp.<br>• **Phanh MAR:** Tự động bật **`AUTO_HOLD_DOSE`** trên cữ chống đông khi $\text{INR} > 4.0$ hoặc đang chảy máu cấp. |
| **M4. Cân bằng Dịch, Điện giải & Thận**<br>*(AKI / Phù / Mất nước)* | Suy thận/AKI, suy tim, xơ gan cổ trướng, tiêu chảy/nôn, truyền dịch, dùng lợi tiểu, đặt Sonde Foley. | • **Task 24h:** Tổng kết Bilan dịch vào – ra 24h, cân nặng mỗi sáng; theo dõi nước tiểu Foley kèm **ngưỡng cá thể hóa $< 0.5 \times \text{weight\_kg}\text{ mL/giờ}$**.<br>• **Phanh MAR:** Cảnh báo nếu Kali máu $> 5.5$ mà trong y lệnh còn KCl/Spironolactone. |
| **M5. Kiểm soát Đường huyết & Dinh dưỡng**<br>*(NANDA 00179)* | Đái tháo đường, dùng Insulin/Corticoid, vừa `HOLD` thuốc ĐTĐ uống, nhịn ăn (NPO). | • **Task 24h:** Bấm đường huyết mao mạch tại giường trước ăn / q4h–q6h (khi NPO); nhận biết sớm vã mồ hôi, run tay do hạ ĐH.<br>• **Phanh MAR:** High-Alert Double Check 2 điều dưỡng khi tiêm Insulin; cảnh báo nguy cơ hạ ĐH nếu BN bỏ ăn mà vẫn tiêm đủ liều Insulin nhanh. |
| **M6. Thân nhiệt, Nhiễm khuẩn & Cách ly**<br>*(NANDA 00007 + CP03 KSNK)* | Sốt $\ge 38.0^\circ\text{C}$, hạ thân nhiệt $< 36.0^\circ\text{C}$, đang dùng kháng sinh, cấy ra vi khuẩn đa kháng (MDR) / Lao. | • **Task 24h:** Đo nhiệt độ q4h, chườm ấm/nới rộng quần áo; **Ràng buộc lấy 2 chai cấy máu trước mũi kháng sinh đầu tiên ($< 45\text{p}$)**.<br>• **Thẻ Đầu giường:** Tự động bật biểu ngữ **Cách ly Tiếp xúc / Giọt bắn / Không khí** theo chuẩn `GL-KSNK-01`. |
| **M7. Thần kinh, Tri giác & Phòng Hít sặc**<br>*(NANDA 00039)* | Đột quỵ, $\text{GCS} < 15$, lơ mơ (`AVPU != A`), nôn ói nhiều, rối loạn nuốt, đặt Sonde dạ dày. | • **Task 24h:** Đánh giá GCS/đồng tử mỗi ca; tư thế đầu cao nghiêng bên khi nôn; kiểm tra dịch tồn dư dạ dày trước khi bơm thức ăn qua sonde. |
| **M8. Phòng ngừa Té ngã & Mê sảng Lão khoa**<br>*(Morse $\ge 45$ / CAM)* | Tuổi $\ge 65$, $\text{Morse} \ge 45$, chóng mặt, hạ HA tư thế, dùng thuốc an thần/lợi tiểu ban đêm. | • **Task 24h:** Nâng chấn song giường 2 bên, khóa bánh xe giường, hỗ trợ đi vệ sinh, đánh giá mê sảng CAM mỗi ca tối. |
| **M9. Toàn vẹn Da & Phòng Loét tỳ đè**<br>*(NANDA 00047, 00085 — Braden $\le 14$)* | Nằm bất động, liệt, hôn mê, suy kiệt, phù to, $\text{Braden} \le 14$. | • **Task 24h:** Xoay trở thay đổi tư thế mỗi 2 giờ, đệm chống loét, giữ khô da vùng cùng cụt – gót chân. |
| **M10. Quản lý Đau & Sự Thoải mái**<br>*(NANDA 00214 — VAS $\ge 4$)* | Điểm đau $\text{VAS} \ge 4$ (đau bụng, đau ngực, đau khớp, đau vết mổ). | • **Task 24h:** Đánh giá lại điểm đau VAS sau $30\text{--}60\text{ phút}$ dùng thuốc giảm đau; theo dõi nhịp thở & độ an thần nếu dùng Opioid (High-Alert). |
| **M11. An toàn Đường truyền & Thiết bị Xâm lấn**<br>*(Y-Site + VIP Score + CVC/Foley)* | Mọi ca có đường truyền tĩnh mạch ngoại vi, CVC, Sonde tiểu, ống dẫn lưu. | • **Task 24h:** Kiểm tra tương kỵ **Y-Site** ngay dưới mỗi dòng thuốc IV; đánh giá điểm viêm tĩnh mạch **VIP** mỗi ca; nhắc thời hạn thay kim luồn (72–96h). |
| **M12. Tâm lý, Giáo dục Sức khỏe & Chuẩn bị Ra viện**<br>*(NANDA 00146, 00126, 00276)* | Mọi ca nội trú và ngoại trú từ lúc vào viện đến lúc chuẩn bị xuất viện. | • **Task 24h:** Giải thích phác đồ giảm lo âu; hướng dẫn cách dùng thuốc tại nhà theo **Tờ dặn dò 4 buổi** và 5 dấu hiệu cờ đỏ tái khám ngay. |

### 11.4. Luồng Phối hợp Khép kín Bác sĩ $\leftrightarrow$ Điều dưỡng trên Một Ca Đa Khoa Nhập Chữ

Nhờ kiến trúc tổ hợp này, khi một ca bệnh bất kỳ ở bất kỳ khoa Nội/Đa khoa nào được nhập vào bằng chữ tự do, **cả Bác sĩ và Điều dưỡng đều nhận được bộ công cụ hoàn chỉnh 100% mà không bao giờ bị trống dữ liệu**:

1. **Bước 1 (Nhập chữ 1 lần tại $T_0$):** Bác sĩ hoặc Điều dưỡng nhập/đồng bộ đoạn chữ khám bệnh & sinh hiệu.
2. **Bước 2 (Tự động Tổ hợp cho Bác sĩ trong $< 50\text{ ms}$):**
   - `NarrativeClinicalIntakeEngine` trích xuất triệu chứng (+)/(-), sinh hiệu, CLS trong chữ, tiền sử và thuốc nhà.
   - `SyndromeAndSpecialtyComposer` kích hoạt các Hội chứng liên quan (ví dụ: *XHTH cao + Xơ gan + AKI*), dựng bảng **Pro / Con**, đề xuất **Gói CLS 3 lý do**, kích hoạt **Lưới Phanh Cơ quan** (`HepaticGuard`, `RenalAKIGuard`, `BleedingGuard`), dựng bảng **Tạm ngưng thuốc nhà (`HOLD`)** và đề xuất phương án điều trị.
3. **Bước 3 (Bác sĩ Ký 1 chạm $\to$ Phân bổ Tức thì sang Điều dưỡng):**
   - Ngay khi Bác sĩ ký gói CLS và Y lệnh thuốc (`OFFICIAL`), hệ thống tự động sinh cho Điều dưỡng:
     - **Lịch lấy mẫu CLS tiền phân tích** (cấy máu trước kháng sinh, nhịn ăn trước nội soi).
     - **Lịch MAR 24h theo cữ giờ** kèm kiểm tra **5 Đúng**, **High-Alert Double Check** và cảnh báo **Tương kỵ Y-Site** tại giường.
     - **Kế hoạch chăm sóc NANDA-I / NIC / NOC** lắp ghép tự động từ 12 Mô-đun cơ sở khớp với các hội chứng, sinh hiệu và thuốc đang chạy của bệnh nhân (kèm bộ lọc `authority_rules.yaml` tự động tách các đề xuất `ORDER_REQUIRED` gửi ngược lại Bác sĩ duyệt).
     - **Bản nháp Phiếu Chăm sóc (Mẫu 09/BV-01 / TT 32)** điền sẵn 2 cột *"Theo dõi diễn biến"* và *"Thực hiện y lệnh / chăm sóc"* từ dữ liệu thật 100% bằng code.
4. **Bước 4 (Vòng lặp Diễn tiến & CLS mới $T_1 \dots T_k$):**
   - Mỗi khi Điều dưỡng nhập sinh hiệu/nước tiểu/diễn biến chữ mới hoặc LIS/RIS trả kết quả CLS mới $\to$ `ParaclinicalImpactDispatcher` cập nhật đồng thời `OrderDiff` cho Bác sĩ và `MAR Diff / AUTO_HOLD_DOSE` cho Điều dưỡng cho tới khi xuất viện.


