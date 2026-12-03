# CarePulse · Hướng dẫn cho Claude Code

Đọc **AGENTS.md** trước: 7 bất biến an toàn và các việc agent tuyệt đối không được làm. File này chỉ bổ sung cách làm việc.

## Hiện trạng Kiến trúc
Hệ thống CarePulse đã chuẩn hóa theo **4 Trụ cột Clean Architecture**:
- **Trụ cột 1 - Domain Layer (`core/domain/`)**: `encounter.py`, `events.py`, `gates.py`, `ports.py`.
- **Trụ cột 2 - Agent Orchestration (`core/agents/`)**: 7 Clinical Agents độc lập (`clinical/`), `orchestrator.py`, `blackboard.py`, `pipeline.py`.
- **Trụ cột 3 - Clinical Bounded Contexts (`core/clinical_domains/`)**:
  - `doctor/`: Clinical NLP NegEx, Scoring CURB-65, Hybrid Filter F0-F7.
  - `pharmacy/`: Deterministic Safety Grid (DDI, eGFR, Dị ứng chéo, BHYT).
  - `nursing/`: Care Plan KB NANDA-NIC-NOC, Order Checker 5 Đúng, Trợ lý điều dưỡng (`assistant/`).
- **Trụ cột 4 - Technical Infrastructure (`core/infrastructure/`)**:
  - `events/`: Event Store (Append-Only), Event Bus.
  - `fhir/`: FHIR Client, Validator & Mapper (HL7 FHIR R4).
  - `governance/`: PII Redactor (`core/infrastructure/governance/pii_redactor.py`).
  - `kg/`: Knowledge Graph Builder, Service & Drug Normalizer.
  - `llm/`: LLM Airlock Gateway.
  - `repositories/`: InMemoryEncounterRepository & SqliteEncounterRepository.
  - `safety/`: Pre/Post Execution Interceptors.

## Cấu trúc đường dẫn chính
| Đường dẫn | Nội dung |
|---|---|
| `core/clinical_domains/nursing/assistant/` | Agent chatbox điều dưỡng: nạp CP03, tra cứu, kế hoạch chăm sóc, phân loại, chốt chặn đầu ra |
| `core/clinical_domains/nursing/ward/` | Chức năng theo ca (PRD F2–F7) gọi từ chatbox khi gắn ngữ cảnh ca (`chat.py`): y lệnh nháp từ phác đồ, soát an toàn bằng luật, bác sĩ và dược sĩ duyệt (điều dưỡng không ký y lệnh), kế hoạch điều dưỡng, phiếu chăm sóc 09/BV-01 |
| `core/infrastructure/governance/pii_redactor.py` | Ẩn định danh Zero-PHI (máy chủ). `scrub()` dùng cho chatbox, `redact_clinical_text()` cho Gateway |
| `backend/app/presentation/api_v1/routers/` | Routers REST API bóc tách: `nurse_router.py`, `pharmacist_router.py`, `encounters_router.py`, `workflow_router.py`, `ward_router.py` |
| `backend/app/presentation/api_v1/routers/ward_router.py` | API `/api/v1/ward/*` (chức năng theo ca từ chatbox) |
| `frontend/` | Vite + React 19 + Tailwind + assistant-ui (Giao diện Hợp nhất: Bác sĩ, Dược sĩ, Điều dưỡng) |
| `frontend/src/pages/` | 2 trang: `PatientPicker` (chọn người bệnh / kiến thức chung) → `PatientWorkspace` (thanh trái: mục hồ sơ + phiên gần đây; giữa: trợ lý gắn ngữ cảnh ca, mục hồ sơ thay chỗ khung chat khi mở). Hiển thị câu trả lời theo `kind` ở `chat/renderers.tsx` |
| `voiceform/` | VoiceForm (bản chép từ AITC--VINMEC-V2T `6d47310`): ASR tiếng Việt → chuẩn hóa → trích 53 trường + 3 phiếu ngoại trú → gợi ý điều trị. Có `AGENT.md` riêng; chạy từ chính thư mục này |
| `frontend/src/voice/` | ClinLoop · khám ngoại trú bằng giọng nói: logic `VisitController` port nguyên từ VoiceForm (`lib/`), giao diện `components/`, cầu nối an toàn `safety.ts` (chỉ gửi giá trị bác sĩ đã duyệt) |
| `core/clinical_domains/pharmacy/knowledge_graph/` | Đồ thị tri thức dược sĩ (bản chép phần tri thức của trang Giám định y lệnh, vinmec-health-insurance-alert `f34ef98`): NetworkX dựng từ TT 20/2022, QĐ 5948, TT 26/2025, danh mục thuốc và HDSD; thư viện 29 hướng dẫn BYT (SQLite FTS5); hàm tra trả dữ kiện có nguồn (`retrieval.run`). Dữ liệu ở `data/pharmacist/kg/`, công cụ lọc OCR ở `scripts/pharmacy_kg/`. Xem `README.md` cùng thư mục |
| `core/agents/intake_review.py` + `routers/collab_router.py` | `POST /api/v1/collab/intake-review`: ApprovedIntakeBundle v1 → SafetyReview v1 qua lưới an toàn Làn 1 (chỉ soát gợi ý mục Thuốc; thiếu dữ liệu nền thì không chấm xanh) |
| `tests/` | 7 bộ kiểm thử chuyên biệt: `architecture/`, `domain/`, `agents/`, `clinical/`, `infrastructure/`, `presentation/`, `e2e/` |

