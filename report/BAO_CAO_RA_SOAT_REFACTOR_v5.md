# Báo cáo rà soát & refactor sau đợt cập nhật CarePulse v5.0

| Mục | Nội dung |
|---|---|
| Ngày rà soát | 29/11/2026 |
| Phạm vi | 10 commit ngày 27/11/2026 (PR #36 → #45, ~35.000 dòng thay đổi). Đối chiếu lại với `origin/main` mới nhất (PR #46–#48, `73cb5af`) trước khi mở PR |
| Căn cứ | `AGENTS.md`, `CLAUDE.md`, `docs/` (ưu tiên `PRD_COLLAB_CP04_CP02.md`, `prd_vi.md` v5.0, `CAREPULSE_MASTER_BLUEPRINT_v1.md`), mã nguồn `core/`, `backend/`, `data/`, `scripts/`, `tests/` |
| Cách đo | Chạy lại toàn bộ `pytest`, dựng lại KG, đếm trực tiếp dữ liệu seed và SQLite, quét AST kích thước hàm và phụ thuộc giữa các tầng |

---

## 1. Tóm tắt điều hành

Đợt cập nhật v5.0 thêm nhiều năng lực: 6 plugin CLS, 12 hệ cơ quan, Verifier V0–V8, 66 disease card, 110 ca seed và 31 contract AST. Kiến trúc **chưa sạch hẳn**. Có bốn nhóm vấn đề chính:

1. **An toàn và phân quyền: 2 lỗi thật.**
   - Dược sĩ (`doctor_drug`) bị nhận nhầm là bác sĩ khi duyệt Human Gate. **PR này sửa.**
   - Cờ `DEGRADED` của VectorDB bị che thành `REAL_HYBRID`, vi phạm Bất biến 3. **Upstream đã sửa song song** ở PR #46 (`1294314`) bằng cùng logic, nên PR này không đụng tới.
2. **Luồng hệ thống: một quy tắc nghiệp vụ có 3 phiên bản.** Câu hỏi "ai ký y lệnh (GATE_4)" có 3 câu trả lời khác nhau giữa config, code chạy thật và tài liệu. Trạng thái ca bệnh cũng đang nằm ở 3 đường ống song song không đồng bộ với nhau.
3. **Xây dựng bộ dữ liệu: cùng một nguồn nhưng 3 cách nạp, 2 seeder lệch nhau, 2 stack vector không tương thích.**
   - `patients.db` trên máy đang có 0 dòng sinh hiệu, chẩn đoán và y lệnh, trong khi JSON seed có đủ.
   - Pipeline ingest BGE-M3 của dược dựng ra index mà runtime không bao giờ đọc.
4. **Tài liệu lệch nhau và lệch code.** Số test được ghi là 218, 303, 651, 681 hoặc 697 tùy tài liệu. Verifier ghi V0–V6, V0–V7 hoặc V0–V8. Có 10 file được docs nhắc tới nhưng đã bị xóa. `AGENTS.md` (sổ tay cho AI agent) còn hướng dẫn sửa các file không tồn tại.

**Kết quả test:**

| Thời điểm | Passed | Failed | Ghi chú |
|---|---|---|---|
| Trước khi sửa | 692 | 5 | 1 bug thật (F4), 3 do rác `__pycache__`, 1 do `patients.db` local |
| Sau khi sửa | **697** (+1 test hồi quy mới) | **1** | Test còn fail chỉ do `patients.db` local sinh từ seeder runtime. Chạy `seed_database.py` (như CI) thì pass. Đã kiểm chứng và khôi phục DB nguyên trạng |

---

## 2. Đợt cập nhật 27/11 đã thay đổi những gì

| PR | Commit | Nội dung chính | Quy mô |
|---|---|---|---|
| #36 | `a4d343b` | Knowledge & data: 66 disease card, 183 mã `FIND_*`, 5 YAML luật liên cơ quan/cascade, 110 ca seed, `qd5948_drug_map.json` | +19.641 / −427 |
| #37 | `7e28aad` | Domain: `paraclinical.py`, `ports.py` mở rộng (+359), `timeline.py`. **Xóa `core/contracts.py`**, chuyển nội dung vào `core/domain/gates.py` | +727 / −156 |
| #38 | `b33eb1a` | Clinical domains: `organ_intelligence/`, SafetyGrid 6 lớp, `scoring/` gộp, bỏ FAISS/BM25 cũ, chuyển `pharmacy/rag/ingest` ra `scripts/` | +2.444 / −2.665 |
| #39 | `abfa24f` | Infrastructure: `UnifiedQdrantStore`, `bootstrap.py`, `entity_resolver.py`, Verifier, LLM tools, bỏ `events/bus.py`, `post_generation.py`, `context_assembler.py`, `nurse_routing.yaml` | +1.765 / −895 |
| #40 | `bfd7b27` | Agents: `WardCoordinator`, `TurnEngine` interpreters (panels, multimodal), `council/`, `cls_blocks/`, `clinical_facades*` | +4.212 / −174 |
| #41 | `ae27626` | API: router mỏng hơn, Idempotency-Key, Selective 409, `ward_schemas.py` | +459 / −437 |
| #42 | `af5f824` | UI: Artifact UI, CLS Simulation, KillSwitch modal, 8 mẫu in | +3.265 / −2.142 |
| #43 | `3794672` | Tests: 31 contract AST, các bộ test wave/phase mới | +2.023 / −201 |
| #44 | `c097fe9` | Scripts: `build_compiled_kb.py`, `seed_100_patients.py`, `pharmacy_ingest/`, xóa script FAISS/LoRA | +1.812 / −397 |
| #45 | `660e70d` | Docs: PRD v5.0, Master Blueprint, Pitch, demo script | +2.278 / −276 |

Sau đó, ngày 28/11 có thêm `docs/PRD_COLLAB_CP04_CP02.md` (chưa commit). Tài liệu này tuyên bố các đặc tả v4.1 (`ARCHITECTURE.md`, `CONTRACTS.md`, `DOCTOR.md`, `NURSE.md`, `PHARMACIST.md`, `AGENT_RULEBOOK.md`, `README.md`) **đã bị v5.0 thay thế**, nhưng các file đó vẫn đang nằm trong repo và vẫn là nơi AI agent đọc đầu tiên.

---

## 3. Số liệu đo lại so với tài liệu

| Chỉ số | Đo thực tế (29/11) | PRD v5.0 | Blueprint v1 | Docs khác |
|---|---|---|---|---|
| Pytest | **692 passed / 5 failed** (697 test, đo trên `ab29d36`) | 697 passed, 0 failed | 681 passed | CLAUDE.md: 218 · RULEBOOK: 303 · AGENTS.md: 651 (đã sửa thành 697 ở `ed32c1a`) |
| Contract AST | 46 test function (Contract 1–31) | 31 luật / 46 test | 39 contract test | — |
| KG | **2.283 nodes / 5.262 edges** | 2.283 / 5.262 ✓ | 2.092 / 4.884 | — |
| `knowledge/` | **1,706 MB** | 1,667 MB | 1,576 KB | ARCHITECTURE: "13 Disease Cards" |
| Disease card | **66** | 66 ✓ | "~30 thẻ lộ trình" | ARCHITECTURE.md: 13 |
| Mã `FIND_*` | **183** | 183 ✓ | — | — |
| Gold chunks | BS **450** · Dược 3.126 · ĐD 1.647 | — | BS 318 | — |
| Endpoint API | **84** (+`/health`) | 81 | — | AGENTS.md: "10 routers + chat, 81 endpoints" |
| Verifier | `verifier.py` V0–V8 | V0–V8 | V0–V6 | `claim_plan.py`: V0–V7 · `main.py`: V0–V6 |
| Số Clinical Agent | **8** | 8 | — | CLAUDE.md: 7 |
| Bảng ThinAIStore | **5** (+ `clinical_events` trong cùng file DB) | — | — | ARCHITECTURE/CONTRACTS/docstring: "đúng 4 bảng" |
| TTL bản nháp | 24h khi lưu, 48h sau xuất viện | 48h | 48h | RULEBOOK/CONTRACTS: 24h |
| Hệ cơ quan | 12 (`organ_intelligence`) | 12 | "9+1" | — |

---

## 4. Phát hiện về logic luồng hệ thống

### F1 · [P0, đã sửa] Dược sĩ bị nhận diện là bác sĩ khi duyệt Human Gate
- **Vị trí:** `core/agents/orchestrator.py` → `ClinicalOrchestrator._normalize_role`.
- **Nguyên nhân:** hàm so khớp bằng chuỗi con (`"doc" in role`). Mã vai chuẩn của Dược sĩ là `ClinicalRole.PHARMACIST = "doctor_drug"`, có chứa "doc", nên bị trả về `attending_physician`.
- **Hệ quả:** Dược sĩ duyệt được GATE_3 (chẩn đoán) và GATE_5 (xuất viện). Đã tái hiện trực tiếp.
- **Đã sửa:** chuyển sang bảng ánh xạ khớp chính xác. Vai lạ giữ nguyên nên sẽ bị từ chối (fail-closed). Thêm test hồi quy `test_pharmacist_role_code_is_not_normalized_to_physician`.

### F2 · [P0, cần quyết định] API duyệt gate và reset không xác thực
- `POST /api/v1/gates/{gate_id}/approve` (`workflow_router.py`) lấy `actor_role` và `actor_id` **từ body request**. Điều này trái với nguyên tắc ghi trong `auth.py` và README: "vai chỉ lấy từ token đã ký". Bất kỳ ai cũng có thể tự xưng `attending_physician`.
- `POST /api/v1/ward/reset` không có `current_principal`: một request ẩn danh xóa được toàn bộ trạng thái phiếu đi buồng trong RAM.
- Frontend hiện **không gọi** API gate của workflow, nên sửa sẽ không vỡ UI. Phải cập nhật `tests/domain/test_p0_safety_and_rbac.py` và `tests/presentation/test_api_endpoints.py` (đang gửi role trong body).
- **Đề xuất:** dùng `Depends(current_principal)` cho cả hai endpoint. Giới hạn `/reset` cho vai `supervisor`/`admin` hoặc tắt hẳn khi không ở chế độ sandbox.

### F3 · [P0, cần quyết định] GATE_4 (ký y lệnh) có 3 quy tắc khác nhau

| Nguồn | Ai phải ký GATE_4 |
|---|---|
| `core/domain/gates.py` + `config/gates.yaml` + `rbac.py` | Bác sĩ **+ Dược sĩ + Điều dưỡng**, `all_required` |
| Code chạy thật (`ward/orders.py::_required_signers`) | Mặc định `CAREPULSE_ORDER_MODE=two_lane` và kill switch `enable_two_lane_orders=True`, nên **chỉ Bác sĩ** ký. Dược sĩ hậu kiểm qua ticket |
| `ward/orders.py` (docstring đầu file), CLAUDE.md, README, `task_scheduler.py` | Bác sĩ **+ Dược sĩ** (`dual_sign`). Lý do khóa MAR hiển thị "Chờ Bác sĩ & Dược sĩ ký duyệt GATE_4", sai với chế độ đang chạy |
| PRD v5.0 §3.2 | "Bác sĩ + Dược sĩ (+ ĐD)" |
| Blueprint v1 §1.3 | Bác sĩ ký là `OFFICIAL` ngay, Dược sĩ hậu kiểm bất đồng bộ |
| AGENTS.md, NURSE.md, CONTRACTS.md | Đồng thuận 3 bên, Điều dưỡng duyệt GATE_4 |

Commit `e68e4fd` (25/11) đã bỏ quyền ký của điều dưỡng trong ward, nhưng **không** cập nhật `GATES`/`gates.yaml`/`rbac.py`. Hiện `ClinicalOrchestrator.approve_gate("GATE_4")` vẫn đòi đủ 3 vai.

**Đề xuất:** team và bác sĩ cố vấn chốt **một** mô hình (khuyến nghị: `two_lane` cho nội trú như Blueprint, `dual_sign` là cấu hình bật được). Sau đó đặt quy tắc ở **một nơi duy nhất** (`gates.yaml`), để `_required_signers`, `GATES`, `rbac.py` và thông báo UI cùng đọc từ đó.

### F4 · [P0, upstream đã sửa ở PR #46] Cờ `DEGRADED` bị che thành `REAL_HYBRID`
- **Vị trí:** `core/domain/ports.py` → `CompositeHybridRetriever._detect_retriever_mode`.
- **Nguyên nhân:** `UnifiedQdrantStore.last_retrieval_mode` được khởi tạo là `"REAL_HYBRID"`. Hàm detect lấy `last_retrieval_mode or retrieval_mode`, nên giá trị khởi tạo thắng trạng thái thực (`retrieval_mode = DEGRADED` khi không có mô hình embedding).
- **Hệ quả:** chat 3 vai báo "truy xuất lai thật" trong khi đang chạy fallback từ vựng. Đây là vi phạm Bất biến 3 (Fail-Closed minh bạch), do test `test_unified_chat_3_roles_real_case_calls_composite_graph_rag` phát hiện.
- **Trạng thái:** đã được sửa trên `main` ở commit `1294314` (PR #46): chỉ cần một trong hai cờ báo `DEGRADED` thì kết quả là `DEGRADED`. Bản sửa trùng của tôi đã bỏ khỏi PR này. Gốc rễ vẫn còn: `last_retrieval_mode` vẫn được khởi tạo sẵn là `"REAL_HYBRID"`. Nên khởi tạo bằng `None` để không còn nơi nào khác đọc nhầm giá trị đó.

### F5 · [P1] Vùng "Human Only" của Human Gates mất bảo vệ
- `core/contracts.py` (`[LOCKED] Tuyệt đối không sửa`) đã bị xóa trong `7e28aad`. Định nghĩa gate được chuyển sang `core/domain/gates.py`.
- `.claude/hooks/boundary_guard.py`, `.claude/settings.json` (deny), `AGENT_RULEBOOK.md` bước 2, CLAUDE.md và cả PRD_COLLAB §6 vẫn chỉ bảo vệ hoặc nhắc tới `core/contracts.py`. **Hiện không có rào nào chặn agent sửa `gates.py`.**
- **Đề xuất (cần người phụ trách duyệt, tôi không tự sửa hook):** thêm `core/domain/gates.py` và `config/gates.yaml` vào `PROTECTED` của hook và vào `deny` của settings. Cập nhật docs trỏ về file mới.

### F6 · [P1] 3 đường ống trạng thái ca bệnh song song

```
(A) Product Core  : ward_router → WardCoordinator + WardService (dict camelCase, WardStateStore)  ← frontend dùng
(B) Headless      : workflow/encounters_router → ClinicalOrchestrator (gate trong RAM theo encounter)
                    + ClinicalTurnEngine + ClinicalProductSession (Encounter từ SQLite repo)
(C) Copilot chat  : chat_api → UnifiedChatOrchestrator → Agents + Session + CaseTools(ward) + Composite RAG
```

- Trạng thái "y lệnh chính thức" ở (A) (`sheet.status == official`) và `GateStatus` GATE_4 ở (B) là **hai nguồn sự thật độc lập**. Ký ở UI không làm `GateStatus` đổi, và ngược lại.
- (A) đọc ca từ `clinical_cases.json`. (B) đọc từ `patients.db` qua `SqliteEncounterRepository`. Cùng một ca có thể khác nhau tùy kênh (xem D1).
- **Đề xuất:** chọn (A) làm luồng duy nhất có quyền ghi trạng thái gate. (B) chuyển thành adapter chỉ đọc, hoặc gọi cùng một `GateService`. Gom gate state vào `Encounter`/Event Store thay vì dict trong RAM của orchestrator.

### F7 · [P1] `WardService` đặt sai bounded context và vi phạm phân tầng
- `core/clinical_domains/nursing/ward/` đang chứa y lệnh bác sĩ (`orders.py`), hàng đợi ngoại lệ dược sĩ (`exceptions_queue.py`), CLS cascade/chẩn đoán (`cls_cascade.py`). Đây là **hub điều phối liên vai** chứ không phải nghiệp vụ điều dưỡng. Blueprint §9 cũng ghi việc này là việc còn tồn ("rút module điều phối chung khỏi `nursing/ward/service.py`").
- `ward/service.py` import thẳng `event_store`, `WardStateStore`, `ThinAIStore`, `encounter_repository`, `pii_redactor`. `ward/chat.py` import thẳng `sqlite_encounter_repository`. Như vậy Tầng 3 đang phụ thuộc trực tiếp Tầng 5 thay vì đi qua port.
- `clinical_facades.py` re-export nguyên singleton `ward` cho router dùng, nên facade bị thủng.
- **Đề xuất:** tách `ward/` thành `core/agents/ward/` (application) gồm `orders`, `exceptions_queue`, `cls_cascade`, và giữ lại phần điều dưỡng thật (`nursing.py`, `note.py`, `nursing_task_service.py`) trong `nursing/`. Thay import infrastructure bằng `resolve_port(...)`.

### F8 · [P1] Tầng 3 "0% LLM" nhưng import thẳng LLM
- `pharmacy/chat/answer.py`, `pharmacy/chat/assistant.py`, `nursing/rag/llm_adapter.py`, `nursing/assistant/agent.py` import `llm.client`, `llm.gateway`, `llm.verifier`.
- `answer.py` còn import cả `generate_text` (client trực tiếp) lẫn `llm_gateway`.
- 12 file trong `clinical_domains/` import `core.infrastructure.*`, và 30 file tự đọc file (YAML/JSON/SQLite).
- **Đề xuất:** chuyển phần "chat/LLM" của dược và điều dưỡng lên `core/agents/` (đã có `PharmacistConsultantAgent`, `NurseAssistantAgent`), để Tầng 3 chỉ còn luật tất định. Thêm contract AST cấm `clinical_domains` import `core.infrastructure.llm`.

### F9 · [P2] 3 bộ từ vựng vai trò và 6 bảng ánh xạ chép tay
- UI/token dùng `doctor_order | doctor_drug | nurse`. Gate/RBAC dùng `attending_physician | clinical_pharmacist | charge_nurse`. Ngoài ra còn `doctor | pharmacist | nurse`.
- Ánh xạ được viết lại ở `ward/orders.py::normalize_role`, `ward/service.py::ACTOR_ROLE`, `orchestrator.py`, `rbac.py`, `fsm/reset_policy.py` (vẫn reset cả chữ ký điều dưỡng) và `qdrant_store._normalize_domain`. Bug F1 sinh ra từ đúng chỗ này.
- **Đề xuất:** một hàm duy nhất `ClinicalRole.parse()` (đã có trong `ports.py`) cộng một bảng `ClinicalRole → gate_role`. Các nơi khác import hàm này thay vì tự viết lại.

### F10 · [P2] `core/domain/ports.py` vừa là port, vừa là service locator, vừa chứa logic
- 645 dòng, trong đó `CompositeHybridRetriever` (~230 dòng logic truy xuất, lọc mâu thuẫn, dựng EvidenceBundle) đặt trong "Pure Domain".
- `_DEFAULT_PORT_SPECS` chứa **đường dẫn module infrastructure dạng chuỗi** (`importlib`). Cách này lách được luật AST "domain không import ra ngoài".
- Có thêm 4 registry riêng (`register_drug_safety_checker`, `register_clinical_brief_builder`, `register_cls_processor`, `register_diagnostic_pipeline`) trùng chức năng `register_port`.
- `resolve_port("identity_verifier")` trả về **class** nếu chưa bootstrap, và **instance** (`HmacTokenVerifier.from_env()`) nếu đã bootstrap. Hành vi phụ thuộc thứ tự import. `bootstrap_runtime()` hiện chạy như tác dụng phụ khi `import core.infrastructure`.
- **Đề xuất:** chuyển `CompositeHybridRetriever` sang `core/infrastructure/rag/`. Gộp 5 registry thành `register_port`. Gọi bootstrap tường minh trong `lifespan` của FastAPI và trong `conftest.py`.

### F11 · [P2] Ngân sách kích thước chỉ áp dụng cho một nhóm module
- 21 file > 500 dòng và 56 hàm > 90 dòng. Lớn nhất: `initial_orders.build` 271 dòng, `NursingPlannerAgent.execute` 260, `reconcile_tasks_with_sheet` 259, `OrderBuilderAgent.execute` 252, `verified_context.assemble` 241.
- Contract 30 chỉ khóa `WardService`, `WardCoordinator`, `ClinicalFacades`, `OrganIntelligence`, `NursingHybridRetriever`, `CanonicalEntityResolver`.
- `ward_router.py` 572 dòng vẫn chứa logic kiểm tra phiên bản, khóa và idempotency (`_check_version`, `_run_with_lock`), chưa thật sự là "router mỏng".

---

## 5. Phát hiện về cách xây dựng bộ dữ liệu

### D1 · [P1] Một nguồn seed, 3 cách nạp, 2 seeder lệch nhau

```
data/patients/seeds/clinical_cases.json  (SSOT, 110 người bệnh / 111 đợt khám)
   ├─► ward/cases.py::load_cases()                 → dict camelCase cho WardService (100 ca nội trú)
   ├─► InMemoryEncounterRepository._seed_pitch_cases → Encounter (RAM)
   ├─► SqliteEncounterRepository._seed_from_json   → patients.db  (KHÔNG nạp vitals/diagnoses/orders/MAR; lưu thêm blob data_json)
   └─► scripts/seed_database.py                    → patients.db  (nạp đủ các bảng; CI chạy bước này)
```

- `patients.db` trên máy hiện có: `patient_vitals = 0`, `patient_diagnoses = 0`, `clinical_orders = 0`, `medication_administration_records = 0`, `nursing_care_notes = 0`. JSON thì có vitals, diagnoses và orders cho cả 111 đợt khám. Đây là DB do seeder runtime sinh ra, và là nguyên nhân test `test_patients_db_clean_boundary_and_mar_care_notes` fail local (CI không fail vì chạy `seed_database.py` trước).
- Encounter được lưu **hai lần trong cùng DB**: bảng chuẩn hóa và cột `data_json`. Hai bản có thể lệch nhau khi `save()`.
- `seed_100_patients.py` **ghi đè** `clinical_cases.json` (SSOT) từ code Python. Quy trình "sinh dữ liệu → SSOT" chưa có bước review hay checksum.
- **Đề xuất:** chỉ giữ **một** ETL `JSON → patients.db` (`seed_database.py`, gọi thành hàm dùng chung), xóa `_seed_from_json` khỏi repository. Repository chỉ đọc. Bỏ cột `data_json`, hoặc bỏ các bảng chuẩn hóa và chọn một trong hai. `WardService` đọc qua `EncounterRepository`/`IHISReadPort` thay vì tự parse JSON.

### D2 · [P2] Schema của seed không đồng nhất
- Trường tùy chọn rất thưa: `stage` 17/111, `lab_results_flat` 15/111, `metadata` 9, `pk_tail_watch` 14, `service_requests` 15, `clinical_notes` 2, `legacy_patient_id` 16/110. Đây là dấu vết của hai thế hệ dữ liệu (16 ca gốc + 94 ca sinh tự động).
- `lab_results_flat` (`{"crp": 86.0}`, khóa theo tên) **trùng nghĩa** với `labs` (khóa theo LOINC). Hai biểu diễn cho cùng dữ kiện dễ lệch nhau.
- `ward_case_id` có mặt ở cả 111 đợt khám nhưng chỉ 100 có giá trị.
- **Đề xuất:** viết JSON Schema cho `clinical_cases.json` (đặt ở `data/patients/schema/`), validate trong CI. Bỏ `lab_results_flat` và chuẩn hóa `labs` theo LOINC làm khóa duy nhất.

### D3 · [P1] Hai stack VectorDB không tương thích, index dược không được dùng

| | Unified (`core/infrastructure/vector/qdrant_store.py`) | Dược (`core/clinical_domains/pharmacy/rag/`) |
|---|---|---|
| Embedding | FastEmbed `paraphrase-multilingual-MiniLM-L12-v2`, **384 chiều** | `BAAI/bge-m3` (**1024 chiều**) + reranker |
| Collection | `carepulse_clinical_v1` | `carepulse_clinical_v1` (**trùng tên, khác số chiều**) |
| Đường dẫn | `data/vector_store/qdrant_local` (`CAREPULSE_QDRANT_PATH`) | fallback `data/pharmacist/qdrant_local` (`QDRANT_PATH`) |
| Client | `QdrantClient` riêng | `QdrantClient` riêng (vi phạm "duy nhất `qdrant_store.py` quản lý VectorDB") |
| Runtime | Dùng | **Không dùng**: `engine.py` luôn chạy `FakeEmbedder` + `GoldJsonlClient` (tìm từ vựng trên JSONL). Chỉ khi `RAG_FAKE=1` mới dùng Qdrant, tức tên cờ bị đảo nghĩa |

- `scripts/pharmacy_ingest/index.py` dựng index BGE-M3 mà runtime không đọc tới. Đây là pipeline dữ liệu "chết".
- Trên máy hiện **không có** `data/vector_store/qdrant_local` mà chỉ có `data/pharmacist/qdrant_local` (+ bản `.bak`). Unified store vì vậy luôn ở trạng thái `DEGRADED` (đúng ra phải báo ra ngoài, xem F4).
- **Đề xuất:** chốt **một** embedding (một model, một số chiều) và một collection có trường `domain` trong payload. Dồn ingest dược vào `UnifiedQdrantStore.ingest_*`. Xóa `pharmacy/rag/store.get_client`. Đổi `RAG_FAKE` thành `CAREPULSE_PHARMACY_RETRIEVAL=lexical|vector`. Thêm script `scripts/build_vector_store.py` dựng lại toàn bộ từ `*/gold/` để README có một lệnh duy nhất.

### D4 · [P1] Dependencies lệch code
- `fastembed` được `qdrant_store.py` dùng nhưng **không khai báo** trong `pyproject.toml`. Môi trường mới sẽ âm thầm rơi vào `DEGRADED`.
- 9 gói trong `dependencies` chính **không được import ở đâu trong code**: `torch` (CUDA 1,9 GB trên Windows), `sentence-transformers`, `faiss-cpu` (đã bị Contract 30 cấm), `litellm`, `langgraph`, `langchain-core`, `peft`, `redis`, `psycopg2-binary`. Chính torch là nguyên nhân `uv run` bị treo khi tải trong phiên rà soát này.
- `.venv` local thiếu `rapidfuzz` và `rank-bm25` (đã khai báo). Tôi đã cài bổ sung 2 gói này để chạy được test.
- **Đề xuất:** xóa các gói không dùng. Chuyển `torch`/`FlagEmbedding` sang extra `ingest` (chỉ cần khi dựng index offline). Thêm `fastembed` vào dependencies chính.

### D5 · [P2] Knowledge chạy thật phụ thuộc vào trụ cột benchmark
- `data/compiled_kb/icd10_who.json` (được `entity_resolver.py` và `nursing/rag/repository.py` đọc) được `build_compiled_kb.py` sinh từ `datasets/benchmarks/icd10_codes/icd10.json`. Theo AGENTS.md, `datasets/` là trụ cột 4 "tuyệt đối không nạp trực tiếp vào vận hành". File này hiện **không có** trên máy, và bị `.gitignore` loại (chỉ `qd5948_drug_map.json` được commit).
- `data/README.md` nói `compiled_kb/` có `icd10_who.json`, không khớp với thực tế.
- **Đề xuất:** commit `icd10_who.json` (kèm SHA-256 như `qd5948_drug_map.json`), hoặc ghi rõ đây là bước build bắt buộc và để CI chạy `build_compiled_kb.py`.

### D6 · [P2] Tên domain không thống nhất
`nurse` / `nursing`, `pharmacist` / `pharmacy` được dùng lẫn lộn trong thư mục (`data/nurse/`, `knowledge/pharmacist/`), payload Qdrant (`"nursing"`, `"pharmacy"`), RBAC scope (`"nurse"`, `"pharmacist"`) và `_normalize_domain` (map `pharmacist→pharmacy`, `nurse→nursing`). README `data/` ghi `domain: doctor | pharmacy | nurse`. **Đề xuất:** một enum `KnowledgeDomain` dùng chung cho cả RBAC và Vector.

### D7 · [P3] Rác dữ liệu trong working tree
Các file chưa track: `data/pharmacist/qdrant_local.bak-20261122`, `ddinter.sqlite.bak-20261122`, `qd5948_ccd.json.bak-20261122`, `bhyt_hdsd.json.bak-20261122`, `gold/chunks.jsonl.bak-20261122`, và `bhyt_hdsd.json` mới. Thư mục `data/pharmacist` hiện nặng 213 MB. Nên chuyển bản backup ra ngoài repo hoặc thêm `*.bak-*` vào `.gitignore`.

---

## 6. Những gì đã refactor trong lượt này

### 6.1. Thay đổi mã nguồn

| # | File | Thay đổi | Lý do |
|---|---|---|---|
| 1 | `core/agents/orchestrator.py` | `_normalize_role` dùng bảng ánh xạ khớp chính xác (`_GATE_ROLE_ALIASES`) | F1: Dược sĩ duyệt được gate của Bác sĩ |
| 2 | `tests/domain/test_p0_safety_and_rbac.py` | Thêm `test_pharmacist_role_code_is_not_normalized_to_physician` | Test hồi quy cho F1 |

Bản sửa F4 trong `core/domain/ports.py` đã bị bỏ khỏi PR vì `main` đã có bản sửa tương đương (PR #46).

### 6.2. Dọn môi trường (không thuộc git)
- Xóa 3 thư mục chỉ chứa `.pyc` của module đã bị xóa: `core/nursing/`, `core/safety/`, `core/clinical_domains/nursing/routing/`. Đây là nguyên nhân 3 contract test fail (`test_core_strictly_four_pillars`, Contract 21, Contract 25).
- Cài `rapidfuzz`, `rank-bm25` vào `.venv` (đã có trong `pyproject.toml`).

### 6.3. Kết quả kiểm chứng
Xem §9.

**Không làm trong lượt này (cần người duyệt hoặc quyết định):**
- Sửa hook `boundary_guard`.
- Đổi chính sách GATE_4.
- Thêm xác thực cho `/gates/approve` và `/ward/reset`.
- Sinh lại `patients.db`.
- Đổi `pyproject.toml`.
- Sửa tài liệu.

---

## 7. Lộ trình refactor đề xuất

| Pha | Việc | Phát hiện | Ước lượng | Cần quyết định |
|---|---|---|---|---|
| **R0: Chặn rủi ro** (1 ngày) | Xác thực `/gates/approve` và `/ward/reset` bằng token · bảo vệ `gates.py` + `gates.yaml` trong hook · chốt mô hình GATE_4 và đồng bộ `gates.yaml` / `_required_signers` / `rbac.py` / thông báo UI | F2, F3, F5 | S | Trưởng nhóm + bác sĩ cố vấn (GATE_4), người phụ trách harness (hook) |
| **R1: Một nguồn sự thật cho dữ liệu** (2–3 ngày) | Một ETL JSON → SQLite, bỏ `_seed_from_json` và `data_json` · JSON Schema + validate seed trong CI · `WardService` đọc qua repository · commit hoặc build `icd10_who.json` · sửa `pyproject.toml` (thêm fastembed, bỏ 9 gói thừa, tách extra `ingest`) | D1, D2, D4, D5 | M | Chọn bảng chuẩn hóa hay JSON blob |
| **R2: Một stack vector** (2 ngày) | Một embedding/collection · gộp ingest dược vào `UnifiedQdrantStore` · đổi cờ `RAG_FAKE` · `scripts/build_vector_store.py` · enum `KnowledgeDomain` | D3, D6 | M | Chọn model embedding (MiniLM 384 hay BGE-M3 1024) |
| **R3: Một luồng trạng thái ca** (3–5 ngày) | Tách `nursing/ward/` thành `core/agents/ward/` · `GateService` dùng chung cho ward và workflow, gate state lưu vào Event Store · gom ánh xạ vai về `ClinicalRole` · chuyển phần chat/LLM của dược và điều dưỡng lên `core/agents/` · bootstrap tường minh, gộp registry | F6–F10 | L | Có giữ luồng Headless (B) cho demo hay không |
| **R4: Vệ sinh & tài liệu** (1–2 ngày) | Hợp nhất docs: lưu trữ bản v4.1 vào `docs/archive/`, cập nhật AGENTS.md, CLAUDE.md, RULEBOOK theo v5.0 · sinh số liệu (test, KG, endpoint) tự động bằng script thay vì ghi tay · mở rộng size budget (Contract 30) dần cho 21 file > 500 dòng · dọn `.bak` | F11, D7, §8 | S–M | — |

Mỗi pha nên đi kèm contract AST mới để chặn tái phát. Gợi ý:
- Cấm `clinical_domains` import `core.infrastructure.llm`.
- Cấm khởi tạo `QdrantClient(` ngoài `qdrant_store.py`.
- Cấm so khớp vai bằng chuỗi con.
- Bắt buộc mọi router ghi phải dùng `current_principal`.
- Kiểm tra `gates.yaml` khớp với `_required_signers`.

---

## 8. Phụ lục: tài liệu lệch code

### 8.1. File được docs nhắc tới nhưng không còn tồn tại

| File | Số tài liệu còn nhắc | Thay bằng |
|---|---|---|
| `core/contracts.py` | 8 | `core/domain/gates.py` |
| `core/clinical_domains/doctor/scoring.py` | 5 | `core/clinical_domains/scoring/doctor_formulas.py` |
| `core/clinical_domains/pharmacy/bhyt.py` | 4 | `pharmacy/rag/bhyt.py` |
| `core/clinical_domains/pharmacy/interactions.py`, `renal.py` | 2 | `pharmacy/safety_checkers/ddi_renal.py`, `pharmacy/rag/renal.py` |
| `config/nurse_routing.yaml` | 3 | `config/routing.yaml` |
| `core/infrastructure/events/bus.py` | 2 (có CLAUDE.md) | Đã bỏ |
| `core/infrastructure/safety/post_generation.py` | 2 | Gộp vào Verifier |
| `core/infrastructure/kg/context_assembler.py` | 1 | `doctor/verified_context.py` |
| `core/infrastructure/governance/release_state.py` | 1 | Không còn |

Đáng lo nhất là **AGENTS.md §4.3**, sổ tay cho AI agent khi thêm luật an toàn thuốc. Mục này hướng dẫn sửa `pharmacy/interactions.py` và `pharmacy/renal.py`, hai file không tồn tại. Hệ quả là agent có thể tạo file mới song song với `safety_checkers/` và làm vỡ nguyên tắc "Single-Source Safety Grid".

### 8.2. Mâu thuẫn chính giữa các bộ docs
- Vai Dược sĩ ở GATE_4: đồng ký (PRD v5.0) hay hậu kiểm bất đồng bộ (Blueprint). PRD_COLLAB §13 cũng đã ghi nhận điểm này.
- Vai Điều dưỡng ở GATE_4: ký (AGENTS.md, NURSE.md, CONTRACTS.md, `gates.yaml`) hay không ký (CLAUDE.md, code).
- Tên GATE_6 và người duyệt: "Đi buồng sáng – Điều dưỡng" (`gates.py`, `gates.yaml`) hay "Bác sĩ duyệt xuống thang IV-to-PO" (AGENTS.md §3.2).
- Lệnh pre-commit trong AGENTS.md dùng `export PATH="/opt/homebrew/bin…"` (macOS) và nhắc branch `research`. Repo thực tế làm việc trên `main`/`vi` trên Windows.
- PRD v5.0 dẫn link `file:///Users/mac/Project/CarePulse/...` (đường dẫn máy cá nhân).

---

## 9. Kết quả kiểm chứng sau khi sửa

Lệnh: `CAREPULSE_SKIP_WARMUP=1 .venv/Scripts/python.exe -m pytest -q` (chạy thẳng python của `.venv`, vì `uv run` đòi tải lại torch CUDA 1,9 GB và bị timeout mạng).

| Lần chạy | Kết quả | Test fail |
|---|---|---|
| Trước khi sửa | 692 passed, 5 failed | `test_core_strictly_four_pillars`, Contract 21, Contract 25 (rác `__pycache__`) · `test_unified_chat_3_roles_real_case_calls_composite_graph_rag` (bug F4) · `test_patients_db_clean_boundary_and_mar_care_notes` (D1) |
| Sau khi sửa | **697 passed, 1 failed** (698 test, gồm 1 test hồi quy mới) | Chỉ còn `test_patients_db_clean_boundary_and_mar_care_notes` |
| Nhánh `thanhan` (nền `origin/main` `73cb5af` + bản sửa F1) | **698 passed, 1 failed** (699 test) | Chỉ còn `test_patients_db_clean_boundary_and_mar_care_notes` (môi trường local, xem D1) |
| Kiểm chứng D1 | Sao lưu `patients.db` → chạy `seed_patients_db()` → test **pass** (111 vitals, 118 diagnoses, 123 orders, 10 MAR, 104 care notes) → **khôi phục DB về nguyên trạng** | — |

Chưa chạy `npm run build` vì lượt này không đụng tới `frontend/`.
