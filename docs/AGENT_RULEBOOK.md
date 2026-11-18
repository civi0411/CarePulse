# AGENT_RULEBOOK.md — SỔ TAY QUY TẮC PHÁT TRIỂN AGENT & KIẾN TRÚC SẠCH

> **Áp dụng cho:** Tất cả Kỹ sư phần mềm, AI Agents, Prompt Engineers và AI Vibe Devs tham gia phát triển dự án **CarePulse**.  
> **Mục tiêu:** Giữ vững kiến trúc sạch (Clean Architecture / Hexagonal Ports & Adapters), hướng đối tượng chuẩn (OOP), an toàn dữ liệu y tế (HIPAA / Luật Khám chữa bệnh) và zero regression.

---

## 1. MƯỜI QUY TẮC BẤT BIẾN KHI VIẾT CODE AGENT (THE 10 HARD RULES)

1. **Tuân thủ Thin Agent ABC:** Mọi Agent nghiệp vụ lâm sàng bắt buộc kế thừa từ `ClinicalAgent` hoặc `BaseClinicalAgent` (`core.agents.base`). Tuyệt đối không tự viết các hàm tiền kiểm/hậu kiểm ad-hoc bên trong Agent — hãy dùng `AgentPipeline` và `AgentInterceptor`.
2. **Giao tiếp qua Encounter Blackboard:** Các Agent trong cùng một đợt khám/điều trị chia sẻ dữ liệu qua `EncounterBlackboard` (`core.agents.blackboard`). Không truyền dict vô định hình hay phụ thuộc vào side-effects ngầm.
3. **Deterministic Safety Grid là Tối thượng (Bất biến 1):** LLM không bao giờ được phép ghi đè cảnh báo cấp độ `CRITICAL` hay `HARD BLOCK` từ `DeterministicSafetyGrid` (`core.safety.deterministic_grid`).
4. **Không bao giờ Tự động Phê duyệt (Zero Auto-Approve - Bất biến 2):** Mọi y lệnh thuốc, chẩn đoán, lịch tiêm hay xuất viện bắt buộc phải đi qua Human Gate (`GATE_3`, `GATE_4`, `GATE_6`, `GATE_5`) với chữ ký xác nhận của nhân viên y tế có thẩm quyền.
5. **Truy xuất Nguồn gốc 100% (Strict Provenance - Bất biến 3):** Mọi khuyến cáo điều trị của AI phải đính kèm `source_id` trỏ thẳng tới guideline chính thống trong `knowledge/`. Không có source $\rightarrow$ Không hiển thị.
6. **Zero PHI/PII qua Airlock Gateway (Bất biến 4):** Mọi lệnh gọi tới LLM API bên ngoài bắt buộc phải đi qua `core.llm.gateway.llm_gateway`. Airlock sẽ tự động khử định danh (tên, SĐT, CCCD, ngày sinh) qua `pii_redactor` trước khi rời khỏi ranh giới hệ thống.
7. **Event Store Bất biến (Append-Only - Bất biến 5):** Mọi Domain Event, quyết định lâm sàng và audit log được ghi nhận bất biến vào cơ sở dữ liệu Event Sourcing. Tuyệt đối cấm thao tác `UPDATE` hoặc `DELETE`.
8. **Phân định Ranh giới Quyền hạn Điều dưỡng (Bất biến 6):** Phân định rạch ròi giữa quyền tự chủ của điều dưỡng (`AUTONOMOUS` - đo sinh hiệu, hướng dẫn tập thở) và các can thiệp bắt buộc có y lệnh bác sĩ (`ORDER_REQUIRED` - tiêm truyền tĩnh mạch, dùng thuốc).
9. **Safe Mode Fallback (Bất biến 7):** Khi thiếu dữ liệu xét nghiệm, mất kết nối hoặc độ tin cậy thấp $\rightarrow$ Chuyển trạng thái sang `degraded` hoặc `blocked`, chuyển giao quyền quyết định hoàn toàn cho nhân viên y tế.
10. **Không phụ thuộc ngược (One-Way Dependency Rule):**
    * `core/` KHÔNG BAO GIỜ import từ `backend/app/presentation/`.
    * `core/` KHÔNG BAO GIỜ import từ `scripts/`.
    * `knowledge/` là tri thức y khoa chỉ đọc (Read-only), Human Curate Only.

