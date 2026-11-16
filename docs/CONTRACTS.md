# Hợp đồng giữa các vai

Schema nằm ở `app/shared/schemas/`. Bảng này nói ai tạo, ai đọc.

| Schema | Người tạo | Người đọc | Ghi chú |
|---|---|---|---|
| `VisitData` | Bác sĩ (extraction) | Bác sĩ, dược sĩ, điều dưỡng | Mỗi giá trị có `origin` về tài liệu gốc |
| `DraftOrders` / `OrderLine` | Bác sĩ (orders) | Cả ba vai | `source_ids` bắt buộc; `verify_with` do dược sĩ gắn |
| `PharmacistReview` | Dược sĩ | Bác sĩ | Gửi góp ý = xác nhận dòng; mỗi lần gửi một phiên bản |
| `NurseFeedback` | Điều dưỡng | Bác sĩ | Như trên |
| `FinalOrders` | Bác sĩ (finalize) | Điều dưỡng | Chỉ khi mọi dòng đủ ba xác nhận |
| `CarePlanProposal` / `CarePlan` | Điều dưỡng (care_plan) | Bác sĩ (chỉ xem, góp ý) | Không chứa chỉ định y khoa |
| `MedicalOrderRequest` | Điều dưỡng | Bác sĩ | Đầu mục cần chỉ định y khoa |
| `CareRecord` | Điều dưỡng | Bác sĩ | Phạm vi AI hỗ trợ chưa chốt |

## Hàm công khai giữa các vai (chỉ gọi qua các hàm này)
| Hàm | Thuộc | Ai gọi |
|---|---|---|
| `check_safety(visit, line) -> list[Warning]` | Dược sĩ (`safety_rules`) | Pipeline y lệnh của bác sĩ |
| `suggest_verification(line) -> list[VerifyWith]` | Dược sĩ (`verify_with`) | Pipeline y lệnh của bác sĩ |
| `retrieve(query, role, top_k)`, `verify_sources(ids)` | Nền tảng (`shared/rag`) | Cả ba vai |
| `generate(system, prompt, schema)` | Nền tảng (`shared/llm`) | Cả ba vai |

## Quy tắc phối hợp đã chốt
- Chỉ bác sĩ sửa dòng y lệnh; dược sĩ và điều dưỡng chỉ góp ý.
- Bác sĩ sửa một dòng: xác nhận của dược sĩ và điều dưỡng trên dòng đó bị đặt lại; xác nhận của bác sĩ giữ nguyên. Dòng gắn nhãn "Bác sĩ đã sửa" kèm lý do.
- Dược sĩ và điều dưỡng gửi góp ý thì đồng thời xác nhận; mỗi lần gửi một phiên bản, lưu lịch sử.
- Đầu mục cần chỉ định y khoa không vào kế hoạch điều dưỡng.
- Sau khi chốt mà có dòng bị sửa: y lệnh không còn đủ ba xác nhận, giai đoạn 2 khóa lại.
- Luồng ba xác nhận hiện nằm ở FE (`FE/src/lib/review.ts`); AI service không giữ nghiệp vụ này.

## Còn mở (chờ khoa Nội)
- Dược sĩ hoặc điều dưỡng sửa góp ý thì xác nhận của vai khác có bị đặt lại không.
- Kế hoạch điều dưỡng có cần điều dưỡng trưởng hoặc bác sĩ xác nhận không.
- AI hỗ trợ phiếu chăm sóc đến đâu.

## Bảo mật
Mọi vai tuân thủ `docs/PRIVACY.md`. Hàm `redact(text)` của nền tảng (`shared/privacy`) gọi trước khi đưa văn bản người dùng tới LLM.
