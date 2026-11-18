# AGENTS.md — BẢN QUY CHUẨN BẤT BIẾN, AN TOÀN Y TẾ & BẢN ĐỒ KIẾN TRÚC CHO AI AGENTS

> [!CAUTION]
> **VĂN BẢN QUY PHẠM CAO NHẤT TRONG CODEBASE CAREPULSE.**  
> Mọi AI Agent (bao gồm trợ lý lập trình, subagents, prompt engineers và vibe developers) khi làm việc trong repository này **BẮT BUỘC PHẢI THẤU HIỂU VÀ TUÂN THỦ 100%**.  
> Vi phạm bất kỳ điều khoản nào sẽ bị hệ thống kiểm soát CI/CD và runtime interceptor chặn cứng ngay lập tức.

---

## 1. TUYÊN NGÔN SỨ MỆNH & TẦM QUAN TRỌNG VỀ BẢO MẬT Y TẾ

CarePulse không phải là một chatbot thông thường. Đây là **Hệ sinh thái Trợ lý Lâm sàng Đa tác nhân (Multi-Agent Clinical AI Co-Pilot) & Hệ điều hành Bệnh phòng Nội trú** được thiết kế để triển khai trực tiếp tại các bệnh viện tiêu chuẩn quốc tế (như **Bệnh viện Đa khoa Quốc tế Vinmec Central Park**).

### Trọng trách Sinh tử trong Y khoa:
1. **Một dòng code sai có thể tước đoạt tính mạng người bệnh:** Trong lâm sàng, nếu AI gợi ý kê nhầm kháng sinh Levofloxacin cho bệnh nhân đang dùng thuốc chống đông Warfarin $\rightarrow$ Ức chế chuyển hóa men gan CYP2C9 $\rightarrow$ Tăng vọt chỉ số đông máu INR $\rightarrow$ **Xuất huyết não đe dọa tính mạng người bệnh**.
2. **Trách nhiệm pháp lý hình sự về Dữ liệu Y tế:** Dữ liệu bệnh nhân (Họ tên, CCCD, SĐT, Tiền sử bệnh tật) là **Dữ liệu Nhạy cảm Tối mật** được bảo hộ bởi **Luật Khám bệnh, chữa bệnh 2023**, **Nghị định 96/2023/NĐ-CP** của Chính phủ Việt Nam và tiêu chuẩn quốc tế **HIPAA**. Bất kỳ hành vi để lộ dữ liệu định danh ra API bên ngoài đều cấu thành hành vi vi phạm pháp luật nghiêm trọng.
3. **Nguyên tắc "AI Soạn thảo — Bác sĩ Chốt quyền":** AI trong CarePulse luôn đóng vai trò **Người soạn nháp (Clinical Co-Pilot)**. Quyền quyết định chuyên môn và chữ ký điện tử y tế tối hậu luôn thuộc về con người (Bác sĩ, Dược sĩ, Điều dưỡng).

---

## 2. BẢY BẤT BIẾN AN TOÀN SINH TỬ (THE 7 HARD INVARIANTS)

```mermaid
flowchart TD
    subgraph Invariants ["7 BẤT BIẾN AN TOÀN TỐI CAO (THE 7 HARD INVARIANTS)"]
        INV1["1. Ràng buộc cứng từ KG & Deterministic Safety Grid là Tối thượng (Zero-LLM Override)"]
        INV2["2. Không bao giờ Tự động Phê duyệt (Zero Auto-Approve qua 4 Human Gates)"]
        INV3["3. Truy xuất Nguồn gốc 100% (Strict Provenance có source_id chính thống)"]
        INV4["4. Không để lộ Dữ liệu Định danh (Zero PHI/PII qua Airlock Gateway)"]
        INV5["5. Event Store Bất biến (Append-Only vĩnh viễn, cấm UPDATE/DELETE)"]
        INV6["6. Bảo tồn Ranh giới Thẩm quyền Điều dưỡng vs Bác sĩ (Autonomous vs Order-Required)"]
        INV7["7. Safe Mode Fallback (Tự động thoái lui về an toàn khi thiếu dữ liệu hoặc lỗi)"]
    end
```