## Lệnh vận hành
```bash
make api        # backend FastAPI cổng 8000
make fe-dev     # frontend http://localhost:5173 (proxy /api → 8000)
make test       # pytest (chạy toàn bộ 218 tests)
make hooks      # bật pre-commit quét bí mật + PHI (một lần mỗi máy)
make voice-setup  # một lần: venv riêng cho voiceform/ (Python 3.12)
make voice        # khối thu nhận giọng nói VoiceForm cổng 8090, không gọi OpenAI; Vite proxy /vf → 8090 (VITE_V2T_URL)
make voice-test   # pytest của voiceform/
python scripts/security/scan_repo.py   # quét toàn repo
```

## Harness (đã cài)
- `.claude/hooks/phi_guard.py`: chặn Write/Edit có SĐT, CCCD, mã người bệnh, ngày sinh, họ tên sau "bệnh nhân". Miễn trừ `tests/`.
- `.claude/hooks/boundary_guard.py`: chặn sửa `core/contracts.py`, `knowledge/{doctor,pharmacist,nurse,shared_standards}/`, chặn UPDATE/DELETE trên Event Store, chặn `git --no-verify`. **Không tắt hook để lách.**
- `.githooks/pre-commit` + `.github/workflows/ci.yml`: quét bí mật/PHI, pytest, build frontend, npm audit.

## Quy ước
- Trả lời và viết tài liệu bằng tiếng Việt; code, tên biến tiếng Anh. Windows console cp1252: script in tiếng Việt phải `reconfigure(encoding="utf-8")`.
- Mọi câu trả lời lâm sàng phải có nguồn (`source_id`); không có căn cứ → từ chối. Mã NANDA/ICD/LOINC chỉ lấy từ `knowledge/`.
- Không ghi câu hỏi gốc (chưa lọc) vào sự kiện, nhật ký, phản hồi. Event Store chỉ ghi thêm, payload chỉ chứa mã và số đếm.
- Frontend không lưu nội dung chat/kế hoạch vào localStorage/sessionStorage (chỉ lưu lựa chọn giao diện như ca đêm).
- Dữ liệu định danh bịa để kiểm thử bộ lọc chỉ đặt trong `tests/`.
- Đổi hành vi tra cứu/phân loại → chạy lại `pytest tests/clinical/nursing/test_nurse_assistant.py` (bộ câu hỏi chuẩn CP03).
