# CAREPULSE — KIẾN TRÚC SẢN PHẨM & HỆ THỐNG TOÀN DIỆN (PITCHING)

> **Định vị sản phẩm:** **CarePulse — Trợ lý Lâm sàng Đa tác nhân Neo theo Từng Người bệnh (*System of Intelligence Overlay*)**  
> **Giá trị cốt lõi:** Đứng **bên trên** hệ thống HIS sẵn có của bệnh viện để hỗ trợ trọn vẹn **Bác sĩ – Dược sĩ Lâm sàng – Điều dưỡng** từ tiếp nhận, xử lý cận lâm sàng 5 khối, soạn y lệnh gắn kho dược & BHYT, lập lịch điều dưỡng 24h đến chuyển khoa và xuất viện — theo nguyên tắc **"AI Soạn thảo · Phanh Tiền định Khóa Rủi ro · Chuyên gia Y tế Ký Chốt"**.

---

## 1. BÀI TOÁN THỰC TẾ TẠI BỆNH VIỆN & CÁCH CAREPULSE GIẢI QUYẾT

| Nỗi đau tại bệnh viện | Hạn chế của HIS cũ & Chatbot AI thông thường | Cách CarePulse giải quyết |
|---|---|---|
| **Bác sĩ quá tải với ca đa bệnh nền** | Bệnh nhân cao tuổi mang 3–5 bệnh kèm 6–10 thuốc từ viện khác; dễ sót tương tác thuốc hoặc chỉnh liều theo `eGFR` / `QTc`. | Hợp nhất **1 hồ sơ sự thật** gồm bệnh nền + **thuốc ngoại viện** + chỉ số thận/tim, gợi ý phác đồ đa phương án và cảnh báo tương tác ngay khi kê. |
| **Cận lâm sàng (CLS) rời rạc & dễ nhiễu** | Xét nghiệm, X-quang, ECG, vi sinh nằm tách rời; dễ nhầm kết quả bị **thuốc gây nhiễu** hoặc kết quả cũ đã hết hiệu lực. | Gom toàn bộ CLS thành **5 Khối chuẩn hóa**; tự động bắt nhiễu thuốc–xét nghiệm (*Double-Fault*) và đánh dấu xét nghiệm hết hiệu lực sau tiêm thuốc (*MAR Decay*). |
| **Đứt gãy Bác sĩ → Kho Dược → Điều dưỡng** | Kê đơn xong mới vướng chống chỉ định/BHYT; Điều dưỡng mất nhiều giờ dịch y lệnh thành lịch phát thuốc và phiếu chăm sóc. | Vòng khép kín **BS – DS – ĐD (`GATE_4`)**: quét DDI/BHYT ngay lúc soạn, tự sinh lịch tiêm truyền MAR 24h có khóa an toàn và nháp Phiếu chăm sóc Mẫu 37/BV2. |
| **Không thể thay HIS & Rào cản bảo mật PHI** | Bệnh viện không thể đập bỏ HIS đang chạy và không được gửi tên tuổi/CCCD bệnh nhân ra API AI bên ngoài. | Chỉ đọc từ HIS qua **3 Read-Only Views** / HL7 FHIR R4; tự động **khử sạch PHI** tại Airlock; mỗi bệnh viện mới chỉ cần nạp **3 tệp Overlay**. |

---

## 2. TOÀN CẢNH SẢN PHẨM: HÀNH TRÌNH NGƯỜI DÙNG & CÁC MÀN HÌNH CHÍNH

CarePulse vận hành trên **một Giao diện Hợp nhất Đa vai trò** (`React 19 · TypeScript · Tailwind CSS · Assistant-UI`). Cả 3 vai (**Bác sĩ · Dược sĩ · Điều dưỡng**) dùng chung một hồ sơ ca bệnh nhưng thấy đúng đầu việc chuyên môn của mình.