### Bất biến 1: Ràng buộc cứng từ Knowledge Graph & Safety Grid là Tối thượng (Zero-LLM Override)
* **Nguyên tắc:** Lưới an toàn tương tác thuốc (DDI), bảng chỉnh liều suy thận theo mức lọc cầu thận (eGFR), và cây dị ứng thuốc là **Code tiền định 100% (Deterministic Pure Python Code & NetworkX Graph)**.
* **Quy chuẩn:** Mô hình ngôn ngữ lớn (LLM) là mô hình xác suất, hoàn toàn **KHÔNG CÓ QUYỀN** bỏ qua, giảm nhẹ, giải thích lại hoặc ghi đè một cảnh báo ở cấp độ `CRITICAL` hay `HARD BLOCK` sinh ra từ Rule Engine. Nếu thuốc bị phanh an toàn chặn $\rightarrow$ Hệ thống lập tức từ chối và đề xuất phác đồ thay thế.

### Bất biến 2: Không bao giờ Tự động Phê duyệt (Zero Auto-Approve & Human Gate Enforcement)
* **Nguyên tắc:** Mọi đề xuất của AI (chẩn đoán, y lệnh thuốc, lịch tiêm truyền, kế hoạch chăm sóc hay xuất viện) đều phải ở trạng thái **Bản nháp (Draft)**.
* **Quy chuẩn:** Y lệnh và quyết định lâm sàng chỉ có hiệu lực thi hành khi được phê duyệt qua 4 Cổng Kiểm soát Con người (Human Gates) với chữ ký điện tử y tế có thẩm quyền (RBAC):
  - `GATE_3`: Bác sĩ điều trị ký chấp thuận chẩn đoán chính & chẩn đoán phân biệt.
  - `GATE_4`: Bác sĩ, Dược sĩ lâm sàng và Điều dưỡng cùng kiểm tra và đồng thuận ký duyệt y lệnh thuốc (3 bên đồng thuận).
  - `GATE_6`: Bác sĩ đi buồng sáng rà soát biến thiên cận lâm sàng ($\Delta\text{Lab}$) và ký quyết định xuống thang kháng sinh tiêm sang uống (IV-to-PO).
  - `GATE_5`: Bác sĩ trưởng ca ký số hoàn tất hồ sơ Tổng kết bệnh án xuất viện.

### Bất biến 3: Truy xuất Nguồn gốc 100% (Strict Provenance Traceability)
* **Nguyên tắc:** Không có nguồn căn cứ $\rightarrow$ Tuyệt đối không hiển thị trên giao diện người dùng.
* **Quy chuẩn:** Mọi khuyến cáo điều trị do AI đề xuất bắt buộc phải gắn kèm siêu dữ liệu `provenance: {"source_ids": ["src-by-cap-2020", ...], "confidence": 0.95, "model": "..."}`. Mã `source_id` phải trỏ trực tiếp đến tài liệu phác đồ chính thống đã thẩm định trong thư mục `knowledge/`.

### Bất biến 4: Không để lộ Dữ liệu Định danh (Zero PHI/PII to External APIs)
* **Nguyên tắc:** Tên người bệnh, số CMND/CCCD, số điện thoại, địa chỉ nhà, ngày tháng năm sinh cụ thể và số thẻ BHYT là thông tin tuyệt mật.
* **Quy chuẩn:** Trước khi gửi bất kỳ ngữ cảnh lâm sàng nào sang LLM (Gemini, Claude, OpenAI), bắt buộc phải đi qua bộ lọc khử định danh `core/infrastructure/governance/pii_redactor.py` và `LLMAirlockGateway`. Dữ liệu phải được làm sạch hoặc thay thế bằng token an toàn (ví dụ: `[PATIENT_1]`, nam, 67 tuổi). AI không bao giờ được nhìn thấy danh tính thật của bệnh nhân.

