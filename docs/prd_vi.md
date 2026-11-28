# TÀI LIỆU YÊU CẦU SẢN PHẨM (PRD) — CAREPULSE CLINICAL AI CO-PILOT

**Phiên bản Sản phẩm:** `v5.0` (Full Clean OOP · Multimodal CLS · 12-Organ Intelligence · Bounded Neuro-Symbolic)  
**Đơn vị phát triển:** Nhóm CP04 · Vinmec AI Exploration Sprint (`VinUni × Vinmec`) — Khởi nguồn Khoa Nội, BVĐKQT Vinmec Central Park  
**Tài liệu gốc:** `17/11/2026` · **Đại trùng tu & Chuẩn hóa toàn diện:** `27/11/2026`

---

## 1. TỔNG QUAN SẢN PHẨM & ĐỊNH VỊ CHIẾN LƯỢC

### 1.1. Tầm nhìn & Định vị (`Sidecar Clinical Overlay`)
**CarePulse** là **Hệ thống Lớp phủ Trí tuệ Lâm sàng B2B (Sidecar System of Intelligence Overlay)** chạy song song với hạ tầng hiện hữu của bệnh viện (`HIS / LIS / PACS / MAR / Kho Dược`), hỗ trợ khép kín toàn bộ hành trình điều trị nội trú và ngoại trú cho 3 vai trò chuyên môn: **Bác sĩ điều trị**, **Dược sĩ lâm sàng**, và **Điều dưỡng viên**.

CarePulse không thay thế HIS (Electronic Medical Record) và không lưu trữ bệnh án dài hạn 10–20 năm. Hệ thống đóng vai trò "bộ não co-pilot" đọc chỉ-đọc dữ liệu lâm sàng theo thời gian thực, vận hành qua 2 làn tách biệt:
- **Làn 1 Tất định (`100% Code thuần · 0% LLM · < 200 ms`):** Thang điểm y khoa, quy đổi LOINC SI, 6 Plugin Cận lâm sàng Đa phương thức, Ma trận 12 Hệ cơ quan, 3 tầng rào bệnh mới phát sinh, Lưới an toàn thuốc 6 lớp (QĐ 5948, QĐ 2147, DDInter, R1, IV Y-site, Thai kỳ/BHYT), WISCA, MAR 24h và 8 mẫu in pháp lý BYT.
- **Làn 2 AI Có Kiểm Soát (`Bounded Neuro-Symbolic LLM`):** Hỏi đáp chuyên môn & giải trình liên cơ quan qua `GraphGuidedHybridRetriever` (`KG` chỉ huy `UnifiedQdrantStore`), bắt buộc đi qua `EphemeralClinicalProjection` (Zero-PHI + mốc thời gian tương đối $T_0 \dots T_k$), `ClaimPlanBuilder`, và Bộ kiểm định **9 tầng `V0–V8`**.

### 1.2. Bối cảnh & Bài toán Thực địa (Vinmec Central Park — Khoa Nội)
Các vấn đề đo đạc thực tế tại Khoa Nội cho thấy 3 điểm nghẽn chung đầu vào (hồ sơ ca bệnh + y lệnh + tri thức y khoa), chung nguyên nhân tốn thời gian (tra cứu phân mảnh đa nguồn) và chung nguyên tắc an toàn (con người quyết định cuối cùng):

| Công việc lâm sàng | Vai trò | Tần suất đo | Thời gian tiêu tốn hiện tại | Điểm nghẽn gốc |
|---|---|---|---|---|
| **Thẩm định y lệnh thuốc** | Dược sĩ lâm sàng | 30–40 y lệnh/sáng | 5–7 phút/lượt (2–3 giờ/buổi) | Đối chiếu rời rạc TT BHYT, QĐ 5948, IDSA, eviQ, UpToDate, OH; công cụ cũ không gắn ngữ cảnh ca bệnh và vi phạm quy định bảo mật nếu gửi PHI ra ngoài. |
| **Lập hồ sơ & Kế hoạch chăm sóc** | Điều dưỡng viên | 4–5 ca/ngày | 36 phút TB (19–54 phút; đánh máy 30 phút) | Phải tự soạn nhiều phiếu từ y lệnh + sinh hiệu; viết y lệnh thực hiện thiếu chuẩn NANDA-I / NIC / NOC và Sổ tay Can thiệp CP03. |
| **Chẩn đoán đa cơ quan & Tổng kết bệnh án** | Bác sĩ điều trị | Liên tục trong ca & 1–2 ca xuất viện/ngày | 10–20 phút tổng kết + nguy cơ bỏ sót diễn tiến | Dữ liệu xét nghiệm, CĐHA, ECG, nội soi, thuốc nằm rải rác; dễ sót bệnh mới phát sinh trong viện hoặc nhầm rối loạn chức năng với bệnh thực thể nặng. |

---

## 2. BẢY BẤT BIẾN KIẾN TRÚC KHÓA CỨNG (ARCHITECTURAL INVARIANTS)

Mọi tính năng và đoạn mã trong CarePulse đều bị khóa bởi 7 bất biến hệ thống (được kiểm tra tự động bằng **31 luật CI AST** tại `tests/architecture/test_architecture_contracts.py`):

