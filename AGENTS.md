# AGENTS.md — BẤT BIẾN AN TOÀN & QUY TẮC BẮT BUỘC CHO AGENTS

> [!CAUTION]
> Tệp này thiết lập 7 Bất biến An toàn và Ranh giới hoạt động sống còn cho mọi AI Agent hoạt động trong codebase **CarePulse**. Vi phạm bất kỳ điều nào dưới đây sẽ bị hệ thống kiểm soát CI/CD chặn ngay lập tức.

---

## 1. BẢY BẤT BIẾN AN TOÀN (THE 7 HARD INVARIANTS)

1. **Ràng buộc cứng từ Knowledge Graph & Safety Grid là Tối thượng:** 
   LLM không bao giờ có quyền bỏ qua, giảm nhẹ hoặc ghi đè một cảnh báo vi phạm cấp độ `CRITICAL` hay `HARD BLOCK` từ Knowledge Graph và Rule Engine.
2. **Không bao giờ Tự động Phê duyệt (Zero Auto-Approve):** 
   Mọi y lệnh thuốc, chẩn đoán hay kế hoạch chăm sóc bắt buộc phải qua Human Gate (`GATE_3`, `GATE_4`, `GATE_6`, `GATE_5`) với chữ ký xác nhận của nhân viên y tế có thẩm quyền.
3. **Truy xuất Nguồn gốc 100% (Strict Provenance Traceability):** 
   Mọi khuyến cáo điều trị của AI phải đính kèm `source_id` trỏ thẳng tới guideline chính thống trong `knowledge/`. Không có source $\rightarrow$ Không hiển thị.
4. **Không để lộ Dữ liệu Định danh (Zero PHI/PII to External APIs):** 
   Mọi thông tin nhạy cảm của bệnh nhân (Tên, CCCD, SĐT, Địa chỉ) phải được `pii_redactor.py` khử định danh trước khi đóng gói context vào LLM.
5. **Event Store Bất biến (Append-Only Enforcement):** 
   Mọi Domain Event, quyết định lâm sàng và audit log được ghi nhận bất biến vào cơ sở dữ liệu Event Sourcing. Tuyệt đối cấm thao tác `UPDATE` hoặc `DELETE`.
6. **Bảo tồn Phân định Thẩm quyền (Authority Boundary):** 
   Phân định rạch ròi giữa quyền tự chủ của điều dưỡng (`AUTONOMOUS`) và các can thiệp bắt buộc có y lệnh bác sĩ (`ORDER_REQUIRED`). AI không được tự ý xóa ranh giới này.
7. **Safe Mode Fallback:** 
   Khi AI gặp lỗi, mất kết nối, độ tin cậy thấp hoặc thiếu dữ liệu xét nghiệm $\rightarrow$ Chuyển sang trạng thái `degraded` hoặc `blocked`, chuyển giao quyền quyết định hoàn toàn cho Bác sĩ.

---

## 2. NHỮNG GÌ AI AGENT TUYỆT ĐỐI KHÔNG ĐƯỢC LÀM (AGENT BOUNDARIES)

| Hành động BỊ CẤM | Lý do an toàn & pháp lý | Thẩm quyền giải quyết |
|---|---|---|
| **Sửa `core/contracts.py` sau Day 2** | Gây lệch chuẩn dữ liệu và schema giữa 3 bên | **Human Only** |
| **Tự sinh mã LOINC / ICD-10 / SNOMED / ATC mới** | Tránh hallucination mã danh mục y tế | **Chỉ dùng từ `knowledge/shared_standards/`** |
| **Sửa đổi tài liệu lâm sàng trong `knowledge/` (`doctor/`, `pharmacist/`, `nurse/`)** | Tri thức y khoa phải do chuyên gia y tế thẩm định | **Human Curate Only** |
| **Bỏ qua hàm `require_approval()` tại các Human Gates** | Vi phạm an toàn bệnh viện | **Không ai được phép** |
| **Gửi PHI/PII lên LLM API bên ngoài** | Vi phạm Luật Khám chữa bệnh & HIPAA | **Không ai được phép** |
| **Ghi đè `SafetyResult.status == "blocked"`** | Chặn tương tác thuốc chết người | **Không ai được phép** |
| **Xóa hoặc cập nhật bản ghi trong Event Store** | Phục vụ kiểm thảo tử vong & thanh tra y tế | **Bất biến vĩnh viễn** |

