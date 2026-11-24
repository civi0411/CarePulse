# AGENT_RULEBOOK.md — SỔ TAY QUY TẮC PHÁT TRIỂN AGENT & KIẾN TRÚC SẠCH

> **Áp dụng cho:** Tất cả Kỹ sư phần mềm, AI Agents, Prompt Engineers và AI Vibe Devs tham gia phát triển dự án **CarePulse**.  
> **Mục tiêu:** Giữ vững kiến trúc sạch 4 Trụ cột (Clean Architecture / Hexagonal Ports & Adapters), hướng đối tượng chuẩn (OOP), an toàn dữ liệu y tế (HIPAA / Luật Khám chữa bệnh 2023) và zero regression.

---

## 1. MƯỜI QUY TẮC BẤT BIẾN KHI VIẾT CODE AGENT (THE 10 HARD RULES)

1. **Tuân thủ Thin Agent ABC:** Mọi Agent nghiệp vụ lâm sàng bắt buộc kế thừa từ `ClinicalAgent` hoặc `BaseClinicalAgent` (`core.agents.base`). Tuyệt đối không tự viết các hàm tiền kiểm/hậu kiểm ad-hoc bên trong Agent — hãy dùng `AgentPipeline` và `PipelineInterceptor` (`core.agents.pipeline`).
2. **Giao tiếp qua Encounter Blackboard:** Các Agent trong cùng một đợt khám/điều trị chia sẻ dữ liệu qua `EncounterBlackboard` (`core.agents.blackboard`). Không truyền dict vô định hình hay phụ thuộc vào side-effects ngầm.
3. **Deterministic Safety Grid là Tối thượng (Bất biến 1):** LLM không bao giờ được phép ghi đè cảnh báo cấp độ `CRITICAL` hay `HARD BLOCK` từ `DeterministicSafetyGrid` (`core.clinical_domains.pharmacy.safety_grid`).
4. **Không bao giờ Tự động Phê duyệt (Zero Auto-Approve - Bất biến 2):** Mọi y lệnh thuốc, chẩn đoán, lịch tiêm hay xuất viện bắt buộc phải đi qua Human Gate (`GATE_3`, `GATE_4`, `GATE_6`, `GATE_5`) với chữ ký xác nhận của nhân viên y tế có thẩm quyền.
5. **Truy xuất Nguồn gốc 100% (Strict Provenance - Bất biến 3):** Mọi khuyến cáo điều trị của AI phải đính kèm `source_id` trỏ thẳng tới guideline chính thống trong `knowledge/`. Không có source $\rightarrow$ Không hiển thị.
6. **Zero PHI/PII qua Airlock Gateway (Bất biến 4):** Mọi lệnh gọi tới LLM API bên ngoài bắt buộc phải đi qua `core.infrastructure.llm.gateway.llm_gateway`. Airlock sẽ tự động khử định danh (tên, SĐT, CCCD, ngày sinh) qua `pii_redactor` trước khi rời khỏi ranh giới hệ thống. Trạng thái ca bệnh duy trì tạm trong RAM; bản nháp lưu tại `ThinAIStore` với TTL 24h và hỗ trợ quyền xóa sạch (`purge_encounter_derived_data`).
7. **Event Store & Audit Bất biến (Append-Only - Bất biến 5):** Mọi Domain Event, quyết định lâm sàng và audit log được ghi nhận bất biến vào cơ sở dữ liệu Event Sourcing (`core.infrastructure.events.store`) và `ai_audit_events` (lưu SHA-256 hash đầu vào, không lưu PHI). Tuyệt đối cấm thao tác `UPDATE` hoặc `DELETE` trên dữ liệu kiểm toán.
8. **Phân định Ranh giới Quyền hạn Điều dưỡng (Bất biến 6):** Phân định rạch ròi giữa quyền tự chủ của điều dưỡng (`AUTONOMOUS` - đo sinh hiệu, hướng dẫn tập thở) và các can thiệp bắt buộc có y lệnh bác sĩ (`ORDER_REQUIRED` - tiêm truyền tĩnh mạch, dùng thuốc).
9. **Safe Mode Fallback (Bất biến 7):** Khi thiếu dữ liệu xét nghiệm, mất kết nối hoặc độ tin cậy thấp $\rightarrow$ Chuyển trạng thái sang `degraded` hoặc `blocked`, chuyển giao quyền quyết định hoàn toàn cho nhân viên y tế.
10. **Không phụ thuộc ngược (One-Way Dependency Rule):**
    * `core/` KHÔNG BAO GIỜ import từ `backend/app/presentation/`.
    * `core/` KHÔNG BAO GIỜ import từ `scripts/`.
    * `knowledge/` là tri thức y khoa chỉ đọc (Read-only), Human Curate Only.

---

## 2. BẢNG TRA CỨU "CODE GOES WHERE" (ĐẶT MÃ Ở ĐÂU TRONG 4 TRỤ CỘT?)

Hệ thống CarePulse được chuẩn hóa vật lý theo đúng 4 Trụ cột Clean Architecture:

| Trụ cột kiến trúc | Khi bạn muốn... | Đặt code ở đâu? | File / Thư mục chuẩn |
|---|---|---|---|
| **1. Pure Domain Layer** (`core/domain/`) | Định nghĩa thực thể nghiệp vụ (Bệnh nhân, Sinh hiệu, Xét nghiệm, Y lệnh) | Domain Entities & Aggregate Roots | `core/domain/encounter.py` |
| | Định nghĩa sự kiện miền lâm sàng (Domain Events) | Domain Event Schemas & EventTypes | `core/domain/events.py` |
| | Quản lý trạng thái Human Gates & Chuyển trạng thái | Gate FSM Models | `core/domain/gates.py` |
| | Thiết lập hợp đồng trừu tượng (Hexagonal Ports) | Driven Ports Interfaces | `core/domain/ports.py` |
| **2. Agent Orchestration** (`core/agents/`) | Điều phối 5 Giai đoạn & 4 Human Gates | Clinical Orchestrator | `core/agents/orchestrator.py` |
| | Chuỗi Interceptor tiền/hậu xử lý an toàn tác nhân | Agent Pipeline & Interceptors | `core/agents/pipeline.py` |
| | Bộ nhớ làm việc chia sẻ theo đợt khám (Blackboard) | Encounter Blackboard | `core/agents/blackboard.py` |
| | Cập nhật hoặc thêm 8 Clinical Agents độc lập | Clinical Agent Implementations | `core/agents/clinical/` (`diagnostic.py`, `order_builder.py`, `nursing_planner.py`, `delta_monitoring.py`, `discharge.py`, `nurse_assistant.py`, `pharmacist_consultant.py`, `care_note_drafter.py`) |
| **3. Clinical Bounded Contexts** (`core/clinical_domains/`) | Chẩn đoán NLP, tính điểm CURB-65, PSI, bộ lọc F0-F7 | Doctor Subsystem | `core/clinical_domains/doctor/` (`nlp.py`, `scoring.py`, `hybrid_pipeline.py`) |
| | Thẩm định DDI, chỉnh liều suy thận eGFR, quyền lợi BHYT | Pharmacy Subsystem | `core/clinical_domains/pharmacy/` (`safety_grid.py`, `interactions.py`, `renal.py`, `bhyt.py`) |
| | Kế hoạch chăm sóc NANDA-NIC-NOC, kiểm tra 5 Đúng | Nursing Subsystem | `core/clinical_domains/nursing/` (`care_plan_kb.py`, `order_checker.py`, `assistant/`) |
| **4. Infrastructure Layer** (`core/infrastructure/`) | Lưu trữ sự kiện bất biến (Event Sourcing) | Append-Only Event Store | `core/infrastructure/events/` (`store.py`, `bus.py`, `schema.py`) |
| | Tích hợp chuẩn y tế HL7 FHIR R4 | FHIR Client, Validator & Mapper | `core/infrastructure/fhir/` (`client.py`, `validator.py`, `mapper.py`) |
| | Quản trị dữ liệu & Khử định danh người bệnh (Zero-PHI) | Governance & PII Redactor | `core/infrastructure/governance/` (`pii_redactor.py`, `rbac.py`, `release_state.py`) |
| | Đồ thị tri thức y khoa & Chuẩn hóa tên thuốc | Knowledge Graph & Drug Normalizer | `core/infrastructure/kg/` (`service.py`, `builder.py`, `drug_normalizer.py`) |
| | Cổng giao tiếp LLM an toàn (Airlock Shield) | LLM Gateway | `core/infrastructure/llm/` (`gateway.py`, `client.py`) |
| | Kho lưu trữ EMR phục vụ demo & chạy offline | EMR Repositories | `core/infrastructure/repositories/` (`in_memory_encounter_repo.py`, `sqlite_encounter_repo.py`) |
| | Interceptors an toàn hệ thống (Pre/Post Execution) | Safety Guards | `core/infrastructure/safety/` (`pre_execution.py`, `post_generation.py`, `post_commit.py`) |
| **Tầng Trình diễn** (`backend/app/presentation/`) | Endpoint REST API Version 1 theo từng phân hệ | Presentation Routers | `backend/app/presentation/api_v1/routers/` |
| | Khởi tạo ứng dụng FastAPI và middleware | FastAPI Application Entrypoint | `backend/app/presentation/main.py` |
| **Tri thức Lâm sàng** (`knowledge/`) | Bổ sung hướng dẫn điều trị, dược thư, quy trình kỹ thuật | Clinical Knowledge Base (Read-only) | `knowledge/doctor/`, `knowledge/pharmacist/`, `knowledge/nurse/`, `knowledge/shared_standards/` |

---

## 3. CHECKLIST 6 BƯỚC TRƯỚC KHI TẠO COMMIT (PRE-COMMIT CHECKLIST)

Trước khi commit bất kỳ thay đổi nào vào repo CarePulse, bạn bắt buộc phải kiểm tra 6 bước sau:

- [ ] **Bước 1: Không có PHI/PII hardcode:** Không có tên người thật, CCCD, SĐT thật trong code hoặc tests (chỉ dùng dữ liệu giả lập được khai báo rõ).
- [ ] **Bước 2: Không sửa `core/contracts.py`:** Không tự ý thay đổi các Human Gates (`GATE_3`, `GATE_4`, `GATE_6`, `GATE_5`).
- [ ] **Bước 3: Không phá vỡ luồng Dependency:** Kiểm tra file của bạn không import từ tầng cao hơn (Presentation / Scripts) vào tầng thấp hơn (Core / Domain).
- [ ] **Bước 4: Strict Provenance:** Bất kỳ Agent nào sinh dữ liệu đều phải kèm `source_id` hợp lệ.
- [ ] **Bước 5: Chạy Test Suite thành công:** `export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH" && uv run pytest` phải vượt qua 100% tests (hiện tại: 303 passed).
- [ ] **Bước 6: Build Frontend thành công:** `cd frontend && npm run build` phải build sạch không lỗi TypeScript.

---

## 4. TUYỆT ĐỐI KHÔNG TỰ ĐỘNG GIT PUSH
Mọi thao tác commit phải được giữ ở local repository (`origin/vi` hoặc local tracking branch). **Chỉ thực hiện `git push` khi người dùng (USER) trực tiếp ra lệnh rõ ràng.**