1. **HIS là System of Record Duy nhất (`Zero-Shadow EMR` & `Fail-Open` Vận hành):** CarePulse chỉ đọc qua `IHISReadPort` (`HisStagingAdapter` / `FHIR` / `SandboxHISAdapter`). Tắt CarePulse, 100% quy trình HIS bệnh viện vẫn chạy bình thường.
2. **Tách Tuyệt đối Làn 1 Tất định và Làn 2 AI (`0% LLM` trên đường an toàn):** Sàn an toàn 6 lớp, thang điểm, tương tác thuốc, phân tầng cấp cứu và lịch tiêm MAR chạy bằng Python thuần; LLM tuyệt đối không có quyền ghi đè phanh an toàn hoặc đứng trên đường chặn ký y lệnh.
3. **Fail-Closed Minh bạch về An toàn (Không che giấu `UNKNOWN`/`DEGRADED`):** Thiếu dữ liệu nền (như eGFR, cân nặng, dị ứng) hoặc lỗi VectorDB phải hiển thị cờ rõ trên UI (`CoverageBar` / `DEGRADED`), cấm tự chấm xanh — đồng thời luôn giữ mở nút cứu người khẩn cấp **`STAT Break-the-Glass`**.
4. **Một Hợp đồng Bằng chứng Duy nhất (`EvidenceBundle`):** Mọi kết quả từ KG, VectorDB (`UnifiedQdrantStore`), Tabular và 6 Plugin Cận lâm sàng đều quy tụ về 1 `EvidenceBundle` theo thứ tự ưu tiên bất biến: **`RULE > KG > PARACLINICAL > TEXT`**.
5. **Kiểm soát Con người Bắt buộc (`Human-in-the-Loop` — Zero Auto-Approve):** Mọi đề xuất AI đều ở trạng thái `DRAFT`, chỉ có hiệu lực thi hành sau khi nhân viên y tế đúng thẩm quyền ký duyệt tại **4 Human Gates** (`GATE_3`, `GATE_4`, `GATE_6`, `GATE_5`).
6. **Zero-PHI Airlock & Tối thiểu hóa Dữ liệu (NĐ 13/2023/NĐ-CP & Luật KBCB 2023):** Tên bệnh nhân, SĐT, CCCD, mã BHYT, địa chỉ bị khử sạch trước khi rời ranh giới hệ thống qua `pii_redactor` và `EphemeralClinicalProjection`; `ThinAIStore` tự đặt TTL **48 giờ** sau khi xuất viện (`DISCHARGED`); `EventStore` bất biến append-only chỉ lưu mã sự kiện và mã băm `SHA-256`.
7. **Tường lửa Cô lập Production Core vs R&D Lab:** Các mô-đun thử nghiệm chưa hiệu chuẩn đa trung tâm (`DoubleFaultGuard` nâng cao, `PrescribingCascadeInterceptor` ML, `HierarchicalMondrianConformalGate`, `EarlyWarningResult` Radar) bị cô lập sau Kill Switch `enable_experimental_rd` (tắt mặc định ở Pilot), trong khi các luật an toàn nội trú thiết yếu chạy ổn định ở Làn 1.

---

## 3. VAI TRÒ NGƯỜI DÙNG, PHÂN QUYỀN RBAC & QUY TRÌNH LÂM SÀNG

### 3.1. Ma trận 3 Vai trò trên Giao diện Hợp nhất
Hệ thống hỗ trợ chuyển đổi và xác thực chữ ký theo 3 vai trò chuẩn (`Principal` / `ClinicalRole`):

| Vai trò (`role` / `code`) | Nhiệm vụ chuyên môn cốt lõi | Quyền ký số & Thao tác Ghi | Nhu cầu thông tin trên UI |
|---|---|---|---|
| **Bác sĩ điều trị** (`doctor_order` / `attending_physician`) | Thăm khám, chốt chẩn đoán ICD-10, xử lý diễn tiến CLS mới, kê/sửa/ngưng dòng y lệnh, kích hoạt `STAT Break-the-Glass`, Structured Override cảnh báo, duyệt chuyển khoa & tổng kết xuất viện. | Toàn quyền sửa dòng y lệnh; ký **`GATE_3`** (Chẩn đoán), **`GATE_4`** (Y lệnh), **`GATE_5`** (Xuất viện); duyệt/từ chối đề nghị của Điều dưỡng & Dược sĩ; thay đổi chẩn đoán lan truyền xuống y lệnh & MAR. | Tóm tắt 12 hệ cơ quan, 6 nguồn CLS đa phương thức, điểm phân tầng (`CURB-65`, `PSI`, `qSOFA`, `HEART`, `NEWS2`...), phương án phác đồ, xung đột liên cơ quan & nguồn gốc khuyến cáo BYT. |
| **Dược sĩ lâm sàng** (`doctor_drug` / `clinical_pharmacist`) | Thẩm định an toàn đơn thuốc (DDI 633 cặp QĐ 5948 + DDInter, chỉnh liều eGFR/CrCl, dị ứng R1, tương kỵ IV, thai kỳ/gan, BHYT TT 20/2022 & TT 37/2024), xử lý **Hàng đợi Ngoại lệ bất đồng bộ** (STAT, Override, kháng sinh dự trữ QĐ 5631, bug-drug mismatch) và tra cứu dược thư. | Xác nhận/góp ý từng dòng thuốc ở **`GATE_4`** (không tự sửa dòng y lệnh của Bác sĩ); duyệt `confirm_safe` hoặc gửi `recommend_adjustment` (đề xuất liều 1 chạm) ở hàng đợi ngoại lệ. | Bảng tra cứu tương tác & độc tính, mức lọc cầu thận `eGFR` / `CrCl`, quy định thanh toán BHYT, cơ chế dược lý kèm số trang/mục tài liệu gốc. |
| **Điều dưỡng viên** (`nurse` / `charge_nurse`) | Tiếp nhận y lệnh chính thức, kiểm tra khả năng thực hiện (đường truyền, tương kỵ IV Y-site, giờ tiêm 4 cữ MAR 24h), đánh dấu thực hiện (`5 Đúng`) hoặc hoãn liều (`DoseHeld`), theo dõi Foley/sinh hiệu tại giường, lập Kế hoạch chăm sóc NANDA-I/NIC/NOC & soạn Phiếu chăm sóc TT 32/2023. | Góp ý thực hiện & ký phối hợp khi cần ở y lệnh; hoãn/hoàn thành task MAR; lập & lưu Kế hoạch chăm sóc; gửi **Đề nghị chỉ định y khoa (`ORDER_REQUIRED`)** lên Bác sĩ; không tự sửa dòng thuốc của Bác sĩ. | Giờ tiêm MAR 24h rõ ràng, lưu ý pha truyền/Y-site, danh sách đầu mục NANDA/NIC/NOC sạch không lẫn chỉ định y khoa, mẫu Phiếu chăm sóc 09/BV-01 / TT 32 chuẩn. |

### 3.2. Quy trình Khép kín 5 Giai đoạn & 4 Cổng Kiểm soát (`GATE_3` → `GATE_5`)

```mermaid
flowchart LR
    S1["Giai đoạn 1: Tiếp nhận<br/>HIS Snapshot · Triệu chứng NegEx · Triage"] --> G3{"GATE_3<br/>Bác sĩ chốt Chẩn đoán"}
    G3 --> S2["Giai đoạn 2: Soạn Phác đồ & An toàn<br/>SafetyGrid 6 Lớp · WISCA · PrerequisiteCheck"]
    S2 --> G4{"GATE_4<br/>Bác sĩ + Dược sĩ (+ ĐD) ký Y lệnh"}
    G4 -->|"Bác sĩ sửa dòng thuốc"| S2
    G4 -->|"Official"| S3["Giai đoạn 3: Giường bệnh & MAR 24h<br/>Chia cữ 4 lần/ngày · 5 Đúng · Foley AKI"]
    S3 -->|"Có CLS mới Tk / Biến thiên"| S4["Giai đoạn 4: Giám sát Đa cơ quan<br/>DeltaLab · IV-to-PO · Hàng đợi QĐ 5631"]
    S4 --> G6{"GATE_6<br/>Đi buồng / Xuống thang / Chăm sóc"}
    G6 --> G5{"GATE_5<br/>Bác sĩ ký Tổng kết Xuất viện"}
    G5 --> OUT["8 Mẫu in BYT + Audit SHA-256<br/>ThinAIStore kích hoạt TTL 48h"]
```