### Bất biến 5: Event Store Bất biến (Append-Only Enforcement)
* **Nguyên tắc:** Lịch sử lâm sàng là bằng chứng phục vụ kiểm thảo tử vong, thanh tra bảo hiểm y tế và giám định tư pháp.
* **Quy chuẩn:** Mọi Domain Event, quyết định y khoa và audit log được ghi nhận bất biến vào Event Store (`core/infrastructure/events/store.py`). **Tuyệt đối cấm mọi câu lệnh SQL `UPDATE`, `DELETE`, `TRUNCATE` hoặc `DROP` trên cơ sở dữ liệu sự kiện**. Bất kỳ chỉnh sửa nào từ bác sĩ phải được ghi nhận dưới dạng một sự kiện mới bổ sung (Append-Only Event Sourcing).

### Bất biến 6: Bảo tồn Phân định Thẩm quyền (Authority Boundary)
* **Nguyên tắc:** Phân định rạch ròi phạm vi chuyên môn giữa Điều dưỡng viên và Bác sĩ.
* **Quy chuẩn:**
  - Can thiệp tự chủ của điều dưỡng (`AUTONOMOUS`): Đo sinh hiệu, hút đờm dãi, hướng dẫn tập thở, chườm ấm hạ sốt, theo dõi dấu hiệu xuất huyết.
  - Can thiệp bắt buộc có y lệnh bác sĩ (`ORDER_REQUIRED`): Tiêm truyền tĩnh mạch, dùng thuốc kháng sinh, chỉ định cận lâm sàng, thay đổi chế độ ăn bệnh lý.
  - AI không bao giờ được tự ý xóa nhòa ranh giới này hoặc cho phép điều dưỡng thực hiện can thiệp cần y lệnh khi bác sĩ chưa duyệt.

### Bất biến 7: Safe Mode Fallback (Nguyên tắc Thất bại An toàn)
* **Nguyên tắc:** Khi AI không chắc chắn, hệ thống phải lùi bước để con người nắm quyền.
* **Quy chuẩn:** Khi mất kết nối mạng, LLM bị lỗi timeout, điểm tự tin của mô hình thấp ($< 0.7$) hoặc thiếu các chỉ số cận lâm sàng thiết yếu (ví dụ: thiếu xét nghiệm eGFR khi kê thuốc đào thải qua thận) $\rightarrow$ Hệ thống tự động chuyển sang trạng thái `degraded` hoặc `blocked`, phát cảnh báo rõ ràng và bàn giao toàn bộ quyền xử lý cho kíp trực y tế. Tuyệt đối không bao giờ được phép đoán mò!

---

## 3. BẢN ĐỒ CHI TIẾT MỌI THÀNH PHẦN TRONG CODEBASE CAREPULSE

Codebase của CarePulse được tổ chức chuẩn mực theo **4 Trụ cột Clean Architecture** tại `core/`, phân tách hoàn toàn khỏi Tầng Trình diễn (`backend/`) và Giao diện (`frontend/`):