```mermaid
flowchart LR
    P["Người bệnh<br/>(Ngoại trú / Nội trú / Chuyển khoa)"] --> M1["1. Bảng Điều phối Khoa<br/>(PatientPicker)"]
    M1 --> M2["2. Tab 1: Tổng quan & CLS 5 Khối<br/>(Overview & ClsWorkspace)"]
    M2 --> M3["3. Tab 2: Y lệnh & Soát Thuốc<br/>(Orders & GATE_4 BS+DS)"]
    M3 --> M4["4. Tab 3: MAR 24h & Điều dưỡng<br/>(NANDA/NIC/NOC & Mẫu 37/BV2)"]
    M4 --> D1{"Diễn biến mới trong ngày"}
    D1 -->|"CLS bất thường / Chuyển khoa"| M2
    D1 -->|"Ổn định: Xuống thang IV sang PO"| M4
    D1 -->|"Đủ điều kiện ra viện"| M5["5. Xuất viện GATE_5<br/>(Bệnh án 01/BV-BYT & 5 Cờ Đỏ)"]
    AI["Trợ lý Chat AI Đa vai<br/>(Mở dạng Drawer trên mọi tab)"] -.-> M2
    AI -.-> M3
    AI -.-> M4
```

### Chi tiết Từng Màn hình & Tính năng Người dùng Chạm Tới

#### A. Bảng Điều phối Khoa Phòng ([PatientPicker.tsx](../frontend/src/pages/PatientPicker.tsx))
- Quản lý danh sách bệnh nhân toàn khoa (**`110` ca bệnh mẫu đa khoa** trong môi trường sandbox), hiển thị ngay các bộ đếm cảnh báo: **Chặn đỏ (Cần xử lý gấp)** · **Ngoại lệ Dược** · **Chờ duyệt / Nháp** · **Ổn định**.
- Cho phép lọc nhanh theo **`9+1` Hệ Cơ Quan** (*Hô hấp, Tim mạch, Thận–Tiết niệu, Tiêu hóa–Gan mật, Nội tiết–Chuyển hóa, Nhiễm trùng–Huyết, Thần kinh, Sản–Phụ khoa, Cơ xương khớp, Khác*), tìm theo mã ICD-10, số giường hoặc dị ứng.

#### B. Tab 1 — Tổng quan, Chẩn đoán & Cận lâm sàng 5 Khối ([Overview.tsx](../frontend/src/ward/Overview.tsx), [ClsWorkspace.tsx](../frontend/src/ward/cls/ClsWorkspace.tsx))
- **Bức tranh Ca bệnh Toàn diện:** Sinh hiệu, chế độ Nội trú/Ngoại trú, bệnh nền và **thuốc người bệnh tự uống từ bệnh viện khác (`external_context`)**, dị ứng kèm phân loại mức độ phản ứng.
- **Suy luận Lâm sàng Tự động:** Phân giải mã bệnh ICD-10 theo **3 tầng (`74.260` mã WHO)**, tự chấm `CURB-65`, `qSOFA`, phát hiện tăng vọt Creatinine **KDIGO AKI**, cảnh báo sớm (`Early Warning` Tier B), bắt vòng xoáy kê đơn (*Prescribing Cascade*) và nút **Chuyển khoa SBAR** khi có biến cố vượt chuyên khoa.
- **Khu Cận Lâm Sàng 5 Khối Chuyên biệt:**
  1. *Sinh hóa & Huyết học:* Đối chiếu xu hướng 2 mốc thời gian (`ΔLab`), phân ngưỡng lỗi nhập liệu và ngưỡng hoảng loạn.
  2. *Chẩn đoán Hình ảnh:* X-quang, CT, MRI, Siêu âm — hợp nhất kết quả RIS với lớp đọc AI hình ảnh (`MedicalCV`).
  3. *Thăm dò Chức năng:* ECG (tự bắt kéo dài `QTc ≥ 500 ms`), Siêu âm tim (`LVEF`), Spirometry, Nội soi.
  4. *Vi sinh & Kháng sinh đồ:* Hiển thị kết quả `MicrobiologyAST` (Nhạy/Kháng/MIC) đối chiếu với **kháng sinh đồ nội viện (`WISCA`)**.
  5. *Nước tiểu & Dịch sinh học:* Cặn lắng, protein niệu, khí máu, dịch màng phổi phục vụ chẩn đoán đa khoa.