**Quy tắc tương tác & khóa cứng giữa các vai:**
- **Sửa y lệnh reset chữ ký:** Khi Bác sĩ sửa một dòng thuốc trên phiếu, xác nhận của Dược sĩ trên dòng đó tự động đặt lại (`reset`) để thẩm định lại an toàn; các lần góp ý đều lưu phiên bản lịch sử không mất dấu vết.
- **Khóa Kế hoạch Điều dưỡng theo Y lệnh:** Khi phiếu y lệnh chưa ở trạng thái `official` (hoặc bị mở lại do chỉnh sửa), Kế hoạch Chăm sóc tạm khóa tự động; ngay khi chốt `official`, lịch tiêm MAR 24h tự động sinh/đồng bộ qua `NursingTaskScheduler.reconcile_tasks_with_sheet()` (bảo toàn 100% các cữ đã tiêm `COMPLETED`).
- **Tách thẩm quyền `ORDER_REQUIRED` vs `AUTONOMOUS`:** Bất kỳ đầu mục chăm sóc nào Điều dưỡng chọn hoặc gõ tay có từ khóa chỉ định y khoa (thuốc, truyền dịch, xét nghiệm, chế độ ăn bệnh lý theo `authority_rules.yaml`) đều tự động tách khỏi Kế hoạch Chăm sóc để đẩy thành **Đề nghị gửi Bác sĩ**.
- **STAT Break-the-Glass & Structured Override:** Trong cấp cứu đe dọa tính mạng, Bác sĩ có thể kích hoạt `STAT` (bắt buộc nhập lý do lâm sàng) hoặc vượt chốt chặn an toàn có mã lý do chuẩn (`Structured Override`) — hệ thống lập tức phát hành **Ticket Hậu kiểm** đẩy vào Hàng đợi Ngoại lệ của Dược sĩ lâm sàng.

---

## 4. KIẾN TRÚC PHẦN MỀM 5 TẦNG & HỆ SINH THÁI ĐA TÁC NHÂN

### 4.1. Kiến trúc Phân tầng Hexagonal (Khóa bằng 31 Luật CI AST)

| Tầng Kiến trúc | Thư mục / Thành phần | Nhiệm vụ & Ranh giới phụ thuộc |
|---|---|---|
| **Tầng 1: Presentation** | `frontend/src/` (`React 19 + TypeScript + Tailwind + Assistant-UI`)<br/>`backend/app/presentation/` (`FastAPI` · 10 Routers + `chat_api.py` · 81 endpoints) | Giao diện Artifact-First, xác thực JWT/HMAC RBAC, validate Pydantic DTO, Idempotency Key (`Selective HTTP 409`), xuất 8 mẫu in BYT. Cấm nhúng logic y khoa hay gọi trực tiếp `infrastructure`/`LLM`. |
| **Tầng 2: Application & Use-Cases** | `core/agents/` (`WardCoordinator`/`WardOverlayUseCase`, `ClinicalTurnEngine`, `UnifiedChatOrchestrator`/`ClinicalCopilotUseCase`, `ClinicalOrchestrator`, `EncounterBlackboard`, `AgentPipeline`, `ClaimPlanBuilder`, `ClinicalFacades`) | Điều phối 8 Clinical Agents, tổng hợp View DTO bệnh phòng, điều hướng chat hợp nhất bằng `TaskRouter` (`JevTaskClassifier` trên `config/routing.yaml`), gọi Làn 2 LLM có kiểm định. |
| **Tầng 3: Clinical Domains (Tất định)** | `core/clinical_domains/`: `doctor/`, `pharmacy/`, `nursing/`, `scoring/`, `organ_intelligence/` | 100% logic chuyên môn tất định (`0%` LLM). Cấm tuyệt đối import ngang giữa 3 miền `doctor/`, `pharmacy/`, `nursing/`. Toàn bộ thang điểm quy tụ về `scoring/`. |
| **Tầng 4: Pure Domain & Ports** | `core/domain/`: `Encounter`, `DerivedTimeline`, `EvaluatedFact`, `EvidenceBundle`, `ParaclinicalContextPacket`, `ParaclinicalInputBundle`, `DomainEvent`, `GateStatus`, `IHISReadPort`, `EncounterRepository`, `DrugSafetyChecker`, `GraphGuidedHybridRetriever` | Miền nghiệp vụ thuần Python (`0%` I/O: cấm `yaml`, `pathlib`, `sqlite3`, `httpx`, `requests`, `fastapi` và cấm import ra ngoài). |
| **Tầng 5: Infrastructure & Knowledge Engine** | `core/infrastructure/`: `kg/` (`ClinicalKnowledgeGraphService`, `DrugNormalizer`, `CanonicalEntityResolver`), `vector/` (`UnifiedQdrantStore`), `llm/` (`client.py`, `LLMGateway`, `MultiStagePostLLMVerifier V0-V8`), `repositories/` (`HisStagingAdapter`, `SandboxHISAdapter`, `SqliteEncounterRepository`, `ThinAIStore`, `WardStateStore`), `events/` (`SqliteEventStore`), `governance/` (`pii_redactor`, `EphemeralClinicalProjection`, `prompt_guard`, `kill_switch`), `fhir/` | Triển khai các Port của Tầng 4. Duy nhất `llm/client.py` được phép thực hiện kết nối HTTP ra LLM API ngoài; duy nhất `qdrant_store.py` quản lý VectorDB (`0` phụ thuộc `faiss`). |

### 4.2. Tám Tác nhân Lâm sàng (`Clinical Agents`)
Mỗi agent kế thừa `BaseClinicalAgent` trong `core/agents/clinical/` và chạy qua `AgentPipeline` (kèm `SanitizationInterceptor`, `SafetyGridInterceptor`, `ProvenanceInterceptor`, `AuditLogInterceptor`):

