# AGENTS.md — BẢN ĐỒ KIẾN TRÚC & SỔ TAY ĐÓNG GÓP CHO AI AGENTS

> [!NOTE]
> **TÀI LIỆU HƯỚNG DẪN DÀNH CHO AI AGENTS & DEVELOPERS**  
> Tài liệu này cung cấp bức tranh toàn cảnh về kiến trúc hệ thống CarePulse, luồng dữ liệu lâm sàng, ranh giới phân tầng và sổ tay thực hành giúp các AI Agent hiểu đúng ngữ cảnh, định vị chuẩn xác thành phần và tự tin đóng góp xây dựng hệ thống một cách hiệu quả, an toàn.

---

## 1. TỔNG QUAN HỆ THỐNG & TRIẾT LÝ THIẾT KẾ

CarePulse là **Hệ sinh thái Trợ lý Lâm sàng Đa tác nhân (Multi-Agent Clinical AI Co-Pilot)** hỗ trợ toàn diện quy trình điều trị nội trú và tái khám ngoại trú:

```mermaid
flowchart LR
    A["Dữ liệu Ca bệnh (EMR/FHIR)"] --> B["Khử định danh (Zero-PHI Airlock)"]
    B --> C["Hội đồng Đa tác nhân (Clinical Agents)"]
    D["Tri thức Chuẩn (Knowledge Graph & Rules)"] --> C
    C --> E["Đề xuất Phác đồ (Draft)"]
    E --> F{"Human Gate (Bác sĩ / Dược sĩ / Điều dưỡng)"}
    F -->|Ký số duyệt| G["Y lệnh Chính thức & Event Store"]
    F -->|Điều chỉnh| C
```

### Ba Nguyên lý Nền tảng:
1. **"AI Soạn thảo — Chuyên gia Y tế Chốt quyền" (Human-in-the-Loop):**  
   Mọi khuyến cáo điều trị, chẩn đoán, y lệnh hay kế hoạch chăm sóc do AI đề xuất đều bắt đầu ở trạng thái **Bản nháp (Draft)**. Quyết định chuyên môn và hiệu lực thi hành luôn thuộc về Bác sĩ, Dược sĩ lâm sàng hoặc Điều dưỡng viên qua các Cổng Kiểm soát Con người (Human Gates).
2. **An toàn Y tế là Thuộc tính Thiết kế Cốt lõi (Safety by Design):**  
   Hệ thống triển khai tại môi trường bệnh viện thực tế (như Bệnh viện Đa khoa Quốc tế Vinmec Central Park). An toàn không phải là sự cấm đoán, mà là logic nghiệp vụ tiền định: kiểm tra tương tác thuốc (DDI), cảnh báo suy thận theo eGFR và bảo vệ quyền riêng tư người bệnh (Luật Khám bệnh, chữa bệnh 2023, HIPAA).
3. **Triết lý Lập trình Ponytail (The Smallest Complete Change):**  
   Giải pháp tối ưu là giải pháp tốn ít dòng mã mới nhất nhưng giải quyết trọn vẹn bài toán. Ưu tiên tái sử dụng các thành phần sẵn có trong codebase, không tạo trừu tượng hóa thừa thãi, xóa mã thừa và luôn có kiểm thử đi kèm.

---

## 2. BẢN ĐỒ PHÂN TẦNG KIẾN TRÚC (CLEAN ARCHITECTURE)

Hệ thống được tổ chức mạch lạc theo 4 phân vùng chính, tuân thủ nguyên tắc phụ thuộc một chiều (Dependency Rule: `presentation` $\rightarrow$ `core`, core hoàn toàn độc lập với web framework và UI):