```
CarePulse/
├── core/                                  # TẦNG NGHIỆP VỤ LÕI (Không phụ thuộc Web/UI)
│   ├── contracts.py                       # [KHÓA BẤT BIẾN] Hợp đồng Human Gates & Schemas chuẩn
│   │
│   ├── domain/                            # 1. PURE DOMAIN LAYER (Miền Nghiệp vụ Thuần túy)
│   │   ├── encounter.py                   # Aggregate Root: Encounter, Entities: VitalSigns, LabValue, Diagnosis, Order
│   │   ├── events.py                      # DomainEvent, Actor, Provenance, EventType
│   │   ├── gates.py                       # GateStatus, GATE_ORDER, GATE_MAPPING, GATES
│   │   └── ports.py                       # Hexagonal Driven Ports: EncounterRepository
│   │
│   ├── agents/                            # 2. AGENT ORCHESTRATION LAYER (Điều phối Đa tác nhân)
│   │   ├── base.py                        # ClinicalAgent (ABC) & BaseClinicalAgent (Template Method)
│   │   ├── blackboard.py                  # EncounterBlackboard (Bộ nhớ làm việc chia sẻ theo ca bệnh)
│   │   ├── context.py                     # ClinicalContext (Đã lọc PHI) & AgentResult DTOs
│   │   ├── orchestrator.py                # ClinicalOrchestrator (5 Giai đoạn & 4 Human Gates)
│   │   ├── pipeline.py                    # AgentPipeline & PipelineInterceptor (Pre/Post Execution)
│   │   ├── registry.py                    # AgentSpec siêu dữ liệu & AgentRegistry
│   │   └── clinical/                      # 7 Clinical Agents độc lập (Single Responsibility):
│   │       ├── diagnostic.py              # DiagnosticAgent: Trích xuất thực thể, tính điểm CURB-65, gợi ý ICD-10
│   │       ├── order_builder.py           # OrderBuilderAgent: Soạn nháp phác đồ, kích hoạt DDI Safety Veto
│   │       ├── nursing_planner.py         # NursingPlannerAgent: Phân rã y lệnh thành lịch tiêm 24h & task NIC
│   │       ├── delta_monitoring.py        # DeltaMonitoringAgent: Theo dõi biến thiên Delta-Lab & tiêu chí xuống thang IV-to-PO
│   │       ├── discharge.py               # DischargeAgent: Điền Mẫu số 01/BV-BYT, đơn xuất viện & dặn dò cờ đỏ
│   │       ├── nurse_assistant.py         # NurseAssistantAgent: Trợ lý điều dưỡng tra cứu SOP quy trình CP03
│   │       └── pharmacist_consultant.py   # PharmacistConsultantAgent: Trợ lý dược lâm sàng tra cứu BHYT & DDI
│   │
│   ├── clinical_domains/                  # 3. CLINICAL BOUNDED CONTEXTS (Quy chuẩn Chuyên môn)
│   │   ├── doctor/                        # Phân hệ Bác sĩ:
│   │   │   ├── nlp.py                     # Clinical NLP với thuật toán Medical NegEx nhận diện phủ định
│   │   │   ├── scoring.py                 # Thang điểm lâm sàng: CURB-65, PSI, SMART-COP, qSOFA
│   │   │   └── hybrid_pipeline.py         # Bộ lọc chẩn đoán phân biệt 8 bước (F0 -> F7)
│   │   ├── pharmacy/                      # Phân hệ Dược sĩ:
│   │   │   ├── safety_grid.py             # Deterministic Safety Grid: Phanh an toàn thuốc cấp độ 1
│   │   │   ├── interactions.py            # Ma trận tương tác thuốc - thuốc (DDI Matrix)
│   │   │   ├── renal.py                   # Bảng hiệu chỉnh liều theo chức năng thận (eGFR)
│   │   │   └── bhyt.py                    # Quy chế thanh toán BHYT Thông tư 20/2022/TT-BYT
│   │   └── nursing/                       # Phân hệ Điều dưỡng:
│   │       ├── care_plan_kb.py            # Cơ sở tri thức NANDA-I, NIC, NOC
│   │       ├── order_checker.py           # Bộ kiểm tra an toàn dùng thuốc 5 Đúng (5 Rights)
│   │       └── assistant/                 # Trợ lý điều dưỡng tương tác (Tra cứu CP03, textnorm, guards)
│   │
│   └── infrastructure/                    # 4. TECHNICAL INFRASTRUCTURE (Hạ tầng Kỹ thuật)
│       ├── events/                        # Event Sourcing Engine (SqliteEventStore, EventBus, Schema)
│       ├── fhir/                          # Tích hợp HL7 FHIR R4 (FHIRClient, Validator, FHIRMapper)
│       ├── fsm/                           # State Machine Human Gates & reset_policy.py khi sửa y lệnh
│       ├── governance/                    # Bảo mật dữ liệu: pii_redactor.py (Zero-PHI), rbac.py, release_state.py
│       ├── kg/                            # Knowledge Graph: NetworkX Service, Builder, DrugNormalizer (biệt dược -> ATC)
│       ├── llm/                           # LLM Airlock Gateway (Sanitize -> Invoke -> Ground), client.py
│       ├── repositories/                  # EMR Adapters: InMemoryEncounterRepository & SqliteEncounterRepository
│       └── safety/                        # Interceptors an toàn hệ thống (Pre/Post Execution, Post Commit)
│
├── backend/                               # TẦNG TRÌNH DIỄN (Web & REST API Presentation)
│   └── app/presentation/
│       ├── main.py                        # FastAPI Controller mỏng (< 80 dòng code)
│       └── api_v1/routers/                # 9 REST Routers độc lập:
│           ├── chat_router.py             # Endpoint hợp nhất /api/v1/chat & Role Dispatcher
│           ├── encounters_router.py       # Quản lý danh sách hồ sơ đợt khám & EMR Sandbox
│           ├── workflow_router.py         # Điều phối 5 Giai đoạn & Duyệt Human Gates
│           ├── safety_router.py           # Kiểm tra an toàn tương tác thuốc độc lập
│           ├── care_plans_router.py       # Lập và cập nhật phiếu chăm sóc điều dưỡng
│           ├── kg_router.py               # Truy vấn đồ thị tri thức & trích xuất Subgraph ca bệnh
│           ├── nlp_router.py              # Trích xuất triệu chứng và mã ICD-10
│           ├── nurse_router.py            # Phân hệ Điều dưỡng viên
│           └── pharmacist_router.py       # Phân hệ Dược sĩ lâm sàng
│
├── frontend/                              # GIAO DIỆN NGƯỜI DÙNG (React 19 + TypeScript + Tailwind)
│   └── src/workstations/                  # 3 Trạm làm việc chuyên biệt:
│       ├── DoctorWorkstation/             # Trạm Bác sĩ: Triage, DDx, Kê đơn, duyệt GATE_3/4/5
│       ├── PharmacistConsole/             # Bàn Dược sĩ: Hàng đợi thẩm định DDI, eGFR, BHYT
│       └── NurseStation/                  # Trạm Điều dưỡng: Lịch trình 24h, 5 Đúng, Phiếu chăm sóc
│
├── knowledge/                             # KHO TRI THỨC Y KHOA CHUẨN HÓA (Đọc bất biến, Human Curate Only)
│   ├── shared_standards/                  # Danh mục 146 LOINC chuẩn, ICD-10, khoảng tham chiếu, Evidence bridge
│   ├── doctor/                            # Phác đồ QĐ 4815/BYT, thang điểm CURB-65/PSI, lộ trình nội trú từng ngày
│   ├── pharmacist/                        # Dược thư quốc gia DDI, bảng chỉnh liều thận eGFR, dị ứng chéo, High-Alert
│   ├── nurse/                             # Thư viện NANDA-I, NIC, NOC, quy trình kỹ thuật CP03, 5 Đúng
│   └── external_datasets/                 # Dữ liệu nghiên cứu mở (DDXPlus, EMR HealthKG) - Offline Benchmark Only
│
└── tests/                                 # 7 BỘ KIỂM THỬ TỰ ĐỘNG CHUYÊN BIỆT (120 Tests Passed 100%)
    ├── architecture/                      # AST Architecture Fitness Tests (9 checks) & Harness Guard
    ├── domain/                            # Encounter Aggregate, Domain Events, Ports & P0 Safety Gates
    ├── agents/                            # 7 Clinical Agents độc lập & Pipeline Interceptors
    ├── clinical/                          # Bounded Contexts: doctor/, nursing/, pharmacy/
    ├── infrastructure/                    # Knowledge Graph Traversal, Subgraph & EMR Sandbox Repos
    ├── presentation/                      # FastAPI REST Endpoints & Unified Chat /api/v1/chat
    └── e2e/                               # Luồng chuẩn 5 phút demo Vinmec (Ca V2611-0042 qua cả 5 giai đoạn)
```