1. **`DiagnosticAgent`:** Trích xuất triệu chứng khẳng định/phủ định (NegEx NLP), tính điểm nặng (`CURB-65`, `PSI`, `qSOFA`...), xếp hạng chẩn đoán phân biệt (`HybridRAGFilterPipeline` + `BayesianDDx`), gắn cờ `must_not_miss`.
2. **`OrderBuilderAgent`:** Đọc `disease_cards/*.yaml` & KG, gọi `InitialOrdersBuilder` tạo đa phương án phác đồ tuyến 1 (`PrerequisiteWorkup`, `TreatmentOrders`, `NursingOrders`), chạy qua Phanh An toàn 6 lớp & `WISCAEngine`.
3. **`NursingPlannerAgent`:** Chuyển đổi y lệnh đã duyệt thành lịch trình tiêm truyền 24 giờ (`NursingTaskScheduler`), đối kiểm 5 Đúng và đề xuất đầu mục chăm sóc NANDA-I / NIC / NOC.
4. **`DeltaMonitoringAgent`:** Tính biến thiên cận lâm sàng ($\Delta\text{Lab}$: Creatinine, Lactate, CRP, PCT, Troponin...), đánh giá tiêu chí **xuống thang kháng sinh IV-to-PO** (với bộ loại trừ cứng `IV_TO_PO_HARD_EXCLUSIONS` cho nhiễm khuẩn huyết nặng, viêm màng não, viêm nội tâm mạc...).
5. **`DischargeAgent`:** Tổng hợp bệnh án ra viện chuẩn **Mẫu số 01/BV-BYT** và đơn thuốc ra viện kèm lịch uống 4 buổi Sáng–Trưa–Chiều–Tối + 5 dấu hiệu cảnh báo tái khám.
6. **`NurseAssistantAgent`:** Trợ lý hội thoại cho Điều dưỡng: tra cứu quy trình kỹ thuật SOP (CP03), giải đáp NANDA/NIC/NOC, đọc ngữ cảnh ca qua `CaseTools` và chuẩn hóa y lệnh.
7. **`PharmacistConsultantAgent`:** Tư vấn dược lâm sàng cho Bác sĩ & Dược sĩ: phân tích tương tác DDI, cơ chế độc thận/gan/thai kỳ, tra cứu quyền lợi BHYT (TT 20/2022 cập nhật TT 37/2024) qua `PharmacistHybridRetriever` + `GoldJsonlClient` / `UnifiedQdrantStore`.
8. **`CareNoteDrafterAgent`:** Soạn thảo nháp **Phiếu Chăm sóc Điều dưỡng (Mẫu số 09/BV-01 / TT 32)** sử dụng CP03 Hybrid RAG (In-Memory BM25/Dense + `UnifiedQdrantStore` `domain="nursing"` + `Lost-in-the-Middle` `1→3→5→4→2`) và kiểm định nguồn trích dẫn.

---

## 5. ĐỘNG CƠ SUY LUẬN CẬN LÂM SÀNG ĐA PHƯƠNG THỨC (`IParaclinicalPlugin`)

CarePulse xóa bỏ giới hạn chỉ đọc xét nghiệm số (`Dict[str, float]`). Toàn bộ dữ liệu cận lâm sàng hợp nhất qua **`ParaclinicalInputBundle`** vào bộ điều phối **`MultimodalParaclinicalDispatcher`** (`core/agents/turn/interpreters/multimodal.py`) để xuất một **`ParaclinicalContextPacket`** thống nhất (gồm `coded_findings`, `temporal_delta`, `discordance_with_tier_a`, `reasoning_hints`, `quality_status` [`GOOD | SUBOPTIMAL | ABSTAIN`], `recommended_followup_cls`):

| Plugin (`IParaclinicalPlugin`) | Nguồn đầu vào | Logic suy luận Làn 1 cốt lõi | Phát hiện mâu thuẫn (`Discordance`) & Cảnh báo khẩn |
|---|---|---|---|
| **1. `LISCorePlugin`** | Toàn bộ xét nghiệm máu, khí máu, nước tiểu, dịch chọc dò (LOINC SI) | Bọc **10 Panel Interpreters tất định**: Toan kiềm/Thận/ABG (Anion Gap hiệu chỉnh, Winter, KDIGO AKI, `SpO2/FiO2`), Huyết học/Đông máu (ISTH DIC với quy đổi D-dimer FEU/DDU + Wells), Nội tiết (ADA 2024 `16.7 / HbA1c > 10%`, Euglycemic DKA), Dịch cơ thể (SAAG/SBP), Gan mật (`R-ratio`, West Haven vs NH3), Tim mạch/Sepsis (hs-cTnT động học, PCT vs Corticoid), Miễn dịch (HLH Ferritin), Vi sinh/CĐHA/GPB. | Kiểm tra **Sanity Bounds** (ví dụ `K+ < 0.5` hoặc `> 15.0 mmol/L` nghi vỡ hồng cầu -> hạ cờ `quality_status = "SUBOPTIMAL"` kèm khuyến cáo lấy lại mẫu). |
| **2. `ImagingPACSPlugin`** | X-quang, CT, MRI, Siêu âm tổng quát, Siêu âm tim Doppler (`Echo`), Doppler mạch máu | Chuẩn hóa trên **183 mã `FIND_*`** (`imaging_findings.yaml`): Tràn khí áp lực, Bóc tách ĐMC, Thuyên tắc phổi PE yên ngựa, Xuất huyết não / Đẩy đường giữa, Thủng tạng rỗng (liềm hơi), Ép tim cấp, Sùi van tim, DVT sâu, `LVEF <= 40%`. | Bắt mâu thuẫn `TIER_C` vs `TIER_A` (VD: phát hiện hơi tự do ổ bụng `FIND_PNEUMOPERITONEUM` hoặc `FIND_AORTIC_DISSECTION` nhưng chẩn đoán chính `ICD-10` chưa phản ánh). |
| **3. `FunctionalEndoscopyPlugin`** | ECG 12 chuyển đạo, Nội soi tiêu hóa/phế quản, Hô hấp ký (`FEV1/FVC`), EEG, EMG | Phát hiện `STEMI`, Rung nhĩ đáp ứng thất nhanh, Block AV độ II–III, `QTc >= 500 ms`, Nội soi **Forrest Ia–III**, Giãn TMTQ vỡ, Tắc nghẽn GOLD (`FEV1/FVC < 0.70`), Trạng thái động kinh trên EEG. | Cấm/cảnh báo ngay khi `Forrest Ia–IIb` nhưng phác đồ vẫn còn kháng đông/NSAID/kháng kết tập, hoặc `QTc >= 500 ms` nhưng đang dùng thuốc kéo dài QT. |
| **4. `MicrobiologyMolecularPlugin`** | Nuôi cấy máu/đờm/niệu/dịch, Kháng sinh đồ MIC (`S/I/R`), gen kháng (`ESBL`, `MRSA`, `CRE`), PCR | Phân loại vi khuẩn đa kháng (`FIND_MICRO_MDR_POSITIVE`), đối chiếu kháng sinh đồ thực tế với `WISCAEngine`. | **Bug–Drug Mismatch:** Báo động đỏ khi kháng sinh đang chạy trên phiếu rơi vào danh sách đề kháng (`resistant`) của kháng sinh đồ, tự kích hoạt đề xuất `AUTO_HOLD_DOSE` + đổi phổ còn nhạy + ticket QĐ 5631. |
| **5. `PathologyCytologyPlugin`** | Mô bệnh học, Hóa mô miễn dịch (IHC), Tủy đồ | Phát hiện ung thư biểu mô/lymphoma (`FIND_PATH_MALIGNANCY`), đánh giá nguy cơ hội chứng ly giải u, huyết khối ung thư, lao hoại tử bã đậu. | Báo mâu thuẫn nếu giải phẫu bệnh khẳng định ác tính nhưng mã `ICD-10` hiện tại chưa thuộc nhóm `C*`. |
| **6. `BedsideContinuousPlugin`** | Sinh hiệu, Nước tiểu Foley (`ml/kg/h`), `SpO2/FiO2`, `GCS`, `CAM-ICU` | Tính **Shock Index (`HR/SBP >= 1.0`)**, thiếu oxy nặng (`SpO2/FiO2 < 235`), KDIGO thiểu niệu (`< 0.5 ml/kg/h`), **Mê sảng cấp (`CAM-ICU+`)**, Hôn mê (`GCS <= 8`). | Đẩy thẳng cảnh báo tại giường vào `DerivedTimeline`, `OrganSystemStateVector` và tạo đề nghị bác sĩ nếu thiếu niệu KDIGO. |