- **Giả lập Diễn biến CLS ([ClsSimulationModal.tsx](../frontend/src/ward/ClsSimulationModal.tsx)):** Đẩy thử kết quả CLS mới ngay trong buổi demo để thấy AI chuyển hướng chẩn đoán (*Diagnostic Pivot*) và bật cảnh báo theo thời gian thực.

#### C. Tab 2 — Y lệnh & An toàn Thuốc (`GATE_4`) ([Orders.tsx](../frontend/src/ward/Orders.tsx))
- **3 Phương án Phác đồ Chọn Nhanh (`Apply Regimen`):** *(1) Đầu tay Chuẩn Bộ Y tế*, *(2) Bảo tồn Thận & Tối giản Đa thuốc*, *(3) Hồi sức Cấp cứu hoặc Xuống thang Đường uống (`IV-to-PO`)*.
- **Kiểm tra An toàn Thời gian Thực khi Kê Đơn:** Tự động soát **thiếu CLS tiên quyết** (`PrerequisiteOrderChecker` — ví dụ thiếu Creatinine/ECG/cấy máu trước thuốc), chặn **tương tác DDI** (`QĐ 5948` + `DDInter`), chỉnh liều **`eGFR/CrCl`**, **dị ứng chéo**, **thai kỳ & cho con bú (`LactMed`)**, và **`QTc ≥ 500 ms`**.
- **Ký số Đồng thuận 2 Chiều & Cấp cứu:** Bác sĩ (`doctor_order`) và Dược sĩ (`doctor_drug`) xác nhận độc lập trên từng dòng (hễ Bác sĩ sửa thuốc → tự động đặt lại ô xác nhận của Dược sĩ). Tình huống tối khẩn bật **`STAT Break-the-Glass`** (`< 300 ms`), tự động tạo phiếu hậu kiểm Dược (`403` cấm Dược sĩ bấm thay Bác sĩ).
- **Xuất FHIR R4 & In Biểu mẫu Chuẩn BYT ([PrintTemplates.tsx](../frontend/src/ward/PrintTemplates.tsx)):** Xuất Bundle chuẩn HL7 FHIR R4 và in đơn thuốc / phiếu y lệnh.

#### D. Tab 3 — MAR 24h, Kế hoạch Chăm sóc & Phiếu Điều dưỡng (`GATE_6`) ([UnifiedNursing.tsx](../frontend/src/ward/UnifiedNursing.tsx), [NursingPlan.tsx](../frontend/src/ward/NursingPlan.tsx), [NoteSheet.tsx](../frontend/src/ward/NoteSheet.tsx))
- **Lịch Thực hiện Thuốc 24 Giờ (MAR):** Chia cữ tự động (`08:00/20:00`, Warfarin `18:00`, rút máu TDM `06:00`, chăm sóc catheter CVC `q8h`, sonde Foley `q12h`). **Khóa cứng tác vụ thuốc** cho tới khi phiếu đạt `OFFICIAL` tại `GATE_4`; tự gắn cờ **đối kiểm 2 điều dưỡng độc lập** (JCI IPSG 3) với thuốc High-Alert và cảnh báo **tương kỵ Y-site Ceftriaxone–Canxi** (chặn cứng ở trẻ sơ sinh ≤ 28 ngày).
- **Kế hoạch `NANDA-I · NIC · NOC` & Đề nghị Gửi Bác sĩ:** Ánh xạ từ mã bệnh sang bộ quy trình chuẩn `CP03`; cho phép Điều dưỡng gửi Đề nghị Bổ sung Chỉ định thẳng sang màn hình Bác sĩ.
- **Soạn Nháp Phiếu Theo dõi & Chăm sóc (TT 32/2023 · Mẫu 37/BV2 – 38/BV2):** Tự tổng hợp sinh hiệu, cảnh báo, y lệnh đã thực hiện và hành động chăm sóc để Điều dưỡng rà soát và ký.

