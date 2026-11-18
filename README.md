# CAREPULSE — CLINICAL AI CO-PILOT & INPATIENT WORKFLOW OS

<div align="center">

![HL7 FHIR R4](https://img.shields.io/badge/Interoperability-HL7%20FHIR%20R4-blue?style=for-the-badge&logo=healthicons)
![Knowledge Graph](https://img.shields.io/badge/Clinical%20Graph-469%20Nodes%20%7C%20502%20Edges-darkgreen?style=for-the-badge)
![Safety Grid](https://img.shields.io/badge/Deterministic%20Safety-100%25%20Code%20Pure-red?style=for-the-badge)
![Test Suite](https://img.shields.io/badge/Tests-120%2F120%20Passing-brightgreen?style=for-the-badge)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%2B%20Python%203.13-009688?style=for-the-badge&logo=fastapi)
![React](https://img.shields.io/badge/Frontend-React%2019%20%2B%20Tailwind%204-61DAFB?style=for-the-badge&logo=react)
![License](https://img.shields.io/badge/License-Apache%202.0-yellow?style=for-the-badge)

**Hệ sinh thái Trợ lý Lâm sàng Đa tác nhân (Multi-Agent Clinical AI Co-Pilot) & Hệ điều hành Bệnh phòng Nội trú**  
*Ứng dụng tại Bệnh viện Đa khoa Quốc tế Vinmec Central Park (Khoa Nội tổng hợp)*  
*Kết hợp Đồ thị Tri thức Y học Tất định (Knowledge Graph), Lưới An toàn Dược lâm sàng (Deterministic Safety Grid), Xử lý Ngôn ngữ Tự nhiên Y khoa (Medical NegEx) và Cổng Phê duyệt Con người Bắt buộc (Human Gates).*

[Tầm Nhìn Sản Phẩm](#1-tầm-nhìn-sản-phẩm--bối-cảnh-lâm-sàng) • [7 Bất Biến An Toàn](#2-bảy-bất-biến-an-toàn-the-7-hard-invariants) • [Kiến Trúc 4 Trụ Cột](#3-kiến-trúc-hệ-thống-4-trụ-cột-clean-architecture) • [Phân Tầng Dữ Liệu](#4-kiến-trúc-dữ-liệu-3-vùng-tách-bạch) • [Kịch Bản Demo 5 Phút](#5-kịch-bản-demo-5-phút-the-5-minute-golden-demo) • [Cài Đặt & Chạy](#6-hướng-dẫn-cài-đặt--khởi-chạy) • [Kiểm Thử Toàn Diện](#7-kiểm-thử--hợp-đồng-kiến-trúc-ast)

</div>

---

## 1. TẦM NHÌN SẢN PHẨM & BỐI CẢNH LÂM SÀNG

### 1.1. Bối cảnh thực tế tại Bệnh phòng Nội trú
Tại các bệnh viện tiêu chuẩn quốc tế như **Vinmec Central Park**, quy trình khám chữa bệnh nội trú đòi hỏi sự phối hợp chặt chẽ giữa 3 vai trò y tế:
1. **Bác sĩ điều trị (Physician):** Thăm khám, chẩn đoán, tính điểm lâm sàng và ra quyết định y lệnh thuốc.
2. **Dược sĩ lâm sàng (Pharmacist):** Thẩm định an toàn đơn thuốc, tương tác thuốc - thuốc (DDI), chỉnh liều theo chức năng thận (eGFR), quy chế BHYT.
3. **Điều dưỡng viên (Nurse):** Thực hiện quy tắc 5 Đúng trước khi tiêm/truyền, phân rã thời gian biểu chăm sóc 24h, ghi chép phiếu theo dõi (Mẫu số 09/BV-01) và phát hiện dấu hiệu cờ đỏ.

**Điểm nghẽn lớn nhất hiện nay:**
- **Tra cứu phân tán:** Dược sĩ và bác sĩ phải tra cứu trên nhiều tài liệu rời rạc (Dược thư quốc gia, Thông tư 20/2022/TT-BYT, hướng dẫn IDSA/ATS, UpToDate, phần mềm EMR/HIS).
- **Soạn thảo thủ công tốn thời gian:** Điều dưỡng phải tự phân rã y lệnh thuốc thành lịch tiêm truyền và gõ tay phiếu chăm sóc; bác sĩ mất 20–30 phút để viết giấy Tổng kết bệnh án xuất viện.
- **Rủi ro sai sót do quá tải:** Dễ bỏ sót tương tác thuốc bất lợi khi bệnh nhân dùng nhiều loại thuốc đồng thời hoặc suy giảm chức năng thận.

### 1.2. Giải pháp CarePulse
CarePulse đóng vai trò **Clinical Co-Pilot** đồng hành xuyên suốt:
* **Không phải chatbot tự do:** AI không tự ý kê đơn hay chẩn đoán độc lập. AI đóng vai trò **Soạn thảo nháp (Drafting Assistant)** có trích dẫn nguồn gốc y văn (`source_id`).
* **Lưới an toàn tất định (Zero-LLM Safety Grid):** Chặn đứng 100% các tương tác thuốc nguy hiểm (như Warfarin + Levofloxacin) bằng mã cứng và Knowledge Graph, LLM không bao giờ có quyền ghi đè.
* **Đồng thuận 3 bên qua Human Gates:** Y lệnh thuốc chỉ có hiệu lực khi có đủ xác nhận của Bác sĩ, Dược sĩ và Điều dưỡng.

---

## 2. BẢY BẤT BIẾN AN TOÀN (THE 7 HARD INVARIANTS)

Theo quy định bắt buộc tại [`AGENTS.md`](AGENTS.md), mọi dòng mã và AI Agent trong CarePulse phải tuân thủ tuyệt đối 7 điều răn an toàn:

```mermaid
flowchart LR
    INV1["1. Ràng buộc cứng từ KG & Safety Grid là Tối thượng"] --- INV2["2. Zero Auto-Approve (Phải qua Human Gate)"]
    INV2 --- INV3["3. Strict Provenance (100% có source_id)"]
    INV3 --- INV4["4. Zero PHI/PII (Airlock khử định danh)"]
    INV4 --- INV5["5. Event Store Bất biến (Append-Only)"]
    INV5 --- INV6["6. Bảo tồn Thẩm quyền Điều dưỡng vs Bác sĩ"]
    INV6 --- INV7["7. Safe Mode Fallback khi thiếu dữ liệu"]
```

1. **Ràng buộc cứng từ Knowledge Graph & Safety Grid là Tối thượng:** LLM không bao giờ có quyền bỏ qua, giảm nhẹ hoặc ghi đè cảnh báo cấp độ `CRITICAL` hay `HARD BLOCK`.
2. **Không bao giờ Tự động Phê duyệt (Zero Auto-Approve):** Mọi y lệnh thuốc, chẩn đoán hay kế hoạch chăm sóc bắt buộc phải qua Human Gate (`GATE_3`, `GATE_4`, `GATE_6`, `GATE_5`) với chữ ký xác nhận của nhân viên y tế có thẩm quyền.
3. **Truy xuất Nguồn gốc 100% (Strict Provenance Traceability):** Mọi khuyến cáo điều trị của AI phải đính kèm `source_id` trỏ thẳng tới guideline chính thống của Bộ Y tế trong `knowledge/`. Không có nguồn $\rightarrow$ Không hiển thị.
4. **Không để lộ Dữ liệu Định danh (Zero PHI/PII to External APIs):** Mọi thông tin nhạy cảm của bệnh nhân (Tên, CCCD, SĐT, Địa chỉ) phải được `pii_redactor.py` khử định danh trước khi đóng gói context vào LLM.
5. **Event Store Bất biến (Append-Only Enforcement):** Mọi Domain Event, quyết định lâm sàng và audit log được ghi nhận bất biến vào cơ sở dữ liệu. Tuyệt đối cấm thao tác `UPDATE` hoặc `DELETE`.
6. **Bảo tồn Phân định Thẩm quyền (Authority Boundary):** Phân định rạch ròi giữa quyền tự chủ của điều dưỡng (`AUTONOMOUS`) và các can thiệp bắt buộc có y lệnh bác sĩ (`ORDER_REQUIRED`).
7. **Safe Mode Fallback:** Khi AI gặp lỗi, mất kết nối, độ tin cậy thấp hoặc thiếu dữ liệu xét nghiệm $\rightarrow$ Chuyển sang trạng thái `degraded` hoặc `blocked`, chuyển giao quyền quyết định hoàn toàn cho Bác sĩ.

---

## 3. KIẾN TRÚC HỆ THỐNG 4 TRỤ CỘT (CLEAN ARCHITECTURE)

Toàn bộ tầng nghiệp vụ lõi (`core/`) được tổ chức vật lý theo đúng 4 Trụ cột Clean Architecture / Hexagonal Architecture:

```
CarePulse/
├── core/                                  # TẦNG NGHIỆP VỤ LÕI (Không phụ thuộc Web/UI)
│   ├── contracts.py                       # Hợp đồng bất biến (GATE_MAPPING, GATE_ORDER, GateStatus)
│   │
│   ├── domain/                            # 1. Pure Domain Layer (Framework-Agnostic)
│   │   ├── encounter.py                   # Entities & Aggregate Root: Encounter, Diagnosis, Order
│   │   ├── events.py                      # DomainEvent, Actor, Provenance, EventType
│   │   ├── gates.py                       # Human Gates State Models
│   │   └── ports.py                       # Hexagonal Driven Ports: EncounterRepository
│   │
│   ├── agents/                            # 2. OOP Multi-Agent Orchestration Layer
│   │   ├── base.py                        # ClinicalAgent (ABC) & BaseClinicalAgent
│   │   ├── blackboard.py                  # EncounterBlackboard (Bộ nhớ chia sẻ theo ca bệnh)
│   │   ├── context.py                     # ClinicalContext & AgentResult DTOs
│   │   ├── orchestrator.py                # ClinicalOrchestrator (5 Giai đoạn & 4 Human Gates)
│   │   ├── pipeline.py                    # AgentPipeline & PipelineInterceptor
│   │   ├── registry.py                    # Metadata AgentSpec & Registry
│   │   └── clinical/                      # 7 Clinical Agents độc lập (Single Responsibility)
│   │       ├── diagnostic.py              # DiagnosticAgent (Trích xuất ICD-10 & Thang điểm CURB-65)
│   │       ├── order_builder.py           # OrderBuilderAgent (Soạn nháp y lệnh & Chặn DDI)
│   │       ├── nursing_planner.py         # NursingPlannerAgent (Phân rã lịch trình theo giờ)
│   │       ├── delta_monitoring.py        # DeltaMonitoringAgent (Phân tích biến thiên Delta-Lab)
│   │       ├── discharge.py               # DischargeAgent (Hồ sơ xuất viện Mẫu số 01/BV-BYT)
│   │       ├── nurse_assistant.py         # NurseAssistantAgent (Tra cứu SOP quy trình điều dưỡng)
│   │       └── pharmacist_consultant.py   # PharmacistConsultantAgent (Tư vấn dược lâm sàng)
│   │
│   ├── clinical_domains/                  # 3. Clinical Bounded Contexts (Quy chuẩn chuyên môn)
│   │   ├── doctor/                        # Phân hệ Bác sĩ: nlp.py, scoring.py, hybrid_pipeline.py (F0-F7)
│   │   ├── pharmacy/                      # Phân hệ Dược sĩ: safety_grid.py, interactions.py, renal.py, bhyt.py
│   │   └── nursing/                       # Phân hệ Điều dưỡng: care_plan_kb.py, order_checker.py, assistant/
│   │
│   └── infrastructure/                    # 4. Technical Infrastructure Layer
│       ├── events/                        # Event Sourcing Engine (store.py, bus.py, schema.py)
│       ├── fhir/                          # HL7 FHIR R4 Integration (client.py, validator.py, mapper.py)
│       ├── fsm/                           # State Machine Human Gates & reset_policy.py
│       ├── governance/                    # Bảo mật: pii_redactor.py (Zero-PHI), rbac.py, release_state.py
│       ├── kg/                            # Knowledge Graph: service.py, builder.py, drug_normalizer.py
│       ├── llm/                           # LLM Airlock Gateway (gateway.py, client.py)
│       ├── repositories/                  # EMR Adapters: in_memory_encounter_repo.py, sqlite_encounter_repo.py
│       └── safety/                        # Interceptors: pre_execution.py, post_generation.py, post_commit.py
│
├── backend/                               # TẦNG TRÌNH DIỄN (Presentation Layer)
│   └── app/presentation/
│       ├── main.py                        # FastAPI Controller mỏng (< 80 dòng code)
│       └── api_v1/routers/                # 9 REST Routers độc lập theo từng Bounded Context
│
├── frontend/                              # GIAO DIỆN NGƯỜI DÙNG (React 19 + TypeScript + Vite)
│   └── src/workstations/                  # 3 Trạm làm việc: DoctorWorkstation, PharmacistConsole, NurseStation
│
├── knowledge/                             # KHO TRI THỨC Y KHOA CHUẨN HÓA (Đọc bất biến)
└── tests/                                 # 7 BỘ KIỂM THỬ TỰ ĐỘNG CHUYÊN BIỆT (120 Tests Passed 100%)
```

---

## 4. KIẾN TRÚC DỮ LIỆU: 3 VÙNG TÁCH BẠCH

Hệ thống phân định rạch ròi 3 vùng dữ liệu độc lập về bản chất, vòng đời và quyền hạn bảo mật:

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

1. **Vùng 1 (Patient Data):** Dữ liệu động gắn với `patient_id` và `encounter_id`. Bắt buộc đi qua `pii_redactor.py` lọc sạch danh tính cá nhân trước khi gửi ngữ cảnh lâm sàng (`ClinicalContext`) sang AI.
2. **Vùng 2 (Curated Standards - Golden Truth):** Danh mục 146 LOINC với 2 lớp ngưỡng sinh lý & lâm sàng, ICD-10 Bộ Y tế, Dược thư quốc gia DDI, NANDA-NIC-NOC. **Đây là nguồn duy nhất được nạp vào Core Knowledge Graph.**
3. **Vùng 3 (External Research Datasets):** 134.529 ca bệnh giả lập Mila DDXPlus, MIT ClinicalML HealthKG. Chỉ dùng cho việc huấn luyện, đánh giá độ chính xác (accuracy/recall) và benchmark mô hình offline.

---

## 5. KỊCH BẢN DEMO 5 PHÚT (THE 5-MINUTE GOLDEN DEMO)

Hệ thống được thiết kế để trình diễn thuyết phục và trọn vẹn trong **5 phút** trên ca bệnh kinh điển **Nguyễn Văn An (`V2611-0042`)**:
* **Bệnh nhân:** Nam, 67 tuổi, nhập viện vì Viêm phổi mắc phải cộng đồng (J18.9).
* **Bệnh nền & Tiền sử:** Rung nhĩ mạn tính đang uống **Warfarin 3mg**, suy thận độ 3a ($\text{eGFR} = 48\text{ mL/min}$), dị ứng **Penicillin** (Type IV).

```
[0:00 - 0:30] TIẾP NHẬN BỆNH NHÂN (INTAKE)
• Mở Doctor Workstation, chọn bệnh nhân V2611-0042.
• Màn hình EMR hiển thị: Sốt 38.8°C, SpO2 93%, CRP 86 mg/L, eGFR 48 mL/min, đang dùng Warfarin.
          │
          ▼
[0:30 - 1:00] CHẨN ĐOÁN LÂM SÀNG (DIAGNOSIS ➔ GATE_3)
• AI tính điểm tự động: CURB-65 = 2 điểm (Tuổi 67 + Urea tăng) ➔ Khuyến cáo nhập viện nội trú.
• Diagnostic Agent đề xuất: Viêm phổi mắc phải cộng đồng (ICD-10: J18.9).
• Bác sĩ kiểm tra và bấm [Chốt chẩn đoán J18.9] ➔ Hoàn tất GATE_3.
          │
          ▼
[1:00 - 2:00] KÊ ĐƠN & PHANH AN TOÀN KNOWLEDGE GRAPH (TREATMENT ➔ GATE_4)
• AI kích hoạt OrderBuilderAgent soạn nháp phác đồ:
  ⛔ Levofloxacin: BỊ CHẶN CỨNG (HARD BLOCK) cảnh báo đỏ: "Tương tác nghiêm trọng cấp độ CRITICAL
     với Warfarin (ức chế CYP2C9 làm tăng INR, nguy cơ xuất huyết não đe dọa tính mạng)".
  ✅ Ceftriaxone 2g IV: Đề xuất thay thế an toàn (đào thải kép, an toàn ở eGFR 48).
     Kèm cảnh báo vàng: "Tiền sử dị ứng Penicillin (nguy cơ chéo ~2%), tự động thêm task theo dõi phản vệ".
• Bác sĩ bấm [Duyệt Y Lệnh] ➔ Chuyển trạng thái chờ Dược sĩ & Điều dưỡng xác nhận (GATE_4).
          │
          ▼
[2:00 - 2:45] DƯỢC SĨ LÂM SÀNG THẨM ĐỊNH (PHARMACIST CONSOLE)
• Dược sĩ mở hàng đợi, xem giải trình của AI về cơ chế DDI Warfarin và kiểm tra eGFR = 48.
• Dược sĩ bấm [Xác nhận Dược lâm sàng] (1/2 đồng thuận còn lại).
          │
          ▼
[2:45 - 3:30] ĐIỀU DƯỠNG NHẬN LỊCH TRÌNH 24H & HOÀN TẤT GATE_4 (NURSE STATION)
• Nurse Station trên Tablet tự động phân rã y lệnh thành thời gian biểu 24 giờ:
  - 08:00: Tiêm tĩnh mạch Ceftriaxone 2g IV
  - 08:30: Đánh giá dấu hiệu dị ứng da & phát ban sau tiêm
  - 09:00: Đo SpO2 & Hướng dẫn tập thở/vỗ rung lồng ngực
  - 18:00: Cho uống Warfarin 2mg (High-Alert: Nhắc kiểm tra chảy máu chân răng/bầm tím)
• Điều dưỡng tick nhận ca chăm sóc ➔ Hoàn tất GATE_4, y lệnh chuyển sang trạng thái ACTIVE.
          │
          ▼
[3:30 - 4:15] ĐỒNG HÀNH NGÀY 3: BIẾN THIÊN DELTA-LAB (MONITORING ➔ GATE_6)
• Giả lập ngày điều trị thứ 3: CRP giảm mạnh từ 86 ➔ 24 mg/L (-72%), hết sốt 48h, SpO2 97%.
• DeltaMonitoringAgent phát hiện đạt đủ 4 tiêu chí xuống thang lâm sàng:
  Bắn khuyến cáo: "ĐỦ ĐIỀU KIỆN XUỐNG THANG: Chuyển từ Ceftriaxone tiêm sang Cefuroxime 500mg uống (IV-to-PO)".
• Bác sĩ đi buồng duyệt chuyển kháng sinh uống ➔ Hoàn tất GATE_6.
          │
          ▼
[4:15 - 5:00] XUẤT VIỆN & TỔNG KẾT BỆNH ÁN KÝ SỐ (DISCHARGE ➔ GATE_5)
• Bác sĩ bấm [Tạo hồ sơ xuất viện].
• DischargeAgent tự động điền sẵn bản Tổng kết Bệnh án chuẩn Mẫu số 01/BV-BYT (Thông tư 32/2023/TT-BYT):
  - Chẩn đoán vào viện vs Chẩn đoán ra viện.
  - Tóm tắt diễn biến: CRP giảm từ 86 xuống 24 mg/L, lâm sàng ổn định.
  - Tự động kê đơn thuốc ngoại trú: Cefuroxime 500mg (4 ngày tiếp theo) + Warfarin 2mg (30 ngày).
  - Lời dặn dò: Tái khám kiểm tra INR sau 7 ngày kèm cảnh báo dấu hiệu cờ đỏ xuất huyết.
• Bác sĩ ký số xuất viện ➔ Hoàn tất GATE_5 ➔ ĐÓNG CA BỆNH THÀNH CÔNG RỰC RỠ.
```

---

## 6. HƯỚNG DẪN CÀI ĐẶT & KHỞI CHẠY

### 6.1. Yêu cầu Tiên quyết
- **Python:** `>= 3.11` (Khuyên dùng Python `3.13` với trình quản lý gói `uv`).
- **Node.js:** `>= 18.x` (kèm `npm`).
- **Docker & Docker Compose** (Tùy chọn: phục vụ chạy cụm HAPI FHIR R4, Postgres Event Store, Redis).

### 6.2. Cài đặt Nhanh (Quickstart)

```bash
# 1. Clone repository
git clone git@github.com:civi0411/CarePulse.git
cd CarePulse

# 2. Cài đặt môi trường Python qua Makefile
make setup

# 3. Kích hoạt môi trường ảo
source .venv/bin/activate

# 4. Khởi chạy Backend API (Cổng 8000)
make api

# 5. Khởi chạy Frontend Workstation (Cổng 5173 - mở terminal mới)
make fe-dev
```

Truy cập giao diện lâm sàng tại: **`http://localhost:5173`**  
Truy cập tài liệu Swagger API tại: **`http://localhost:8000/docs`**

---

## 7. KIỂM THỬ & HỢP ĐỒNG KIẾN TRÚC AST

CarePulse duy trì kiểm thử theo mô hình Kim tự tháp Chất lượng với **120 tests tự động đạt tỷ lệ Pass 100%**, được tổ chức thành 7 nhóm chủ đề:

```bash
# Chạy toàn bộ 120 tests
make test
# hoặc
uv run pytest -v
```

```
============================= test session starts ==============================
collected 120 items / 1 skipped

tests/agents/test_agent_system.py ........                               [  6%]
tests/agents/test_oop_agents_and_pipeline.py .....                       [ 10%]
tests/architecture/test_architecture_contracts.py .........              [ 18%]
tests/architecture/test_harness.py ....                                  [ 21%]
tests/clinical/doctor/test_hybrid_rag_filters.py ...........             [ 30%]
tests/clinical/nursing/test_care_plan_kb.py .....                        [ 35%]
tests/clinical/nursing/test_nurse_assistant.py ...........               [ 44%]
tests/clinical/nursing/test_nursing_order_checker.py ....                [ 47%]
tests/domain/test_domain_and_gateway.py ..                               [ 49%]
tests/domain/test_p0_safety_and_rbac.py .........                        [ 56%]
tests/domain/test_safety_risk_scores.py .......                          [ 62%]
tests/e2e/test_golden_flow.py ....                                       [ 65%]
tests/infrastructure/test_emr_sandbox_and_encounters.py ...              [ 68%]
tests/infrastructure/test_kg_service_and_api.py ..........               [ 76%]
tests/infrastructure/test_knowledge_graph.py ..............              [ 88%]
tests/presentation/test_api_endpoints.py ..........                      [ 96%]
tests/presentation/test_unified_chat_api.py ....                         [100%]

======================= 120 passed, 1 skipped in 10.55s ========================
```

### 9 Hợp đồng Kiến trúc được kiểm tra tự động qua AST (`tests/architecture/`):
1. `test_core_does_not_import_presentation_or_scripts`: Tuyệt đối cấm tầng `core/` import ngược từ `backend/` hoặc `scripts/` (One-Way Dependency).
2. `test_agent_classes_inherit_from_clinical_agent`: Mọi Agent bắt buộc kế thừa từ `ClinicalAgent` hoặc `BaseClinicalAgent`.
3. `test_no_sql_mutations_on_event_store`: Quét toàn bộ mã nguồn, bảo đảm không có từ khóa `UPDATE` hoặc `DELETE` trên Event Store.
4. `test_main_py_remains_lean_controller`: Bắt buộc file `main.py` không vượt quá 100 dòng code.
5. `test_clinical_agent_directory_modularization`: 7 Clinical Agents độc lập trong `core/agents/clinical/`.
6. `test_no_fastapi_router_in_core`: Tuyệt đối cấm khai báo `APIRouter` bên trong tầng `core/`.
7. `test_clinical_domains_pillars_exist`: Bắt buộc duy trì đủ 3 phân hệ trụ cột `doctor`, `pharmacy`, `nursing`.
8. `test_core_strictly_four_pillars`: Kiểm tra `core/` chỉ chứa duy nhất 4 trụ cột và không còn bất kỳ thư mục legacy nào.
9. `test_no_legacy_shims_imported`: Bảo đảm không còn file nào trong hệ thống import từ các đường dẫn shim cũ đã xóa.

---

<div align="center">
<b>CarePulse — Kiến tạo Chuẩn mực An toàn Mới cho Trí tuệ Nhân tạo Lâm sàng Bệnh viện</b><br/>
Phát triển bởi Đội ngũ Kỹ sư & Bác sĩ Lâm sàng Vinmec Central Park × CarePulse
</div>