---

## 4. PHÂN TẦNG DỮ LIỆU: 3 VÙNG TÁCH BẠCH TUYỆT ĐỐI

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        CAREPULSE THREE-TIER DATA ARCHITECTURE                          │
└────────────────────────────────────────────────────────────────────────────────────────┘

 [VÙNG 1: DỮ LIỆU CA BỆNH VẬN HÀNH]       [VÙNG 2: TRI THỨC LÂM SÀNG CHUẨN]       [VÙNG 3: BỘ DỮ LIỆU NGHIÊN CỨU]
 (Operational Patient Data)              (Curated Clinical Knowledge)            (External Research Datasets)
 ───────────────────────────────────     ─────────────────────────────────       ─────────────────────────────────
 • Vị trí: core/domain/ & repos/         • Vị trí: knowledge/{shared_*,...}      • Vị trí: knowledge/external_datasets/
 • Gắn liền: patient_id, encounter_id    • Hoàn toàn không chứa ID người bệnh    • Hoàn toàn không chứa ID người bệnh
 • Dữ liệu động: Thay đổi theo ngày      • Dữ liệu tĩnh: Đã qua BYT thẩm định    • Dữ liệu thô học thuật: DDXPlus, EMR
 • Bảo vệ: Zero-PHI Airlock Redactor     • Vai trò: Dựng Knowledge Graph & DDI   • Vai trò: Offline Benchmark & Eval
 • Quyền: Ký số y tế (Human Gates)       • Quyền: Human Curate Only              • Tuyệt đối KHÔNG nạp vào luật cứng