#### E. Tab 4 — Nhật ký, Kill-Switch, Xuất viện (`GATE_5`) & Chatbox AI Hợp nhất
- **Nhật ký Bất biến & Kill-Switch ([Activity.tsx](../frontend/src/ward/Activity.tsx), [KillSwitchModal.tsx](../frontend/src/ward/KillSwitchModal.tsx)):** Ghi vết kiểm toán mọi hành động; trưởng khoa/QLCL có thể bật tắt nóng từng cơ chế AI chỉ bằng một công tắc.
- **Xuất viện (`GATE_5`):** Một chạm tạo Tổng kết bệnh án (Mẫu `01/BV-BYT`), đơn ngoại trú về nhà và **5 Dấu hiệu Cờ Đỏ** dặn dò thân nhân.
- **Chatbox AI Đa vai (`SlideDrawer` + SSE Streaming):** Tự điều chỉnh câu trả lời theo vai Bác sĩ / Dược sĩ / Điều dưỡng, tự khử PHI trước khi gọi LLM và đính kèm nguồn trích dẫn (`QĐ 2147`, `QĐ 5631`, `QĐ 5948`, `TT 20/2022 BHYT`, `CP03`).

---

## 3. GIÁ TRỊ MANG LẠI CHO TỪNG NHÓM NGƯỜI DÙNG

| Vai trò | CarePulse giải quyết việc gì mỗi ngày? | Hiệu quả cốt lõi |
|---|---|---|
| **Bác sĩ Điều trị** | Gom CLS 5 khối + thuốc ngoại viện; tính thang điểm nguy cơ; gợi ý 3 phương án điều trị & chỉ định chuyển khoa SBAR; soạn sẵn bệnh án xuất viện `01/BV-BYT`. | Giảm gánh nặng tra cứu đa chuyên khoa, giảm bỏ sót diễn biến CLS và rút ngắn thời gian hoàn thiện bệnh án. |
| **Dược sĩ Lâm sàng** | Quét 100% y lệnh qua `QĐ 5948` (`633` cặp), `DDInter` (`320.574` cặp), `LactMed` (`410` chuyên khảo), `eGFR/CrCl`, BHYT TT 20/2022 (`4.148` dòng); tách riêng danh sách *Ngoại lệ Dược*. | Từ "duyệt mù thủ công từng toa" sang **quản trị rủi ro theo ngoại lệ**, không lọt tương tác nguy hiểm. |
| **Điều dưỡng Bệnh phòng** | Nhận sẵn lịch MAR 24h (khóa an toàn theo `GATE_4`), đối kiểm High-Alert, cảnh báo Y-site, kế hoạch `NANDA-NIC-NOC` và nháp Phiếu `37/BV2–38/BV2`. | Giảm sai sót cấp phát thuốc tại giường, tiết kiệm đáng kể thời gian ghi chép giấy tờ cuối ca. |
| **Ban Giám đốc & QLCL** | Áp dụng Zero-PHI Airlock, sổ kiểm toán SQLite chống sửa/xóa, Shadow Mode trước khi bật AI lâm sàng mới (`≥ 500` ca, `AUC ≥ 0.80`) và Kill-Switch tức thì. | AI **kiểm soát được, giải trình được khi thanh tra BHYT**, không làm gián đoạn HIS hiện hữu. |

---

## 4. KIẾN TRÚC KỸ THUẬT & BẢN ĐỒ DỮ LIỆU 4 TRỤ CỘT

### 4.1. Kiến trúc 4 Tầng Hệ thống (Clean & Hexagonal OOP Design)
CarePulse tách biệt hoàn toàn Giao diện Web (`React 19`), API (`FastAPI` với `12` router mounts / hơn `60` endpoints REST + FHIR R4 + CDS Hooks), Lõi Nghiệp vụ & Đa tác nhân (`core/`), và Hạ tầng Tri thức/AI.

