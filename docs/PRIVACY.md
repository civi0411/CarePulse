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
3. **Che định danh trước khi gọi LLM** (`app/shared/privacy/redact.py`), kể cả khi người dùng lỡ nhập. Giá trị cần cho lâm sàng (tuổi, cân nặng để chỉnh liều) được chuyển thành khoảng hoặc giá trị làm tròn, không gửi giá trị chính xác.
4. **Không để định danh trên URL hoặc query string** (nhật ký truy cập máy chủ ghi URL). Endpoint chatbot dùng mã phiên ngẫu nhiên, KHÔNG dùng mã visit thật trong đường dẫn.
5. **Nhật ký chỉ ghi dữ liệu kỹ thuật**: thời điểm, độ dài, mã lỗi, tên bước, số token. Không ghi nội dung.
6. Bộ ca thử (`evals/`) và test chỉ dùng dữ liệu hư cấu, không lấy từ hội thoại thật.
7. Giao diện nhắc người dùng không nhập định danh (xem khung chat ở FE).

## Còn mở, cần nhóm quyết định
- Quy tắc trên hiện áp dụng cho **chatbot**. Luồng tải tài liệu của bác sĩ (`extraction`, `orders`) vẫn cần lưu `VisitData` để ba vai duyệt cùng một y lệnh. Có mở rộng nguyên tắc "không lưu" sang luồng này không (ví dụ chỉ giữ trong bộ nhớ theo phiên duyệt rồi xóa)? Nếu có, thiết kế lưu trữ (`shared/storage`) và nhật ký gọi LLM phải đổi.
- Các endpoint của vai bác sĩ, dược sĩ, điều dưỡng đang có `{visit_id}` trên đường dẫn. Nên đổi sang mã ngẫu nhiên không suy ngược được, ánh xạ với mã visit thật chỉ ở phía bệnh viện hoặc Spring Boot.