Ngoài ra, **`ClinicalTurnEngine`** thực thi **Fan-Out 5 Đích** khi nhận sự kiện CLS mới ở thời điểm $T_k$ (kèm khử độ tin cậy **`MAR Decay` $\tau$** nếu xét nghiệm lấy sau khi vừa can thiệp thuốc): `(1) Phác đồ & DDx`, `(2) Lưới An toàn Thuốc`, `(3) MAR & Điều dưỡng`, `(4) Hàng đợi Dược sĩ`, `(5) Kho lưu vết Timeline`.

---

## 6. MA TRẬN 12 HỆ CƠ QUAN & 3 TẦNG RÀO BỆNH ĐỘT XUẤT / CHỨC NĂNG

Để tránh tình trạng AI chỉ nhìn vào chẩn đoán lúc nhập viện mà bỏ sót biến chứng mới hoặc bệnh thực thể ẩn, mọi hồ sơ ca bệnh được đánh giá đồng thời bởi module `core/clinical_domains/organ_intelligence/` (100% Làn 1, đọc từ 3 tệp YAML chuẩn hóa):

### 6.1. Ma trận Trạng thái 12 Hệ Cơ quan (`OrganSystemStateVector`)
Đánh giá liên tục trạng thái (`STABLE | ABNORMAL | CRITICAL | UNKNOWN`), tập tín hiệu và cảnh báo đỏ trên trọn bộ **12 hệ cơ quan** (`ORGAN_SYSTEMS_12`):
1. `CARDIOVASCULAR` (Tim mạch – Tuần hoàn)
2. `RESPIRATORY` (Hô hấp – Phổi & Màng phổi)
3. `GASTRO_HEPATIC` (Tiêu hóa – Gan mật)
4. `RENAL_ELECTROLYTE` (Thận – Điện giải & Toan kiềm)
5. `NEURO_PSYCH` (Thần kinh – Tâm thần & Mê sảng)
6. `ENDOCRINE_METABOLIC` (Nội tiết – Chuyển hóa)
7. `HEMATOLOGY_COAG` (Huyết học – Đông máu)
8. `INFECTION_IMMUNE` (Nhiễm khuẩn – Miễn dịch)
9. `MSK_SPINE` (Cơ xương khớp – Cột sống)
10. `DERM_SCAR` (Da liễu – Dị ứng thuốc nặng SCAR/SJS/TEN)
11. `OBGYN_PEDIATRIC` (Sản khoa – Nhi & Sơ sinh)
12. `ONCOLOGY_PARANEOPLASTIC` (Ung bướu – Hội chứng cận u)