```mermaid
flowchart TB
    subgraph L1 ["TẦNG 1: GIAO DIỆN & CỔNG API"]
        UI["React 19 · TypeScript · Vite 6 · Assistant-UI"]
        API["FastAPI (12 Router Mounts): ward · chat · safety · encounters · workflow · care_plans · kg · events · nlp · nurse · pharmacist"]
    end

    subgraph L2 ["TẦNG 2: ĐIỀU PHỐI ĐA TÁC NHÂN (core/agents/)"]
        PIPE["AgentPipeline Interceptors<br/>Sanitization → SafetyGrid → Provenance → AuditLog"]
        AG["8 Clinical Agents + 5 CLS Block Builders + TurnEngine + Council<br/>(Diagnostic · OrderBuilder · NursingPlanner · DeltaMonitoring · Discharge · CareNoteDrafter · Conformal · Cascade)"]
    end

    subgraph L3 ["TẦNG 3: MIỀN LÂM SÀNG TÁCH LY (core/domain & clinical_domains/)"]
        DOM["Domain Entities & Ports (Encounter · UnifiedParaclinicalDTO · DerivedTimeline · Gates)"]
        CLIN["doctor/ (Scoring · ICD-10 3 tầng) · pharmacy/ (SafetyGrid · DDI · eGFR · BHYT) · nursing/ (MAR 24h · 5 Đúng · CP03)"]
    end

    subgraph L4 ["TẦNG 4: TRI THỨC, VECTOR, LLM & LƯU TRỮ"]
        KG["NetworkX Knowledge Graph<br/>2.092 nodes · 4.884 edges (từ 124 tệp knowledge/)"]
        VEC["Unified Qdrant Dual-Vector<br/>Dense 384 + Sparse BM25 (5.091 gold chunks)"]
        LLM["Zero-PHI LLM Gateway + Verifier V0–V7<br/>OpenRouter / Gemini / OpenAI / Anthropic / NIM"]
        DB["ThinAIStore (Trigger Cấm Sửa/Xóa · Proposals TTL) & Formulary / DDInter / Compiled KB"]
    end

    UI --> API
    API --> PIPE
    PIPE --> AG
    AG --> DOM
    AG --> CLIN
    CLIN --> KG
    CLIN --> VEC
    AG --> LLM
    LLM --> DB
```

### 4.2. Phân hóa Rạch ròi 4 Vùng Dữ liệu (Chống Rác RAG & Bảo vệ PHI)

| Trụ cột Dữ liệu | Thư mục & Quy mô | Chứa gì bên trong? | Nguyên tắc An toàn Bất biến |
|---|---|---|---|
| **1. Patient & HIS Runtime** | `data/patients/` (`2.9 MB`) + `HisStagingAdapter` | `110` ca mẫu sandbox (`clinical_cases.json`), `patients.db`, `ward_state.db`, và 3 Read-Only Views HIS thật. | Dữ liệu bệnh nhân ở lại HIS; đi qua `PIIRedactor` khử PHI trước mọi kết nối ra ngoài. |
| **2. Curated KG (SSOT)** | `knowledge/` (`1.8 MB`, `124` tệp Git) | `22` Gold Disease Cards, `52` Order Sets, `7` Specialty Packs, `11` nhóm chống chỉ định, `410` chuyên khảo LactMed, quy trình CP03, overlay từng bệnh viện (`3` tệp). | **100% con người duyệt**, ép trần **< 2.0 MB**, **0 MD5 trùng lặp**, **100% `source_id` hợp lệ** (`Contract 1, 2, 11, 12`). |
| **3. AI Data & Artifacts** | `data/` (`181 MB`) + `models/` | Tách 5 lớp: `*/bronze/` (thô) → `*/gold/` (`5.091` chunks) & `*/lookup/` (`ddinter.sqlite` `320.574` cặp, `bhyt` `4.148` dòng, `formulary.db` `107` thuốc) + `nurse/templates/` + `compiled_kb/` (`qd5948_drug_map.json` SHA-256, `icd10_who.json` `74.260` mã) → `vector_store/qdrant_local/` (`38 MB`) → `thin_ai_state.db` (`6.1 MB`) + `models/registry.yaml`. | **Cấm AI runtime đọc `bronze/`**; `vector_store` và `compiled_kb` build lại được 100%; `ai_audit_events` & `clinical_events` **khóa trigger cấm sửa/xóa**; `ai_proposals` tự xóa theo TTL sau xuất viện. |
| **4. Offline Datasets & Evals** | `datasets/` (`1.9 GB`) + `evals/` (`84 KB`) | `MIMIC-IV Demo`, `DDXPlus`, `PrimeKG`, `Synthea`, `ViMedNER`, `LactMed`, `WHO ICD-10` + `evals/rd_lab/` & `vinmec_shadow_mode.py`. | **Cách ly tuyệt đối:** Contract 11 cấm mọi mã Python trong `core/` đọc trực tiếp `datasets/benchmarks/` lúc khám bệnh. |