```mermaid
flowchart TD
    subgraph UI ["Giao diện Người dùng (frontend/src/)"]
        W1["Unified Chatbox (chat/)"]
        W2["Ward Context Drawer (ward/)"]
        W3["Role Switcher (Doctor / Pharmacist / Nurse)"]
    end

    subgraph API ["Tầng Trình diễn (backend/app/presentation/)"]
        R["FastAPI Main & 9 REST Routers"]
    end

    subgraph CORE ["TẦNG NGHIỆP VỤ LÕI (core/)"]
        direction TB
        subgraph DOMAIN ["1. Domain Layer (core/domain/)"]
            D1["Encounter Aggregate Root"]
            D2["Entities: VitalSigns, LabValue, Order"]
            D3["DomainEvent & GateStatus"]
            D4["Ports: EncounterRepository"]
        end
        subgraph AGENTS ["2. Agent Layer (core/agents/)"]
            A1["ClinicalOrchestrator & Blackboard"]
            A2["8 Clinical Agents (Diagnostic, OrderBuilder, ...)"]
            A3["AgentPipeline & Interceptors"]
        end
        subgraph CLINICAL ["3. Clinical Contexts (core/clinical_domains/)"]
            C1["doctor/: Scoring CURB-65, NegEx NLP"]
            C2["pharmacy/: Safety Grid DDI, eGFR, BHYT"]
            C3["nursing/: NANDA/NIC/NOC, 5 Đúng, SOP"]
        end
        subgraph INFRA ["4. Infrastructure Layer (core/infrastructure/)"]
            I1["Event Store (Append-Only)"]
            I2["Knowledge Graph & DrugNormalizer"]
            I3["LLM Airlock Gateway & PII Redactor"]
            I4["Repositories (SQLite & InMemory)"]
            I5["FHIR R4 Mapper & Gate FSM"]
        end
    end

    subgraph KNOWLEDGE ["Kho Tri thức Chuẩn (knowledge/)"]
        K1["shared_standards/ (LOINC, ICD-10, Contraindications)"]
        K2["doctor/, pharmacist/, nurse/"]
    end

    subgraph BENCHMARKS ["Bộ Dữ liệu Ngoại tuyến & Evals"]
        B1["datasets/benchmarks/ (DDXPlus, WHO ICD-10)"]
        B2["evals/datasets/ (Golden QA, Shadow Mode)"]
    end

    UI --> API
    API --> CORE
    AGENTS --> DOMAIN
    AGENTS --> CLINICAL
    AGENTS --> INFRA
    INFRA --> KNOWLEDGE
```

### 2.1. Tầng Nghiệp vụ Lõi (`core/`)
- **`core/domain/` (Miền Nghiệp vụ Thuần túy):**
  - Aggregate Root `Encounter`: Đại diện cho một đợt khám/nội trú của bệnh nhân. Quản lý sinh hiệu (`VitalSigns`), xét nghiệm (`LabValue`), chẩn đoán (`Diagnosis`) và y lệnh thuốc/can thiệp (`Order`).
  - `events.py`: Định nghĩa các sự kiện nghiệp vụ bất biến (`DomainEvent`, `Actor`, `Provenance`).
  - `gates.py`: Định nghĩa 4 Cổng Kiểm soát Con người (`GATE_3`, `GATE_4`, `GATE_6`, `GATE_5`).
  - `ports.py`: Hexagonal Driven Ports (`EncounterRepository`).
- **`core/agents/` (Điều phối Đa tác nhân):**
  - `orchestrator.py`: `ClinicalOrchestrator` dẫn dắt ca bệnh qua 5 giai đoạn lâm sàng.
  - `blackboard.py`: `EncounterBlackboard` lưu trữ bộ nhớ làm việc chia sẻ theo từng ca bệnh.
  - `pipeline.py`: `AgentPipeline` và các `PipelineInterceptor` kiểm tra an toàn trước/sau khi agent thực thi.
  - `clinical/`: 8 Clinical Agents độc lập thực hiện các nhiệm vụ chuyên biệt:
    - `DiagnosticAgent`: Trích xuất thực thể, tính điểm CURB-65/PSI, gợi ý ICD-10.
    - `OrderBuilderAgent`: Soạn nháp phác đồ điều trị, kích hoạt kiểm tra an toàn thuốc.
    - `NursingPlannerAgent`: Phân rã y lệnh thành lịch tiêm truyền 24h và kế hoạch chăm sóc NIC/NOC.
    - `DeltaMonitoringAgent`: Theo dõi biến thiên cận lâm sàng ($\Delta\text{Lab}$), đánh giá tiêu chí xuống thang kháng sinh tiêm sang uống (IV-to-PO).
    - `DischargeAgent`: Soạn thảo Tổng kết bệnh án (Mẫu số 01/BV-BYT) và đơn thuốc xuất viện kèm dặn dò dấu hiệu cảnh báo.
    - `NurseAssistantAgent`: Trợ lý điều dưỡng tra cứu quy trình kỹ thuật SOP (CP03) và chuẩn hóa y lệnh.
    - `PharmacistConsultantAgent`: Trợ lý dược lâm sàng tra cứu quyền lợi BHYT và cơ chế tương tác thuốc.
    - `CareNoteDrafterAgent`: Soạn thảo Phiếu chăm sóc điều dưỡng (Mẫu số 09/BV-01) qua CP03 Hybrid RAG (`UnifiedQdrantStore` Dense ONNX + Sparse BM25 + RRF) và Lost-in-the-Middle.
