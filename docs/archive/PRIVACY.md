# Quy tắc bảo mật thông tin người bệnh (BẮT BUỘC)

**Chatbot không bao giờ được lưu thông tin người bệnh, và không lưu cả những thông tin có thể suy ngược ra người bệnh.**

## Thông tin định danh và thông tin có thể suy ngược (gọi chung là "định danh")
- Họ tên, ngày sinh, **tuổi**, địa chỉ, số điện thoại, email, CCCD/CMND, số thẻ BHYT
- **Mã người bệnh (PID)**, **mã visit**, mã hồ sơ, số nhập viện, số giường
- Ngày nhập viện, ra viện, ngày thực hiện cụ thể; tên bác sĩ, điều dưỡng điều trị
- Cân nặng, chiều cao chính xác; bất cứ tổ hợp nào đủ để chỉ ra một người

## Quy tắc cho chatbot
1. **Không lưu hội thoại.** Không ghi nội dung câu hỏi, câu trả lời, y lệnh người dùng dán vào database, file, nhật ký hay công cụ theo dõi lỗi. Phiên chỉ giữ trong bộ nhớ tiến trình và mất khi đóng phiên hoặc hết thời hạn ngắn (đề xuất 30 phút).
2. **Không có "memory" dài hạn** cho chatbot. Không lưu gì giữa các phiên.
3. **Che định danh trước khi gọi LLM** (`core/infrastructure/governance/pii_redactor.py` qua `LLMAirlockGateway`), kể cả khi người dùng lỡ nhập. Giá trị cần cho lâm sàng (tuổi, cân nặng để chỉnh liều) được chuyển thành khoảng hoặc giá trị làm tròn, không gửi giá trị chính xác.
4. **Không để định danh trên URL hoặc query string** (nhật ký truy cập máy chủ ghi URL). Endpoint chatbot dùng mã phiên ngẫu nhiên, KHÔNG dùng mã visit thật trong đường dẫn.
5. **Chính sách System of Intelligence (v4.1):** Trạng thái ca bệnh dựng tạm trong RAM và giải phóng sau phiên. Bản nháp chờ duyệt (`ai_proposals`) được tách biệt với sổ kiểm toán, có TTL ngắn (24h) và hỗ trợ xóa sạch tức thì (`purge_encounter_derived_data`) khi HIS hủy hồ sơ hoặc bệnh nhân rút đồng ý; sổ kiểm toán `ai_audit_events` chỉ lưu mã băm SHA-256 (Zero-PHI).
5. **Nhật ký chỉ ghi dữ liệu kỹ thuật**: thời điểm, độ dài, mã lỗi, tên bước, số token. Không ghi nội dung.
6. Bộ ca thử (`evals/`) và test chỉ dùng dữ liệu hư cấu, không lấy từ hội thoại thật.
7. Giao diện nhắc người dùng không nhập định danh (xem khung chat ở FE).

## Hiện thực hóa Kiến trúc v4.1 (Thin AI Store)
Quy tắc trên đã được hiện thực hóa trọn vẹn trong Kiến trúc v4.1:
- Toàn bộ trạng thái ca bệnh được đọc trực tiếp từ HIS/EMR vào RAM và giải phóng ngay sau khi hoàn tất phiên làm việc.
- Bảng `ai_proposals` chỉ lưu bản nháp tạm thời trong thời gian chờ Human Gate ký duyệt (TTL 24h, tự động xóa sạch khi quá hạn hoặc khi nhận yêu cầu `purge_encounter_derived_data`).
- Sổ kiểm toán `ai_audit_events` không lưu bất kỳ định danh nào của người bệnh, chỉ lưu chuỗi băm SHA-256 không thể suy ngược (`encounter_hash`, `proposal_hash`), bảo đảm tuân thủ Luật Khám bệnh, chữa bệnh 2023 và tiêu chuẩn HIPAA.