---

## 5. BA CÔNG NGHỆ R&D LÕI & BẰNG CHỨNG KIỂM CHỨNG

### 5.1. Cơ chế Bảo chứng 5 Lớp (Không Cho Phép Sai Lệch)
1. **Zero-PHI Airlock & Prompt Guard:** Lọc sạch định danh bệnh nhân và mẫu tấn công prompt trước khi gọi LLM.
2. **Phanh An toàn Tiền định (`DeterministicSafetyGrid`):** Kiểm tra DDI, chỉnh liều `eGFR/CrCl`, dị ứng chéo, `LactMed`, `Y-site`, bệnh nền bằng thuật toán cố định; LLM **không có quyền ghi đè hay hạ bậc cảnh báo đỏ**.
3. **Prerequisite Guard:** Tự động phát hiện thiếu CLS bắt buộc trước thuốc ngay tại điểm thêm dòng y lệnh (`POST /orders/lines`).
4. **4 Cổng Duyệt Con Người (`GATE_3` · `GATE_4` · `GATE_6` · `GATE_5`):** Chỉ khi Bác sĩ / Dược sĩ ký xác nhận thì y lệnh và tác vụ thuốc Điều dưỡng mới mở khóa thi hành.
5. **Quản trị ML `TIER_B_ADVISORY` ([models/registry.yaml](../models/registry.yaml)):** `lgbm_aki_sepsis_v1` đang `ACTIVE`; các mô hình hình ảnh/tín hiệu (`VinDr-CXR`, `ECG 1D-ResNet`, `CT Brain nnU-Net`, `Endoscopy YOLO`) chạy chế độ **`SHADOW`** — bắt buộc đạt **≥ 500 ca nội viện** và **`AUC ≥ 0.80`** mới được mở ra UI.

### 5.2. Số liệu Đo đạc Thực tế từ Mã nguồn & Benchmark

| Hạng mục Kiểm chứng | Tập Dữ liệu / Phạm vi | Kết quả Đo được |
|---|---|---|
| **Double-Fault Drug-Lab & MAR Decay** | `MIMIC-IV Demo` (`251` lượt nhập viện, `5.041` biến cố lab bất thường) | Quét **`184`** cặp thuốc–xét nghiệm nhiễu chéo & bắt được **`66 / 466`** kết quả XN đã hết hiệu lực sau can thiệp thuốc (`STALE_BY_INTERVENTION`). |
| **Hierarchical Mondrian Conformal Gate** | `DDXPlus` (`1.000` hiệu chuẩn / `1.000` kiểm thử) | Độ phủ thực nghiệm đạt **`93.7%`** (vượt chuẩn mục tiêu **`90.0%`**); gộp phân cấp nhóm bệnh hiếm **`36.5%`**; giữ nguyên **`100%`** lớp Safety Lane 1. |
| **ClaimPlan Determinism** | Chạy lặp **`20`** lần liên tiếp (`13` facts) | **`1` mã hash duy nhất (`100%` ổn định tái lập)**. |
| **Kiểm thử Tự động & Kiến trúc AST** | Toàn repo (`82` file test, gồm `27` AST Contract Tests) + Frontend Build | **`677 passed`** (`0 failed`, `0 skipped`); `vite build` đạt **`0` lỗi TypeScript**. |

---