- **`core/clinical_domains/` (Quy chuẩn Chuyên môn Lâm sàng):**
  - `doctor/`: Phân biệt chẩn đoán 8 bước (`hybrid_pipeline.py`), NLP y khoa NegEx (`nlp.py`), kết hợp phân hệ `scoring/` (CURB-65, PSI, qSOFA, NEWS2...).
  - `pharmacy/`: Phanh an toàn thuốc tiền định (`safety_grid.py`) và `safety_checkers/` (DDI QĐ 5948/DDInter, chỉnh liều thận eGFR QĐ 2147, dị ứng R1/SCAR, tương kỵ IV Y-site, gan/thai kỳ, BHYT TT 20/2022 cập nhật TT 37/2024).
  - `pharmacy/knowledge_graph/`: đồ thị tri thức dược sĩ NetworkX (TT 20/2022, QĐ 5948, TT 26/2025, Dược thư, tờ HDSD) và thư viện 29 hướng dẫn chẩn đoán, điều trị của Bộ Y tế; `retrieval.run()` trả dữ kiện kèm `source`. Xem README cùng thư mục.
  - `organ_intelligence/`: Ma trận 12 hệ cơ quan & 3 lớp rào YAML (tác hại thuốc, xung đột liên cơ quan, cờ đỏ thực thể vs chức năng).
  - `nursing/`: Cơ sở tri thức NANDA-I / NIC / NOC (`care_plan_kb.py`), kiểm tra quy tắc 5 Đúng (`order_checker.py`), trợ lý kỹ thuật điều dưỡng (`assistant/`), quy trình bệnh phòng nội trú (`ward/`).
- **`core/infrastructure/` (Hạ tầng Kỹ thuật & Cầu nối):**
  - `events/`: Event Store bất biến dạng Append-Only (`SqliteEventStore`, `EventBus`).
  - `fhir/`: Tương thích chuẩn quốc tế HL7 FHIR R4 (`FHIRMapper`, `FHIRClient`).
  - `governance/`: Bảo mật dữ liệu (`pii_redactor.py`, `rbac.py`).
  - `kg/`: Knowledge Graph xây dựng trên NetworkX (`KnowledgeGraphService`) và bộ chuẩn hóa biệt dược sang hoạt chất ATC (`DrugNormalizer`).
  - `llm/`: Cổng kết nối LLM an toàn (`LLMAirlockGateway`, `GeminiClient`).
  - `repositories/`: Bộ lưu trữ ca bệnh EMR Sandbox (`InMemoryEncounterRepository`, `SqliteEncounterRepository`).

### 2.2. Tầng Trình diễn (`backend/app/presentation/`)
- Xây dựng trên FastAPI. Giữ controller và router mỏng: chỉ tiếp nhận HTTP Request, validate schema và điều phối gọi xuống tầng `core/`.
- 10 REST Routers (`backend/app/presentation/api_v1/routers/`) + `chat_api.py` (`81` endpoints):
  - `chat_router.py`: Endpoint hội thoại thống nhất `/api/v1/chat` tự động định tuyến theo vai trò (Bác sĩ, Dược sĩ, Điều dưỡng).
  - `encounters_router.py`: Quản lý danh sách ca bệnh và hồ sơ EMR.
  - `workflow_router.py`: Điều phối 5 giai đoạn lâm sàng và phê duyệt Human Gates.
  - `safety_router.py`: Endpoint độc lập kiểm tra an toàn tương tác thuốc.
  - `care_plans_router.py`: Lập và cập nhật phiếu chăm sóc điều dưỡng.
  - `kg_router.py`: Truy vấn Knowledge Graph và trích xuất mạng lưới liên kết ca bệnh.
  - `nlp_router.py`: Trích xuất triệu chứng và mã hóa ICD-10 từ văn bản tự do.
  - `nurse_router.py`: Router chuyên biệt cho các tác vụ điều dưỡng.
  - `pharmacist_router.py`: Router chuyên biệt cho dược lâm sàng.

