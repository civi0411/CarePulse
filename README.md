# CAREPULSE — CLINICAL AI CO-PILOT & INPATIENT WORKFLOW OS

<div align="center">

![HL7 FHIR R4](https://img.shields.io/badge/Interoperability-HL7%20FHIR%20R4-blue?style=for-the-badge&logo=healthicons)
![Knowledge Graph](https://img.shields.io/badge/Clinical%20Graph-2.168%20Nodes%20%7C%204.589%20Edges-darkgreen?style=for-the-badge)
![Safety Grid](https://img.shields.io/badge/Deterministic%20Safety-100%25%20Code%20Pure-red?style=for-the-badge)
![Test Suite](https://img.shields.io/badge/Tests-651%20Passing-brightgreen?style=for-the-badge)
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

### 1.2. Giải pháp & Tư duy Sản phẩm CarePulse
CarePulse đóng vai trò **Clinical Co-Pilot** đồng hành xuyên suốt:
* **AI xuất ra trực tiếp trên hồ sơ, không ép chat:** Mở ca bệnh lên là thấy ngay việc ưu tiên theo vai trò, cảnh báo an toàn, CURB-65 / tiêu chuẩn chuyển uống, 3 phương án phác đồ (WISCA), SBAR bàn giao, lịch MAR 24h và dặn dò 4 buổi; khung chat AI là trợ lý phụ mở khi cần.
* **3 giây nắm ca bệnh & Zero-PHI rạch ròi:** Giao diện Bác sĩ/Điều dưỡng hiển thị đầy đủ họ tên thật, mã người bệnh, buồng/giường để tránh nhầm bệnh nhân; ngược lại toàn bộ pipeline AI & LLM Airlock tự động khử sạch tên, SĐT, CCCD, địa chỉ trước khi suy luận.
* **Lưới an toàn tất định (Zero-LLM Safety Grid):** Chặn đứng 100% tương tác thuốc nguy hiểm, chỉnh liều thận, dị ứng chuỗi nhánh R1 và tương kỵ IV bằng code thuần + Knowledge Graph; LLM không bao giờ được quyền ghi đè.
* **Đồng thuận 3 bên qua Human Gates:** Y lệnh thuốc chỉ có hiệu lực khi có đủ xác nhận của Bác sĩ, Dược sĩ và Điều dưỡng.

> Chi tiết luồng suy luận AI (`F0 -> F7`, Bayesian DDx), Knowledge Graph, Hybrid RAG (`Qdrant + BM25 + RRF`) và LLM Airlock xem tại [`docs/AI_REASONING_AND_PRODUCT_FLOW.md`](docs/AI_REASONING_AND_PRODUCT_FLOW.md).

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
│   │   └── clinical/                      # 8 Clinical Agents độc lập (Single Responsibility)
│   │       ├── diagnostic.py              # DiagnosticAgent (Trích xuất ICD-10 & Thang điểm CURB-65)
│   │       ├── order_builder.py           # OrderBuilderAgent (Soạn nháp y lệnh & Chặn DDI)
│   │       ├── nursing_planner.py         # NursingPlannerAgent (Phân rã lịch trình theo giờ)
│   │       ├── delta_monitoring.py        # DeltaMonitoringAgent (Phân tích biến thiên Delta-Lab)
│   │       ├── discharge.py               # DischargeAgent (Hồ sơ xuất viện Mẫu số 01/BV-BYT)
│   │       ├── nurse_assistant.py         # NurseAssistantAgent (Tra cứu SOP quy trình điều dưỡng)
│   │       ├── pharmacist_consultant.py   # PharmacistConsultantAgent (Tư vấn dược lâm sàng)
│   │       └── care_note_drafter.py       # CareNoteDrafterAgent (Soạn Phiếu chăm sóc Mẫu 09)
│   │
│   ├── clinical_domains/                  # 3. Clinical Bounded Contexts (Clean OOP Facades)
│   │   ├── scoring/                       # Thang điểm chuẩn: CURB-65, PSI, qSOFA, Alvarado, Dengue, Braden, Morse
│   │   ├── doctor/                        # nlp.py, bayesian_ddx.py, disposition.py, hybrid_pipeline.py, pipeline_stages.py
│   │   ├── pharmacy/                      # safety_grid.py (Facade) + safety_checkers/ (DDI, eGFR, Hepatic, Allergy R1)
│   │   └── nursing/                       # care_plan_kb.py, cp03_rag.py (BM25+FAISS+RRF), ward/ (service, evidence_assembler, nursing_task_service)
│   │
│   └── infrastructure/                    # 4. Technical Infrastructure Layer
│       ├── events/                        # Event Sourcing Engine (store.py, bus.py, schema.py)
│       ├── fhir/                          # HL7 FHIR R4 Integration (client.py, validator.py, mapper.py)
│       ├── fsm/                           # State Machine Human Gates & reset_policy.py
│       ├── governance/                    # Bảo mật: pii_redactor.py (Zero-PHI), prompt_guard.py, rbac.py, kill_switch.py
│       ├── kg/                            # Knowledge Graph: builder.py, loaders/, service.py (Facade), queries/
│       ├── llm/                           # LLM Airlock Gateway (gateway.py, client.py)
│       ├── vector/                        # Qdrant Dual-Vector Store (4D facets)
│       ├── repositories/                  # EMR Adapters: in_memory_encounter_repo.py, sqlite_encounter_repo.py
│       └── safety/                        # Interceptors: pre_execution.py, post_generation.py, post_commit.py
│
├── backend/                               # TẦNG TRÌNH DIỄN (Presentation Layer)
│   └── app/presentation/
│       ├── main.py                        # FastAPI Controller mỏng
│       └── api_v1/                        # chat_api.py -> UnifiedChatOrchestrator, routers/, schemas/
│
├── frontend/                              # GIAO DIỆN NGƯỜI DÙNG (React 19 + TypeScript + Vite)
│   └── src/                               # Giao diện Hợp nhất: chat/, ward/ (kèm ward/print/ 8 biểu mẫu in), pages/
│
├── data/                                  # DỮ LIỆU VẬN HÀNH & GOLD CHUNKS (schema.sql, seeds, */gold/*.jsonl)
├── knowledge/                             # KHO TRI THỨC Y KHOA CHUẨN HÓA (< 2 MB YAML/CSV, SSOT trong Git)
└── tests/                                 # BỘ KIỂM THỬ TỰ ĐỘNG & HỢP ĐỒNG AST (651 Tests Passed)
```

---

## 4. KIẾN TRÚC DỮ LIỆU: SYSTEM OF INTELLIGENCE & 3 TẦNG TRI THỨC

Hệ thống định vị chuẩn xác là **System of Intelligence (AI Overlay)** chạy trên HIS gốc của bệnh viện:
- **Thin AI Store (`data/ai_state/`):** Chỉ duy trì đúng 4 bảng (`tenant_mappings`, `ai_proposals` TTL 24h + purge, `ai_audit_events` SHA-256 Zero-PHI, `ai_feedback_metrics`).
- **Data Plane (`core/domain/`):** Canonical DTO Bi-temporal + Tri-state, `DerivedTimeline` dựng trong RAM theo mốc `as_of`.
- **Knowledge Plane:** 3-Tier KG Proxy View (Core KG **2.168 nodes / 4.589 edges** + 7 Specialty Packs + Tenant Overlay), Qdrant **5.144 chunks** (`paraphrase-multilingual-MiniLM-L12-v2` + `Qdrant/bm25` RRF), chế độ mặc định **`two_lane`** kết hợp Lưới an toàn tiền định duy nhất (`safety_grid.py`).

```
┌────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                  CAREPULSE BỐN TRỤ CỘT KIẾN TRÚC                                       │
└────────────────────────────────────────────────────────────────────────────────────────────────────────┘

 [TRỤ CỘT 1: DATA]            [TRỤ CỘT 2: KG]              [TRỤ CỘT 3: AI CORE]       [TRỤ CỘT 4: DATASETS/EVALS]
 (HIS Operational Sandbox)    (Curated Gold Standards)     (Clinical Reasoning Engine) (Offline Benchmarks & QA)
 ─────────────────────────    ────────────────────────     ─────────────────────────── ──────────────────────────
 • Vị trí: data/              • Vị trí: knowledge/         • Vị trí: core/             • Vị trí: datasets/ & evals/
 • Gắn liền: patient_id       • 100% Curated chuẩn y tế    • Phanh Deterministic Safety• Dữ liệu nghiên cứu mở
 • DB động: vitals, labs      • Dung lượng < 2 MB          • 3-Tier RAG Engine         • Benchmarks ngoại tuyến
 • Phục vụ: EMR, Thin State   • 0 tệp cào thô / 0 MD5 trùng• Zero-PHI Airlock Gateway • Golden QA đánh giá định kỳ
 • Quyền: Human Gates ký      • Nạp In-Memory KG & Rules   • Post-LLM Verifier         • Tuyệt đối KHÔNG làm luật
```

1. **Trụ cột 1 (DATA - Patient & Runtime Sandbox):** Dữ liệu động gắn với `patient_id` và `encounter_id`. Bắt buộc đi qua `pii_redactor.py` lọc sạch danh tính cá nhân trước khi gửi ngữ cảnh lâm sàng (`ClinicalContext`) sang AI.
2. **Trụ cột 2 (KG - Curated Standards - Golden Truth):** Danh mục 146 LOINC với 2 lớp ngưỡng sinh lý & lâm sàng, ICD-10 Bộ Y tế, Dược thư quốc gia DDI, NANDA-NIC-NOC, chống chỉ định bệnh lý và an toàn cho con bú. **Đây là nguồn duy nhất được nạp vào Core Knowledge Graph và Lưới an toàn tiền định.**
3. **Trụ cột 3 (AI CORE - Clinical Co-Pilot):** Điều phối đa tác nhân, 3-Tier RAG Engine, Phanh an toàn tiền định, Zero-PHI Airlock Gateway và bộ kiểm định Post-LLM Verifier.
4. **Trụ cột 4 (DATASETS & EVALS - Offline Benchmarks & Golden Sets):** 134.529 ca bệnh giả lập Mila DDXPlus, MIT ClinicalML HealthKG, WHO ICD-10 full, MIMIC-IV Demo và bộ câu hỏi đánh giá chất lượng (Golden QA). Chỉ dùng cho việc nghiên cứu ngoại tuyến và benchmark mô hình.

---



## 6. HƯỚNG DẪN CÀI ĐẶT & KHỞI CHẠY

### 6.1. Yêu cầu Hệ thống & Phiên bản Công cụ
- **Cấu hình phần cứng:**
  - *Tối thiểu:* CPU 4 cores, RAM 8GB, 5GB dung lượng ổ cứng trống (đủ chạy máy chủ API, In-Memory KG, Rule-based và Frontend).
  - *Khuyên dùng (nếu chạy mô hình nhúng FAISS/BGE-M3 nội bộ):* CPU 8 cores hoặc GPU NVIDIA (VRAM $\ge 4$GB, CUDA), RAM 16GB.
- **Phiên bản công cụ (Tool Versions):**
  - **Python:** `>= 3.11` (Khuyên dùng `3.12` hoặc `3.13` với trình quản lý gói `uv >= 0.4.x`).
  - **Node.js:** `>= 18.x` (Khuyên dùng LTS `20.x` hoặc `22.x` kèm `npm >= 9.x`).
  - **Hệ điều hành:** Windows 10/11 (PowerShell 5.1+ / PowerShell 7+), Linux hoặc macOS.
  - **Docker & Docker Compose** (Tùy chọn: phục vụ chạy cụm HAPI FHIR R4, Postgres Event Store, Qdrant).

### 6.2. Cài đặt Nhanh (Quickstart)

#### Cách 1: Trên Windows (PowerShell — không cần `make`)

```powershell
# 1. Clone repository và mở thư mục
git clone git@github.com:civi0411/CarePulse.git
cd CarePulse

# 2. Cài đặt thư viện Python (qua uv) và Node packages cho Frontend
uv sync --all-extras
cd frontend; npm install; cd ..

# 3. Cấu hình .env và cấp token khoa phòng (xem mục 6.2.1 bên dưới)

# 4. Khởi chạy Backend API (Cổng 8000)
uv run uvicorn backend.app.presentation.main:app --reload --host 127.0.0.1 --port 8000

# 5. Khởi chạy Frontend Workstation (Cổng 5173 - mở cửa sổ PowerShell mới)
cd frontend
npm run dev
```

#### Cách 2: Trên Linux / macOS (qua Makefile)

```bash
# 1. Clone repository
git clone git@github.com:civi0411/CarePulse.git
cd CarePulse

# 2. Cài đặt môi trường Python & Frontend qua Makefile
make setup

# 3. Kích hoạt môi trường ảo
source .venv/bin/activate

# 4. Cấu hình .env và cấp token khoa phòng (xem mục 6.2.1)

# 5. Khởi chạy Backend API (Cổng 8000)
make api

# 6. Khởi chạy Frontend Workstation (Cổng 5173 - mở terminal mới)
make fe-dev
```

Truy cập giao diện lâm sàng tại: **`http://localhost:5173`**  
Truy cập tài liệu Swagger API tại: **`http://localhost:8000/docs`**

Luồng kiểm định y lệnh (vai "Bác sĩ · kiểm định thuốc") cần thêm dữ liệu dược sĩ, khoá LLM và image Docker riêng:
làm theo [`docs/PHARMACIST.md`](docs/PHARMACIST.md#cài-đặt-và-chạy-luồng-kiểm-định-y-lệnh).
#### 6.2.1. Cấu hình `.env` và token khoa phòng

Mọi API `/api/v1/ward/*` (phiếu y lệnh, bác sĩ và dược sĩ duyệt, kế hoạch điều dưỡng) yêu cầu token Bearer đã ký. Vai người thao tác lấy từ token, không lấy từ request. Thiếu `CAREPULSE_AUTH_SECRET` thì backend từ chối mọi token (401).

**Bước 1: tạo khóa ký** (tối thiểu 32 byte) và ghi vào `.env` ở gốc repo:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

```dotenv
# .env (không commit)
CAREPULSE_AUTH_SECRET=<chuỗi vừa tạo>

# Tùy chọn: LLM. Nhà cung cấp và model phải nằm trong danh sách duyệt config/llm.yaml; để trống = Safe Mode
LLM_PROVIDER=
LLM_MODEL=
LLM_API_KEY=

# Tùy chọn: định tuyến chatbox điều dưỡng bằng Jev (config/nurse_routing.yaml); thiếu khóa = chatbox hỏi lại người dùng chọn chức năng
TYPESAFE_API_KEY=
```

**Bước 2: cấp token cho từng vai**, mỗi vai **một người dùng khác nhau**: một người không được xác nhận cùng một dòng y lệnh ở hai vai.

```bash
# Trên Windows PowerShell (dùng uv run trực tiếp, không cần activate venv):
uv run python scripts/security/issue_dev_token.py --user u-bs-ylenh  --role doctor_order --ttl-hours 8
uv run python scripts/security/issue_dev_token.py --user u-bs-thuoc  --role doctor_drug  --ttl-hours 8
uv run python scripts/security/issue_dev_token.py --user u-dieuduong --role nurse        --ttl-hours 8

# Trên Linux / macOS:
python scripts/security/issue_dev_token.py --user u-bs-ylenh  --role doctor_order --ttl-hours 8
python scripts/security/issue_dev_token.py --user u-bs-thuoc  --role doctor_drug  --ttl-hours 8
python scripts/security/issue_dev_token.py --user u-dieuduong --role nurse        --ttl-hours 8
```

**Bước 3: đặt token vào `frontend/.env.local`** (đã nằm trong `.gitignore`), rồi khởi động lại frontend:

```dotenv
VITE_WARD_TOKEN_DOCTOR_ORDER=<token doctor_order>
VITE_WARD_TOKEN_DOCTOR_DRUG=<token doctor_drug>
VITE_WARD_TOKEN_NURSE=<token nurse>
```

Giao diện gửi token của vai đang chọn ở ô "Vai". Token hết hạn hoặc đổi `CAREPULSE_AUTH_SECRET` → cấp lại token (API trả 401).

> **Chỉ dùng cho phát triển:** biến `VITE_*` được đóng gói vào mã frontend, ai tải trang cũng đọc được. Khi liên kết SSO, thay adapter `HmacTokenVerifier` bằng adapter đọc phiên SSO.

Phân hệ Dược lâm sàng (vai "Dược sĩ lâm sàng") sử dụng dữ liệu dược viện và truy xuất đa tầng: xem chi tiết tại [`docs/PHARMACIST.md`](docs/PHARMACIST.md).  
Xem chi tiết phân hệ Bác sĩ tại [`docs/DOCTOR.md`](docs/DOCTOR.md) và phân hệ Điều dưỡng tại [`docs/NURSE.md`](docs/NURSE.md).  
Bộ tài liệu chuẩn hóa hoàn chỉnh xem tại [`docs/README.md`](docs/README.md).

---

### 6.3. Kiểm thử (Test Suite)

```bash
# Windows PowerShell
uv run pytest -v

# Linux / macOS
make test
# hoặc: uv run pytest -v
```

<div align="center">
<b>CarePulse — Kiến tạo Chuẩn mực An toàn Mới cho Trí tuệ Nhân tạo Lâm sàng Bệnh viện</b><br/>
Phát triển bởi một số thành viên Đội ngũ Kỹ sư AI thực chiến VinUni & Bác sĩ Lâm sàng Vinmec Central Park × CarePulse
</div>