## 6. TOÀN BỘ HỆ THỐNG CHUẨN CỦA SẢN PHẨM (CLINICAL · REGULATORY · DATA · ENGINEERING)

Mọi luồng nghiệp vụ, cảnh báo an toàn và biểu mẫu của CarePulse không tự chế mà bám chặt **5 hệ quy chuẩn chính thức** (đã đăng ký tại [sources.yaml](../knowledge/shared_standards/sources.yaml) và [registry.yaml](../knowledge/registry.yaml)):

| Nhóm Chuẩn | Các Bộ Quy Chuẩn Cụ Thể Đã Tích Hợp | Vai Trò Thực Tế Trong Sản Phẩm |
|---|---|---|
| **1. Pháp lý & Phác đồ Bộ Y tế VN** | • **Luật KBCB 2023 & TT 32/2023/TT-BYT**<br/>• **TT 23/2011/TT-BYT** (11 tiêu chí duyệt đơn & 5 Đúng)<br/>• **TT 52/2017/TT-BYT** (Kê đơn ngoại trú)<br/>• **TT 20/2022/TT-BYT** (`4.148` dòng BHYT)<br/>• **QĐ 5948/QĐ-BYT** (`633` cặp CCD, `255` thuốc)<br/>• **QĐ 5631/QĐ-BYT** (Quản lý kháng sinh AMS)<br/>• **Dược thư QGVN (2022)** + Phác đồ BYT (`QĐ 2147/4815` CAP, `QĐ 2874` COPD, `QĐ 1857` Suy tim, `QĐ 3959` HSCC, `QĐ 3584`, `5481`, `2162`, `6173`, `361`...) | Tự động xuất đúng Mẫu Tổng kết bệnh án `01/BV-BYT`, Phiếu Chăm sóc `37/BV2–38/BV2 (MS: 09/BV-01)`, soát BHYT và phác đồ điều trị chuẩn Việt Nam. |
| **2. Lâm sàng & An toàn Quốc tế** | • **JCI IPSG 1–3** & bàn giao **SBAR**<br/>• **ISMP Acute Care 2024** (`High-Alert`, `LASA`, `Error-Prone`)<br/>• **KDIGO** (AKI 2012 & CKD 2024 `eGFR G1–G5`)<br/>• **IDSA/ATS 2019** · **GOLD 2024** · **ESC 2022** · **VNHA 2022**<br/>• **NIH LactMed** (`410` chuyên khảo) & **DDInter 2.0** (`320.574` cặp)<br/>• **NANDA-I · NIC · NOC** (`CP03` điều dưỡng) | Bắt buộc đối kiểm 2 điều dưỡng độc lập cho High-Alert, cảnh báo LASA/QTc/Sữa mẹ/Thận, lập kế hoạch chăm sóc và chuyển khoa chuẩn hóa. |
| **3. Liên thông HIS & Mã hóa Y khoa** | • **HL7 FHIR R4** (`fhirpy`, 2 chiều Encounter ↔ Bundle)<br/>• **CDS Hooks 2.0** (`order-select`, phản hồi `< 100 ms`)<br/>• **WHO ICD-10 (2019-VN)** (`74.260` mã, `21` chương)<br/>• **LOINC 2.74** (`LOINCCanonicalResolver` 2 chiều)<br/>• **WHO ATC** (Mã hoạt chất nối KG ↔ Kho Dược ↔ BHYT)<br/>• **WISCA** (Kháng sinh đồ nội viện + Wilson 95% CI) | Đứng trên mọi HIS sẵn có, dịch mượt mọi tên XN/thuốc nội bộ của từng viện sang chuẩn quốc tế để tái sử dụng 98% tri thức lõi. |
| **4. Bảo mật & Quản trị AI** | • **Zero-PHI Airlock** (`PIIRedactor` + `PromptGuard`)<br/>• **Append-Only Audit** (`ai_audit_events` & `clinical_events` khóa trigger SQLite cấm `UPDATE`/`DELETE`, `ai_proposals` TTL `24–72h`)<br/>• **4 Human Gates (`GATE_3/4/6/5`)** & **RBAC** (`STAT Break-the-Glass`)<br/>• **ML Tiering (`TIER_B_ADVISORY`)**: `Shadow ≥ 500 ca` & `AUC ≥ 0.80` | Bảo vệ quyền riêng tư theo Luật KBCB 2023 (HIPAA-aligned), giải trình 100% khi thanh tra, cấm AI tự ý quyết định hay sửa tri thức gốc. |
| **5. Kỹ thuật Phần mềm & R&D** | • **Clean Architecture + Hexagonal Ports** (`core/domain/ports.py`)<br/>• **OOP Multi-Agent Pipeline** (`Blackboard`, `Interceptor`, `Strategy`)<br/>• **Strict Provenance** (100% `source_id` hợp lệ) & **4 Vùng Dữ liệu**<br/>• **27 AST Architecture Contracts** + **677 automated pytest** | Chống rối mã khi scale nhiều khoa, ngăn chặn rò rỉ dữ liệu benchmark vào luồng khám bệnh và giữ ổn định `0` lỗi build UI. |