### 2.3. Tầng Giao diện Người dùng (`frontend/`)
- Xây dựng trên React 19, TypeScript, Tailwind CSS và Assistant-UI.
- Giao diện Hợp nhất Đa vai trò (Unified Clinical Co-Pilot Interface):
  - `chat/`: Chatbox trung tâm với khả năng chuyển đổi vai trò (Bác sĩ, Dược sĩ, Điều dưỡng), tích hợp streaming và kiểm tra an toàn Zero-PHI phía máy khách.
  - `ward/`: Ngăn kéo hồ sơ bệnh phòng (Ward Drawer) hiển thị ca lâm sàng đính kèm, diễn tiến 5 giai đoạn, các thẻ y lệnh nháp, lịch trình tiêm truyền và hộp thoại ký số Human Gates (`GATE_3`, `GATE_4`, `GATE_6`, `GATE_5`).
  - `components/` & `features/`: Các thành phần trực quan hóa đồ thị Knowledge Graph, thẻ chỉ số sinh hiệu và theo dõi biến thiên cận lâm sàng.

### 2.4. Phân tầng Bốn Trụ Cột: DATA, KG, AI CORE và DATASETS/EVALS
Hệ thống phân tách triệt để thành 4 trụ cột kiến trúc:
1. **TRỤ CỘT 1: DATA (Cơ sở Dữ liệu Vận hành, Dược viện & Runtime — `data/`):**
   - Quản lý trong `data/` (được đưa vào `.gitignore`, ngoại trừ các tệp schema DDL và seed mẫu):
     - `data/patients/`: Cơ sở dữ liệu quan hệ hồ sơ bệnh nhân, đợt khám (`encounters`), sinh hiệu (`vitals`), xét nghiệm (`labs`), y lệnh (`orders`), phiếu chăm sóc (`care_notes`) và dữ liệu hạt giống demo (`seeds/clinical_cases.json`).
     - `data/ai_state/`: `thin_ai_state.db` (Append-only EventStore, DerivedTimeline và AI Audit).
     - `data/pharmacist/`: Cơ sở dữ liệu Dược viện & Quản lý thuốc (`formulary.db`), bảng tra cứu tương tác sâu (`ddinter.sqlite`), quy định thanh toán BHYT Thông tư 20/2022/TT-BYT, và tài liệu văn bản Dược gốc (`bronze/`).
     - `data/nurse/`: Tài nguyên vận hành điều dưỡng gồm gold chunks (`data/nurse/gold/`) và tài liệu quét thô OCR NANDA-NIC-NOC (`bronze/`).
     - `data/vector_store/`: Kho vector cục bộ Qdrant (`data/vector_store/qdrant_local/`).
2. **TRỤ CỘT 2: KG (Tri thức Y khoa Chuẩn hóa & Đồ thị Suy luận — `knowledge/`):**
   - Dung lượng tinh gọn (< 2 MB), 100% human-readable (YAML, CSV cấu trúc, English `snake_case`), 100% kiểm soát phiên bản trong Git.
   - Nằm tại `knowledge/shared_standards/`, `doctor/`, `pharmacist/`, `nurse/`.
   - Độc lập với bệnh nhân cụ thể. Chứa quy tắc chẩn đoán, ontology quốc tế (LOINC, ICD-10 core), ma trận tương tác thuốc DDI, quy định BHYT, ngưỡng suy thận eGFR, bảng chống chỉ định bệnh lý và giao thức chăm sóc NANDA/NIC/NOC.
   - **Đây là nguồn DUY NHẤT để dựng Clinical Knowledge Graph trong bộ nhớ và lưới an toàn Deterministic.**
3. **TRỤ CỘT 3: AI CORE (Bộ não Lâm sàng Co-Pilot — `core/`):**
   - Điều phối đa tác nhân (`ClinicalOrchestrator`), 3-Tier RAG Engine, Phanh an toàn tiền định (`SafetyGrid`), Zero-PHI Airlock Gateway và bộ kiểm định Post-LLM Verifier.
4. **TRỤ CỘT 4: DATASETS & EVALS (Bộ Dữ liệu Ngoại sinh & Kiểm định Chất lượng — `datasets/` & `evals/`):**
   - `datasets/benchmarks/`: Bộ dữ liệu nghiên cứu ngoại tuyến (DDXPlus 107 MB synthetic patients, WHO ICD-10 full 14.6 MB CSV / 13 MB JSON, MIMIC-IV demo, PrimeKG). Tuyệt đối không nạp trực tiếp vào đồ thị an toàn vận hành bệnh viện.
   - `evals/datasets/`: Bộ dữ liệu chuẩn đánh giá định kỳ (`pharmacy_golden_qa.jsonl`, `nursing_fake_care_notes.json`) và kịch bản kiểm toán lâm sàng Vinmec shadow mode.