---

## 2. BẢNG TRA CỨU "CODE GOES WHERE" (ĐẶT MÃ Ở ĐÂU?)

| Khi bạn muốn... | Đặt code ở đâu? | File / Thư mục chuẩn |
|---|---|---|
| Định nghĩa thực thể nghiệp vụ (Bệnh nhân, Sinh hiệu, Xét nghiệm, Y lệnh) | **Domain Layer** | `core/domain/encounter.py` |
| Định nghĩa cổng giao tiếp lưu trữ hoặc dịch vụ bên ngoài (Port) | **Domain Ports** | `core/domain/ports.py` |
| Thêm hoặc cập nhật Agent lâm sàng (Bác sĩ, Dược sĩ, Điều dưỡng) | **Agent Implementations** | `core/agents/implementations.py` hoặc `core/agents/wrappers.py` |
| Bổ sung luật tiền kiểm/hậu kiểm an toàn (Sanitization, Provenance, Safety) | **Pipeline Interceptors** | `core/agents/pipeline.py` |
| Thêm hoặc chỉnh sửa bảng an toàn thuốc (DDI, chỉnh liều thận, dị ứng chéo) | **Safety Grid** | `core/safety/deterministic_grid.py` |
| Thêm tri thức y khoa được chuyên gia y tế thẩm định | **Knowledge Base** | `knowledge/doctor/`, `knowledge/pharmacist/`, `knowledge/nurse/` |
| Xây dựng và trích xuất Knowledge Graph | **KG Builder & Service** | `core/kg/builder.py`, `core/kg/service.py` |
| Mô phỏng EMR/HIS phục vụ demo & pitching (Sandbox) | **Infrastructure Adapter** | `core/infrastructure/in_memory_encounter_repo.py` |
| Thêm Endpoint REST API mới cho Frontend | **Presentation Layer** | `backend/app/presentation/api_v1/` hoặc `backend/app/presentation/main.py` |
| Ghi sự kiện Domain Event / Audit Trail | **Event Store** | `core/events/store.py`, `core/events/schema.py` |

---

## 3. CHECKLIST 6 BƯỚC TRƯỚC KHI TẠO COMMIT (PRE-COMMIT CHECKLIST)

Trước khi commit bất kỳ thay đổi nào vào repo CarePulse, bạn bắt buộc phải kiểm tra 6 bước sau:

- [ ] **Bước 1: Không có PHI/PII hardcode:** Không có tên người thật, CCCD, SĐT thật trong code hoặc tests (chỉ dùng dữ liệu giả lập được khai báo rõ).
- [ ] **Bước 2: Không sửa `core/contracts.py`:** Không tự ý thay đổi các Human Gates (`GATE_3`, `GATE_4`, `GATE_6`, `GATE_5`).
- [ ] **Bước 3: Không phá vỡ luồng Dependency:** Kiểm tra file của bạn không import từ tầng cao hơn (Presentation / Scripts) vào tầng thấp hơn (Core / Domain).
- [ ] **Bước 4: Strict Provenance:** Bất kỳ Agent nào sinh dữ liệu đều phải kèm `source_id` hợp lệ.
- [ ] **Bước 5: Chạy Test Suite thành công:** `export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH" && uv run pytest` phải vượt qua 100% tests.
- [ ] **Bước 6: Build Frontend thành công:** `cd frontend && npm run build` phải build sạch không lỗi TypeScript.

---

## 4. TUYỆT ĐỐI KHÔNG TỰ ĐỘNG GIT PUSH
Mọi thao tác commit phải được giữ ở local repository (`origin/vi` hoặc local tracking branch). **Chỉ thực hiện `git push` khi người dùng (USER) trực tiếp ra lệnh rõ ràng.**