```

1. **Vùng 1 (Operational Patient Data):** Dữ liệu động của người bệnh cụ thể (như Bác An, `patient_id = "V2611-0042"`). Lưu trong `core/domain/encounter.py` và cơ sở dữ liệu EMR (`core/infrastructure/repositories/`). **Bắt buộc phải đi qua `pii_redactor.py` trước khi đến AI**.
2. **Vùng 2 (Curated Clinical Standards):** Tri thức chuẩn hóa của Bộ Y tế và Dược thư quốc gia (`shared_standards/`, `doctor/`, `pharmacist/`, `nurse/`). **Đây là nguồn DUY NHẤT được nạp vào Core Knowledge Graph và Lưới an toàn Deterministic.**
3. **Vùng 3 (External Research Datasets):** Dữ liệu nghiên cứu học thuật thô (Mila DDXPlus, MIT HealthKG). **Chỉ dùng cho việc huấn luyện, kiểm thử độ chính xác (accuracy/recall) và benchmark offline**. Tuyệt đối không được nạp trực tiếp vào đồ thị vận hành bệnh viện khi chưa qua thẩm định lâm sàng.

---

## 5. NHỮNG GÌ AI AGENT TUYỆT ĐỐI KHÔNG ĐƯỢC LÀM (STRICT PROHIBITIONS)

| Hành động BỊ CẤM TUYỆT ĐỐI | Lý do An toàn & Pháp lý | Chế tài xử lý |
|---|---|---|
| **Sửa đổi file `core/contracts.py`** | Gây lệch chuẩn dữ liệu và phá vỡ hợp đồng trạng thái giữa Bác sĩ, Dược sĩ và Điều dưỡng | **BỊ CHẶN BỞI BOUNDARY GUARD (Human Only)** |
| **Gửi PHI/PII lên LLM API bên ngoài** | Vi phạm Luật Khám chữa bệnh 2023 & tiêu chuẩn HIPAA quốc tế | **BỊ CHẶN BỞI PHI GUARD & AIRLOCK** |
| **Ghi đè cảnh báo `SafetyResult.status == "blocked"`** | Chặn các tương tác thuốc gây tử vong (như Warfarin + Levofloxacin) | **BỊ CHẶN BỞI DETERMINISTIC SAFETY GRID** |
| **Tự sinh mã y tế LOINC / ICD-10 / ATC mới** | Tránh hallucination (ảo giác) mã danh mục xét nghiệm và chẩn đoán | **Chỉ được dùng mã từ `knowledge/shared_standards/`** |
| **Sửa tài liệu lâm sàng trong `knowledge/` (`doctor/`, `pharmacist/`, `nurse/`)** | Tri thức y khoa phải do Hội đồng chuyên môn Bệnh viện thẩm định | **BẢO VỆ READ-ONLY (Human Curate Only)** |
| **Bỏ qua hàm `require_approval()` tại Human Gates** | Vi phạm quy chế an toàn bệnh viện (Zero Auto-Approve) | **HỆ THỐNG TỪ CHỐI THỰC THI** |
| **Câu lệnh SQL `UPDATE` hoặc `DELETE` trên Event Store** | Phục vụ kiểm thảo tử vong, thanh tra bảo hiểm y tế và giám định pháp y | **BẢO VỆ APPEND-ONLY VĨNH VIỄN** |
| **Đảo ngược phụ thuộc (Layering Inversion)** | `core/` import từ `backend/` hoặc `scripts/` phá vỡ Clean Architecture | **BỊ CHẶN BỞI AST FITNESS TEST** |
| **Tự động chạy lệnh `git push`** | Nguy cơ rò rỉ mã nguồn và dữ liệu chưa được kiểm duyệt lên remote | **CHỈ COMMIT LOCAL, CHỜ LỆNH TỪ USER** |

---

## 6. PHƯƠNG PHÁP & QUY TRÌNH LÀM VIỆC CHUẨN CỦA DỰ ÁN

Mọi Agent khi thực hiện nhiệm vụ trong CarePulse bắt buộc phải tuân thủ triết lý **Ponytail Senior Dev Mode** và Quy trình 6 bước:

### Triết lý Ponytail Senior Dev Mode:
1. **The smallest complete change:** Giải pháp tốt nhất là giải pháp tốn ít dòng mã mới nhất nhưng giải quyết triệt để 100% bài toán. Deletion beats addition (Xóa mã thừa tốt hơn viết thêm mã mới).
2. **Không trừu tượng hóa thừa thãi:** Không tạo wrapper, helper, config hay abstraction "cho tương lai" mà không ai yêu cầu. Giữ nguyên cấu trúc 4 Trụ cột sẵn có của codebase.
3. **Mã chưa test là mã chưa hoàn thành:** Bất kỳ thay đổi logic nghiệp vụ nào cũng phải có ít nhất 1 test case kiểm chứng.

### Checklist 6 Bước Trước khi Tạo Commit (Pre-Commit Checklist):
- [ ] **Bước 1: Quét PHI/PII:** Không có tên người thật, CCCD, SĐT trong code hoặc tests (chỉ dùng dữ liệu giả lập chuẩn như Bác An `V2611-0042`).
- [ ] **Bước 2: Không chạm `core/contracts.py`:** Bảo vệ bất biến hợp đồng Day 2+.
- [ ] **Bước 3: Không phá vỡ luồng Dependency:** Kiểm tra không import ngược từ Presentation/Scripts vào Core/Domain.
- [ ] **Bước 4: Strict Provenance:** Mọi kết quả Agent trả về bắt buộc có `source_id` hợp lệ.
- [ ] **Bước 5: Vượt qua 100% Test Suite:** `export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH" && uv run pytest` phải vượt qua toàn bộ 120 tests tự động và 9 bài kiểm tra hợp đồng AST.
- [ ] **Bước 6: Build Frontend sạch:** `cd frontend && npm run build` phải build sạch không lỗi TypeScript.

> **QUY TẮC COMMIT CUỐI CÙNG:** Mọi thao tác commit phải được giữ ở local repository trên branch `vi`. Tuyệt đối không thực hiện `git push` trừ khi người dùng (USER) trực tiếp ra lệnh rõ ràng.