---

## 3. BA NGUYÊN TẮC AN TOÀN LÂM SÀNG CỐT LÕI

Để đảm bảo các tính năng bạn xây dựng luôn vận hành an toàn và tin cậy, hãy nắm vững 3 nguyên lý sau:

### 1. Phanh An toàn Tiền định (Deterministic Safety Grid over Probabilistic LLM)
- Các tương tác thuốc nguy hiểm (như dùng đồng thời kháng sinh Quinolone với thuốc chống đông gây tăng nguy cơ xuất huyết) hoặc chống chỉ định theo eGFR suy thận được kiểm tra bằng code Python thuần và Knowledge Graph (`core/clinical_domains/pharmacy/safety_grid.py`).
- Kết quả phanh an toàn ở mức `blocked` hoặc `CRITICAL` là bất biến. AI không được quyền giải thích giảm nhẹ hay ghi đè một cảnh báo an toàn tiền định.

### 2. Cổng Kiểm soát Con người (Human-in-the-Loop Gates)
- Mọi kết quả do AI sinh ra chỉ có giá trị tham khảo/soạn nháp. Chỉ khi nhân viên y tế có thẩm quyền ký xác nhận tại các Human Gate thì y lệnh và kế hoạch điều trị mới có hiệu lực thi hành:
  - `GATE_3`: Bác sĩ chốt chẩn đoán.
  - `GATE_4`: Đồng thuận 3 bên (Bác sĩ, Dược sĩ, Điều dưỡng) duyệt y lệnh dùng thuốc.
  - `GATE_6`: Bác sĩ duyệt xuống thang kháng sinh (IV-to-PO).
  - `GATE_5`: Bác sĩ trưởng ca duyệt tổng kết bệnh án xuất viện.

### 3. Bảo vệ Thông tin Bệnh nhân (Zero-PHI Airlock)
- Tên thật, số CMND/CCCD, số điện thoại, địa chỉ cụ thể không bao giờ được gửi trực tiếp lên API của các mô hình ngôn ngữ lớn bên ngoài. Luôn sử dụng bộ lọc `pii_redactor.py` để ẩn danh thông tin (chỉ giữ lại tuổi, giới tính, thông số sinh hiệu và kết quả xét nghiệm cần thiết).

---

## 4. SỔ TAY ĐÓNG GÓP & MỞ RỘNG TÍNH NĂNG (HOW-TO GUIDE)

Khi được giao nhiệm vụ bổ sung hoặc nâng cấp một tính năng, bạn có thể thực hiện theo các bước chuẩn sau:

### 4.1. Thêm một Clinical Agent mới
1. Tạo file agent mới trong `core/agents/clinical/` kế thừa từ `BaseClinicalAgent` (trong `core/agents/base.py`).
2. Hiện thực phương thức `_execute(self, context: ClinicalContext) -> AgentResult`.
3. Đăng ký thông tin agent (Name, Role, Description) vào `core/agents/registry.py`.
4. Nếu agent tham gia vào quy trình 5 giai đoạn, tích hợp vào `ClinicalOrchestrator` (`core/agents/orchestrator.py`).
5. Luôn gắn kèm metadata `provenance` chỉ rõ nguồn gốc khuyến cáo (`source_id` trỏ đến guideline trong `knowledge/`).
6. Viết ít nhất 1 bài kiểm thử tự động trong `tests/agents/`.

### 4.2. Thêm một REST API Router mới
1. Tạo file router trong `backend/app/presentation/api_v1/routers/`.
2. Định nghĩa các Pydantic DTO nhận/trả dữ liệu.
3. Sử dụng các dịch vụ hoặc repository từ `core/domain/` hoặc `core/infrastructure/`, giữ cho router không chứa logic lâm sàng phức tạp.
4. Đăng ký router mới vào `backend/app/presentation/main.py`.
5. Viết test case xác thực endpoint trong `tests/presentation/`.

### 4.3. Bổ sung Quy tắc An toàn Thuốc hoặc Cận lâm sàng
1. Đối với tương tác thuốc mới: Cập nhật ma trận tại `core/clinical_domains/pharmacy/interactions.py`.
2. Đối với ngưỡng chỉnh liều suy thận: Cập nhật bảng tra cứu eGFR tại `core/clinical_domains/pharmacy/renal.py`.
3. Đối với biệt dược mới: Đăng ký ánh xạ từ tên thương mại sang hoạt chất quốc tế (ATC code) trong `core/infrastructure/kg/drug_normalizer.py`.
4. Viết test case kiểm chứng trong `tests/clinical/pharmacy/`.