---

## 7. MÔ HÌNH TRIỂN KHAI ĐA BỆNH VIỆN & HIỆN TRẠNG SẴN SÀNG

### Triển khai cho Một Bệnh viện Mới chỉ cần 3 Bước (*Zero-Fork*)
1. **Nối View Đọc HIS:** Ánh xạ `v_cp_encounter_context`, `v_cp_lab_results`, `v_cp_imaging_orders` (hoặc HL7 FHIR R4 / CDS Hooks `order-select`).
2. **Nạp Bộ Overlay 3 Tệp (`knowledge/hospital_tenants/<hospital_id>/`):** `mapping_rules.yaml` (LOINC/Đơn vị/Khoa), `formulary_mapping.yaml` (danh mục trúng thầu) và `wisca_antibiogram.yaml` (kháng sinh đồ nội viện) + đồng bộ bảng `tenant_mappings` & `formulary.db`.
3. **Chạy Shadow Mode Nội viện (`evals/vinmec_shadow_mode.py`):** Đối chiếu kết quả thực địa trước khi kích hoạt từng chuyên khoa.

### Minh bạch Hiện trạng: Đã Chạy Hôm Nay vs Lộ trình Mở rộng
- **Đã hoàn chỉnh & chạy ngay hôm nay:** Giao diện 4 Tab Bệnh án + Bảng Điều phối `9+1` hệ cơ quan + CLS 5 Khối + Chatbox Đa vai; Phanh `SafetyGrid` + `PrerequisiteOrderChecker`; MAR 24h + 4 Human Gates; KG (`2.092` nodes / `4.884` edges) + Qdrant (`3.126+` chunks Dược, `CP03` Điều dưỡng, Bác sĩ) + LLM Airlock Gateway + HL7 FHIR R4 & CDS Hooks.
- **Lộ trình 3 chặng mở rộng tiếp theo:**
  1. **Khép kín LLM Tự kê theo Kho Dược thực:** Đồng bộ `stock_quantity` thực từ `formulary.db` (hiện đang ở trạng thái seed `0`), kích hoạt `HospitalFormularyService` + `LLM Constrained Order Synthesizer` (`tools.py` + `Verifier V5 allowed_drugs`) và thống nhất 1 gateway cho cả 3 vai.
  2. **Thăng hạng AI Cận lâm sàng (`SHADOW → ACTIVE`):** Hoàn tất tích lũy ≥ 500 ca nội viện cho **X-quang ngực (`VinDr-CXR`)**, **ECG (`1D-ResNet`)**, **CT Não ICH/LVO**, và **Nội soi (`YOLO RT-DETR`)**.
  3. **Safe Feedback Flywheel:** Dùng tín hiệu duyệt/sửa (`APPROVED / MODIFIED / REJECTED`, `dwell_time_ms`) trong `ThinAIStore` để tinh chỉnh ngưỡng giảm mỏi cảnh báo theo khoa mà không tự ý sửa tri thức gốc `knowledge/`.