### 6.2. Ba Lớp Rào Chắn Khai báo YAML (100% Làn 1)
1. **Rào Phát sinh Đa phương thức & Biến chứng Thuốc (`MultimodalOrphanDetector` + `YamlCascadeEngine` — [iatrogenic_and_cascades.yaml](file:///Users/mac/Project/CarePulse/knowledge/shared_standards/iatrogenic_and_cascades.yaml)):**
   - **Double-Fault Guard (5 quy tắc chuẩn + EVI):** Furosemide vs AKI/hạ K+; Vancomycin/Aminoglycoside vs độc thận DIKI; Heparin/Enoxaparin vs giảm tiểu cầu HIT; Thuốc lao/MTX/Paracetamol vs DILI (Hy's Law); Allopurinol/Carbamazepine vs hội chứng da nặng SCAR (`HLA-B*5801`).
   - **Unmasking Sinh lý (3 quy tắc):** Corticoid che sốt & tăng bạch cầu giả (yêu cầu PCT/Lactate); Chẹn beta che nhịp tim nhanh trong sốc/hạ đường huyết; SGLT2i gây **Euglycemic DKA** (pH thấp dù đường huyết không cao).
   - **Prescribing Cascades (6 vòng xoắn kê đơn nội trú):** Amlodipine $\rightarrow$ phù $\rightarrow$ Furosemide; ACEi $\rightarrow$ ho khan $\rightarrow$ thuốc giảm ho; NSAIDs $\rightarrow$ tăng huyết áp $\rightarrow$ thuốc hạ áp; Metoclopramide/Haloperidol $\rightarrow$ ngoại tháp $\rightarrow$ Trihexyphenidyl; Kháng sinh/PPI $\rightarrow$ tiêu chảy *C. diff* $\rightarrow$ cấm tự dùng Loperamide; Kháng Cholinergic $\rightarrow$ sảng/bí tiểu $\rightarrow$ an thần/thông tiểu.
   - **Multimodal Orphan:** Bắt ngay `FIND_PATH_MALIGNANCY`, `FIND_PNEUMOPERITONEUM`, hoặc xét nghiệm bất thường qua `entity_resolver.resolve_loinc_code()` mà chưa gắn với bệnh chính/bệnh nền.
2. **Rào Xung đột Liên cơ quan (`CrossOrganConflictEngine` — [cross_organ_conflicts.yaml](file:///Users/mac/Project/CarePulse/knowledge/shared_standards/cross_organ_conflicts.yaml)):**
   - **10 xung đột điều trị liên cơ quan chuẩn:** Sepsis vs HFrEF (hồi sức dịch nhỏ giọt bolus 250 mL + Noradrenaline sớm); AKI/tăng K+ vs GDMT suy tim; Xuất huyết tiêu hóa vs Kháng đông/DAPT; Đợt cấp COPD vs Chẹn beta không chọn lọc; Xơ gan cổ trướng vs Lợi tiểu/AKI; Corticoid vs Đường huyết/Sepsis; Giảm tiểu cầu `< 50 G/L` vs Huyết khối DVT; Hạ Na+ nặng vs Phù não (cấm tăng `> 8 mmol/L/24h`); Thai kỳ vs Thuốc quái thai/CT; Sảng/Tăng CO2 vs An thần Benzodiazepine.
3. **Cổng Thực thể vs Chức năng (`FunctionalOrganicRedFlagGate` — [functional_organic_redflags.yaml](file:///Users/mac/Project/CarePulse/knowledge/shared_standards/functional_organic_redflags.yaml)):**
   - Chặn gắn nhãn *"rối loạn tâm căn / chức năng"* khi chưa loại trừ đủ xét nghiệm thực thể cấp:
     - *Lo âu / Hoảng loạn (`F41`)* $\rightarrow$ bắt buộc `ECG`, `Troponin`, `SpO2`, `D-dimer` loại trừ ACS/PE/Phình tách ĐMC.
     - *IBS / Khó tiêu chức năng (`K58`)* $\rightarrow$ bắt buộc `Hemoglobin`, `Nội soi`, `Lactate`, `Lipase` loại trừ XHTH/Thủng tạng/Ung thư.
     - *Tiền đình lành tính (`H81`)* $\rightarrow$ bắt buộc `NIHSS`, `HINTS`, `MRI DWI` loại trừ Đột quỵ tuần hoàn sau.
     - *Sa sút trí tuệ / Trầm cảm (`F03/F32`)* $\rightarrow$ rà 6 nguyên nhân sảng cấp (`SpO2`, `Glucose`, `Na+`, `Creatinine`, `NH3`, `CAM-ICU`).
     - *Ngất phế vị (`R55`)* $\rightarrow$ bắt buộc `ECG`, `QTc`, `Troponin`, `Echo` loại trừ Block AV / Nhịp nhanh thất / Hẹp chủ khít.

---

## 7. LƯỚI AN TOÀN DƯỢC 6 LỚP & KHO TRI THỨC HỢP NHẤT

### 7.1. Lưới An toàn Thuốc Tiền định (`DeterministicSafetyGrid` — `core/clinical_domains/pharmacy/safety_grid.py`)
100% kiểm tra bằng code Python + Knowledge Graph + bảng tra JSON/SQLite:
1. **Tương tác thuốc DDI 2 tầng:** Phủ **255/255 cặp QĐ 5948/QĐ-BYT** (`633` bản ghi chi tiết) + tra cứu sâu **DDInter** (`ddinter.sqlite`) phân mức `CONTRAINDICATED / HARD_BLOCK`, `MAJOR`, `MODERATE`.
2. **Chỉnh liều Thận 2 tầng:** Tính `eGFR (CKD-EPI)` & `CrCl (Cockcroft-Gault IBW/ABW)` đối chiếu **QĐ 2147/QĐ-BYT** (`46` thuốc thiết yếu) + bảng tra suy thận (`renal_adjustments.yaml`).
3. **Dị ứng & Phản ứng chéo chuỗi nhánh R1:** Ánh xạ từ hoạt chất $\rightarrow$ nhóm dược lý $\rightarrow$ dị ứng chéo vòng Beta-lactam/Sulfonamide qua `allergy_taxonomy.yaml`.
4. **Tương kỵ đường truyền IV Y-site:** Kiểm tra tương kỵ pha truyền đồng thời tại giường (`iv_compatibility.yaml`) xuất lưu ý trực tiếp cho Điều dưỡng.
5. **Gan, Thai kỳ & Cho con bú:** Cảnh báo theo Child-Pugh / DILI, phân loại PLLR thai kỳ và LactMed cho con bú (`lactation_safety.yaml`).
6. **Quy chế BHYT & Bệnh nền chống chỉ định:** Đối chiếu điều kiện thanh toán **Thông tư 20/2022/TT-BYT (cập nhật TT 37/2024/TT-BYT)**, bệnh lý kèm theo (`disease_contraindications.yaml`) và thuốc ngoại viện **HOLD/RESUME** khi nhập viện (`HOME_MED_HOLD_ON_ADMIT`).

### 7.2. Trục Tri thức Hợp nhất (`SSOT → KG → UnifiedQdrantStore → Verifier V0–V8`)
- **Một Bộ Phân giải Thực thể Duy nhất (`CanonicalEntityResolver`):** Hợp nhất chuẩn hóa Thuốc/Biệt dược/ATC (`DrugNormalizer` đọc `drug_catalogue.yaml` + `qd5948_drug_map.json`), LOINC (`loinc_reference_catalogue.yaml`), ICD-10 WHO (`icd10_who.json` + `icd10_catalogue.yaml`), và 183 mã `FIND_*`.
- **Kho Tri thức Git (`knowledge/` — `1.667 MB < 2.00 MB`):** Gồm **66 Disease Cards** (`knowledge/doctor/disease_cards/*.yaml`) phủ 12 hệ cơ quan, **183 mã `FIND_*`** đa phương thức, phác đồ BYT/IDSA/KDIGO/SSC/ADA, và thư viện NANDA-I/NIC/NOC (`CP03`), 100% gắn `source_id` đăng ký tại `sources.yaml`.
- **Đồ thị Tri thức Read-Only (`ClinicalKnowledgeGraphService` — NetworkX):** Nạp từ YAML (`0` pickle), quy mô hiện tại **2.283 nodes / 5.262 edges**, cắt tỉa subgraph tối đa 25 cạnh theo ca bệnh.
- **Một VectorDB Engine Duy nhất (`UnifiedQdrantStore`):** FastEmbed ONNX `384-dim` + Sparse BM25 + sắp xếp `Lost-in-the-Middle` (`1→3→5→4→2`), loại bỏ hoàn toàn `faiss` ở runtime.
- **Graph-Guided Anti-Contradiction (`GraphGuidedHybridRetriever`):** Khi KG/SafetyGrid đưa thuốc `X` vào `excluded_drugs`, retriever tự động chặn các chunk VectorDB khuyên dùng `X` khỏi luồng bằng chứng dương tính.
- **Bounded Neuro-Symbolic LLM & Verifier `V0–V8`:**
  - `ClaimPlanBuilder.synthesize_and_verify()` gọi `LLMGateway` (qua `EphemeralClinicalProjection` Zero-PHI), ép nối câu quanh `[FACT-ID]`, timeout/lỗi tự rơi về bản tổng hợp code `< 50 ms`.
  - Schema `TypedLLMReasoningOutput` tách cứng `grounded_synthesis` (đã kiểm chứng) và `open_world_hypotheses` (nhãn `UNVERIFIED_HYPOTHESIS`, **chỉ gợi ý CLS kiểm chứng, cấm kê đơn/liều**).
  - **Verifier 9 tầng:** `V0` (PHI/ngoại ký tự), `V1` (Fact-ID hợp lệ), `V2` (Số & đơn vị quy đổi 1:1 sai số $\le 0.5\%$), `V3` (Rửa trích dẫn & đảo cực tính phủ định), `V4` (Không bỏ sót cảnh báo đỏ/BLOCK), `V5` (Thuốc trong allow-list), `V6` (Toàn vẹn Tri-State chưa chốt), `V7` (Gắn đúng chỉ số theo xét nghiệm), `V8` (Tách bạch nhận thức & chống bịa y lệnh trong giả thuyết mở).

---

## 8. TRẢI NGHIỆM NGƯỜI DÙNG (`ARTIFACT-FIRST UI`) & 8 MẪU IN PHÁP LÝ

### 8.1. Thiết kế Giao diện Hợp nhất (`frontend/src/`)
- **Thẩm mỹ & nhận diện:** Giao diện sáng trung tính chuẩn y tế (`--bg: #f8fafc`, `--paper: #ffffff`, `--sky: #0284c7`, `--mint: #059669`), hỗ trợ chế độ **Ca đêm (Dark mode)**, giữ linh vật icon vịt pixel (`Duck` / `/vit.svg`), nhãn **`Dữ liệu mô phỏng`** luôn hiển thị ở thanh trên.
- **Màn hình 1 — Bảng Điều phối Khoa phòng (`PatientPicker.tsx`):** Quản lý toàn bộ danh sách bệnh nhân (**110 ca bệnh seed** chuẩn hóa trong `clinical_cases.json`), tìm kiếm nhanh theo tên/PID/mã ca/ICD-10/thuốc/dị ứng, lọc 5 trạng thái (`Tất cả`, `Cần xử lý gấp`, `Ngoại lệ Dược`, `Chờ duyệt / Nháp`, `Ổn định`), phân trang 25 ca/trang.
- **Màn hình 2 — Không gian Bệnh án Thống nhất (`PatientWorkspace.tsx`):** Bố cục 1 cột chính rộng rãi + chuyển ca nhanh & Trợ lý AI mở dạng **`SlideDrawer` (`⌘K`)** với 4 tab cố định cho mọi vai trò:
  1. **`1. Tổng quan & Chẩn đoán` (`Overview.tsx`):** Thẻ chẩn đoán 4 lớp (`StructuredDiagnosis`), sinh hiệu & xét nghiệm kèm cờ biến thiên/MAR Decay, cảnh báo 12 hệ cơ quan & cờ đỏ thực thể vs chức năng, nút **Giả lập CLS (`ClsSimulationModal`)** & **Chuyển khoa SBAR**.
  2. **`2. Y lệnh & An toàn Thuốc` (`Orders.tsx`):** Phiếu y lệnh theo từng dòng, phương án phác đồ chọn 1 chạm, phanh an toàn 6 lớp hiển thị ngay trên từng dòng thuốc, nút **Ký số Bác sĩ/Dược sĩ**, **Structured Override**, **STAT Break-the-Glass**, Hàng đợi Ngoại lệ Dược sĩ.
  3. **`3. MAR 24h & Chăm sóc` (`UnifiedNursing.tsx`):** Luồng 1 là Lịch tiêm MAR 24h chia 4 cữ kèm kiểm tra 5 Đúng & hoãn liều `DoseHeld`; Luồng 2 là Ghi nhận sinh hiệu & nước tiểu Foley (tự báo KDIGO AKI), Kế hoạch Chăm sóc NANDA/NIC/NOC & Soạn Phiếu chăm sóc 09/BV-01.
  4. **`4. Nhật ký` (`Activity.tsx`):** Dòng thời gian kiểm toán bất biến `EventStore` và lịch sử phê duyệt.
- **Quản trị an toàn tại giao diện:** `KillSwitchModal` (bật/tắt nóng Làn 2 LLM hoặc R&D Lab) & hộp thoại Reset dữ liệu mô phỏng.

### 8.2. Tám Biểu mẫu In Pháp lý Chuẩn BYT (`frontend/src/ward/print/`)
Mọi mẫu in tự động điền khoảng trống thiếu bằng ký hiệu **`[___]`** (cấm AI bịa điền khống) và in kèm mã băm **`audit_sha256`** ở chân trang:
1. `cls_order`: Phiếu Chỉ định Cận lâm sàng (kèm 3 lý do lâm sàng).
2. `opd_prescription`: Đơn thuốc Ngoại trú (Thông tư 52/2017/TT-BYT — 1 chữ ký Bác sĩ).
3. `inpatient_treatment_sheet`: Tờ Điều trị / Y lệnh Nội trú diễn tiến từng ngày.
4. `mar_24h_chart`: Bảng MAR & Công khai thuốc 24h (4 cữ + đối kiểm 5 Đúng).
5. `nursing_care_sheet_09`: Phiếu Chăm sóc Điều dưỡng (Thông tư 32/2023/TT-BYT — Mẫu 37/BV2 – 38/BV2 · NANDA/NIC/NOC).
6. `sbar_handover_sheet`: Phiếu Bàn giao Chuyển khoa SBAR (kèm PKTail & CLS đang chờ).
7. `discharge_summary_01`: Giấy Tổng kết Bệnh án (Mẫu số 01/BV-BYT).
8. `discharge_instructions_patient`: Tờ Dặn dò Ra viện 4 buổi (Sáng–Trưa–Chiều–Tối & 5 Cờ đỏ cấp cứu).

---

## 9. HẠ TẦNG API, TÍCH HỢP HIS & BẢO MẬT QUẢN TRỊ

### 9.1. Tích hợp HIS Chỉ-Đọc (`IHISReadPort` · `HL7 FHIR R4` · `CDS Hooks 2.0`)
- **`HisStagingAdapter`:** Kết nối chỉ-đọc `SELECT` tới 3 View chuẩn hóa (`v_cp_encounter_context`, `v_cp_lab_results`, `v_cp_imaging_orders`) kèm quy tắc ánh xạ đa viện `knowledge/hospital_tenants/<tenant_id>/mapping_rules.yaml`.
- **`SandboxHISAdapter`:** Cầu nối đọc dữ liệu sandbox qua `EncounterRepository` cho môi trường phát triển/demo không chạm `WardService`.
- **HL7 FHIR R4 & CDS Hooks 2.0:** `FHIRMapper` chuyển đổi 2 chiều `Encounter` $\leftrightarrow$ `FHIR Bundle`; `CDSHooksService` cung cấp endpoint discovery & `order-select` hook.

### 9.2. Hệ thống REST API (`/api/v1/` — 10 Routers + Unified Chat, 81 Endpoints)
- **`ward_router.py` (`/api/v1/ward`):** Quản lý hồ sơ ca bệnh, chỉnh sửa/xác nhận/override/STAT y lệnh, cập nhật chẩn đoán lan truyền, giả lập & xử lý `cls-event`, hoàn thành/hoãn task MAR 24h, ghi nhận Foley/sinh hiệu, chuyển khoa SBAR, xuất viện TTL 48h, xuất FHIR/In, và quản trị Kill Switches.
- **`chat_api.py` (`/api/v1/chat`):** Endpoint hội thoại hợp nhất tự động định tuyến theo `role` (`doctor_order`, `doctor_drug`, `nurse`), kết hợp `TaskRouter` (`JevTaskClassifier` trên `config/routing.yaml`) và `GraphGuidedHybridRetriever`.
- **`safety_router.py` (`/api/v1/safety`):** Kiểm tra tương tác/dị ứng thuốc độc lập & CDS Hooks 2.0.
- **`workflow_router.py` (`/api/v1/workflow`):** Điều phối 5 giai đoạn, 4 Human Gates và chạy từng agent.
- **`kg_router.py` (`/api/v1/kg`) & `nlp_router.py` (`/api/v1/nlp`):** Truy vấn đồ thị lâm sàng (nodes, patient-subgraph, IV, lactation, QĐ 5948) và trích xuất NegEx NLP.
- **`pharmacist_router.py`, `nurse_router.py`, `care_plans_router.py`, `encounters_router.py`, `events_router.py`:** Phục vụ tra cứu tài liệu chuyên biệt, lập phiếu chăm sóc CP03, truy vấn EMR và nhật ký sự kiện `EventStore`.

### 9.3. Bảo mật & Tuân thủ Pháp lý
- **Xác thực & Chống giả mạo (`auth.py` · `identity.py`):** Header chuẩn với `HmacTokenVerifier` (tách biệt thẩm quyền từng vai ở mọi API ghi).
- **Chống Duplicate Submit (`IdempotencyStore`):** Khóa idempotency trên các thao tác ký y lệnh, `STAT`, xác nhận task; trả `HTTP 409 Conflict` có chọn lọc khi trạng thái phiên bản dữ liệu thay đổi giữa chừng.
- **Zero-PHI & Prompt Guard:** `pii_redactor` che định danh cả đầu vào lẫn đầu ra (`V0`); `prompt_guard` chặn prompt injection trước mọi lời gọi `LLMGateway`.

---

## 10. BỘ KIỂM ĐỊNH CHẤT LƯỢNG & TIÊU CHÍ NGHIỆM THU HIỆN HÀNH

### 10.1. Cổng Khóa Kiến trúc & Chất lượng Tự động (`CI AST` & Test Suites)
- **31 Hợp đồng Kiến trúc AST (`46` test cases trong `tests/architecture/test_architecture_contracts.py`):**
  - Cấm import ngang giữa `doctor/`, `pharmacy/`, `nursing/`; cấm `core/domain/` thực hiện I/O hoặc import ra ngoài; cấm `presentation/` gọi thẳng `infrastructure`/`clinical_domains`.
  - Cấm tái sinh shims cũ, `context_assembler.py`, `doctor/scoring.py`, `nurse_routing.yaml`, cấm hoàn toàn `import faiss`, cấm gọi HTTP LLM ngoài `core/infrastructure/llm/client.py`.
  - Khóa Size Budget (`<= 500` dòng/file, `<= 90` dòng/hàm) trên cụm module đã trùng tu (`WardService`, `WardCoordinator`, `ClinicalFacades`, `OrganIntelligence`, `NursingHybridRetriever`, `CanonicalEntityResolver`).
  - **Knowledge Linter:** Tổng dung lượng `knowledge/` strictly `< 2.00 MB` (hiện **1.667 MB**), `0` file trùng MD5, 100% `source_id` có trong `sources.yaml`, `>= 60` Disease Cards khớp `icd10_catalogue.yaml`, `>= 180` mã `FIND_*` đa phương thức.
- **Trạng thái kiểm thử hiện tại:** `uv run pytest -q` đạt **697 passed, 0 failed**; `frontend` (`tsc -b && vite build`) biên dịch sạch **0 lỗi**.

### 10.2. Giới hạn & Các Điểm Cần Hoàn tất Trước Khi Vào Bệnh viện Thật (Pilot Checklist)
1. **Chống chỉ định bản quyền tài liệu thương mại:** Không đưa nội dung nguyên văn UpToDate, eviQ, OH lên giao diện/Qdrant nếu chưa có giấy phép bằng văn bản; chỉ hiển thị tên tài liệu để chuyên gia tự đối chiếu.
2. **Hạ tầng Triển khai Nội viện:** Khi đóng gói vào bệnh viện, chuyển `Qdrant` từ local folder sang **Qdrant Server** (tránh lock đa worker), cấu hình kết nối `HisStagingAdapter` tới 3 View SQL chỉ-đọc của HIS thật, và nạp khóa LLM hợp lệ vào Secret Manager nội viện để bật trọn vẹn Làn 2.
3. **Thẩm định Y khoa Đa trung tâm:** Rà soát lâm sàng nội viện đối với 44 thẻ bệnh và 131 mã `FIND_*` mới mở rộng trước khi chuyển `enable_experimental_rd` hoặc mở rộng sang bệnh án thật ngoài danh sách ca mô phỏng.