### 4.4. Hỗ trợ Đa Đợt Khám (Outpatient & Multi-Encounter Tracking)
- Khi mở rộng tính năng theo dõi bệnh nhân ngoại trú hoặc tái khám nhiều lần:
  - Sử dụng phương thức `get_encounters_by_patient_id(patient_id)` trong `EncounterRepository` (`core/domain/ports.py` và các adapter trong `core/infrastructure/repositories/`).
  - Cho phép AI truy xuất tóm tắt đợt điều trị trước (`DischargeSummary`) để nhắc nhở bác sĩ các diễn tiến quan trọng mà vẫn đảm bảo phân định rõ ràng giữa các đợt khám (`encounter_id`).

---

## 5. MA TRẬN ĐỊNH VỊ NHANH (QUICK NAVIGATION MATRIX)

| Bạn muốn làm gì? | Vị trí File / Thư mục tương ứng | Thành phần liên quan |
|---|---|---|
| **Thay đổi thông tin ca bệnh, sinh hiệu, chẩn đoán** | `core/domain/encounter.py` | `Encounter`, `VitalSigns`, `Diagnosis`, `Order` |
| **Thêm sự kiện nghiệp vụ hoặc cổng duyệt mới** | `core/domain/events.py`, `gates.py` | `DomainEvent`, `GateStatus`, `GATES` |
| **Chỉnh sửa logic điều phối đa tác nhân** | `core/agents/orchestrator.py`, `blackboard.py` | `ClinicalOrchestrator`, `EncounterBlackboard` |
| **Cải tiến logic chẩn đoán hoặc tính điểm lâm sàng** | `core/agents/clinical/diagnostic.py`, `core/clinical_domains/doctor/` | `DiagnosticAgent`, `scoring.py`, `nlp.py` |
| **Nâng cấp phác đồ điều trị hoặc kiểm tra an toàn thuốc** | `core/agents/clinical/order_builder.py`, `core/clinical_domains/pharmacy/` | `OrderBuilderAgent`, `safety_grid.py`, `interactions.py` |
| **Cập nhật kế hoạch chăm sóc hoặc quy trình điều dưỡng** | `core/agents/clinical/nursing_planner.py`, `core/clinical_domains/nursing/` | `NursingPlannerAgent`, `care_plan_kb.py`, `order_checker.py` |
| **Mở rộng theo dõi biến thiên $\Delta\text{Lab}$ hoặc xuất viện** | `core/agents/clinical/delta_monitoring.py`, `discharge.py` | `DeltaMonitoringAgent`, `DischargeAgent` |
| **Tối ưu Knowledge Graph hoặc chuẩn hóa dược** | `core/infrastructure/kg/` | `KnowledgeGraphService`, `DrugNormalizer` |
| **Thêm hoặc sửa REST API endpoint** | `backend/app/presentation/api_v1/routers/` | Các FastAPI APIRouter |
| **Điều chỉnh giao diện người dùng** | `frontend/src/` | React 19 Components (`chat/`, `ward/`, `components/`) |
| **Cập nhật dữ liệu danh mục chuẩn** | `knowledge/shared_standards/` | LOINC, ICD-10, Evidence Bridge |

---

## 6. QUY TRÌNH KIỂM CHỨNG TRƯỚC KHI TẠO COMMIT (PRE-COMMIT WORKFLOW)

Trước khi hoàn tất bất kỳ thay đổi nào, hãy thực hiện quy trình kiểm tra 3 bước tinh gọn:

```bash
# Bước 1: Chạy toàn bộ bộ kiểm thử tự động (697 passed, gồm 31 hợp đồng kiến trúc AST, CLS đa phương thức & QA Matrix v4.1)
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
uv run pytest -q

# Bước 2: Kiểm tra biên dịch TypeScript của Frontend
cd frontend && npm run build && cd ..

# Bước 3: Tạo commit cục bộ trên branch hiện tại (research)
git status
git add <các_file_thay_đổi>
git commit -m "feat/fix/refactor: mô tả súc tích thay đổi"
```

> **GHI CHÚ QUAN TRỌNG:**  
> Mọi commit được lưu trữ an toàn tại local git repository trên branch `research`. Không thực hiện lệnh `git push` lên máy chủ từ xa trừ khi có yêu cầu trực tiếp từ người dùng.
