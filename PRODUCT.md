# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

React + Vite + TypeScript + Tailwind (người dùng chọn). Giai đoạn đầu là bản demo giao diện chạy hoàn toàn ở FE với dữ liệu giả định lưu trong file JSON; thư mục `BE` và `AI_service` hiện còn trống.

## Users

Nhân viên y tế khoa Nội, Vinmec Central Park, gồm ba vai:
- Bác sĩ: ra chỉ định và chịu trách nhiệm y lệnh.
- Dược sĩ: thẩm định y lệnh thuốc.
- Điều dưỡng: thực hiện y lệnh và lập kế hoạch chăm sóc.

Dùng hằng ngày trong ca làm, hay bị ngắt quãng. Họ không phải khách hàng. Người xem bản demo (điều dưỡng trưởng, dược sĩ khoa Nội, mentor, đội dự án) cần hiểu luồng hệ thống trước khi dùng thử.

## Product Purpose

Công cụ nội bộ bệnh viện: AI soạn nháp y lệnh từ dữ liệu bệnh nhân, phiếu xét nghiệm và chẩn đoán lâm sàng. Bác sĩ, dược sĩ, điều dưỡng cùng xem và xác nhận. Chỉ sau khi y lệnh được cả ba xác nhận, AI mới đề xuất danh sách đầu mục kế hoạch chăm sóc điều dưỡng cho điều dưỡng chọn. Mục tiêu là rút ngắn thời gian tra cứu và soạn thảo ở hai bước nối tiếp y lệnh (thẩm định thuốc và lập kế hoạch điều dưỡng), trong khi người làm chuyên môn vẫn là người quyết định cuối cùng.

## Positioning

AI gắn được từng đề xuất với nguồn căn cứ cụ thể (khuyến cáo, dữ liệu thuốc, thông tư BHYT, thư viện chẩn đoán và can thiệp điều dưỡng) và chạy trong phạm vi bảo mật của bệnh viện, thay cho chatbot bên ngoài mà nhân viên không được dùng với dữ liệu bệnh nhân.

## Operating Context

Luồng đã chốt:
1. Đầu vào: hồ sơ người bệnh, phiếu xét nghiệm, chẩn đoán lâm sàng, kho tri thức.
2. AI soạn bản nháp y lệnh, kèm cảnh báo và nguồn.
3. Bác sĩ, dược sĩ, điều dưỡng duyệt cùng lúc. Đủ ba xác nhận thì thành y lệnh chính thức. Chưa đồng ý thì sửa trên y lệnh, rồi xác nhận lại.
4. AI tạo danh sách đầu mục kế hoạch điều dưỡng từ y lệnh chính thức (chẩn đoán điều dưỡng, can thiệp, lịch thuốc). Điều dưỡng xem, tích chọn các đầu mục đưa vào kế hoạch, hoặc viết thêm đầu mục.
5. Điều dưỡng thực hiện ("5 đúng" khi dùng thuốc), ghi phiếu chăm sóc, đánh giá.

Quy trình hiện tại do nhóm CP04 quan sát tại khoa Nội: dược sĩ tra nhiều nguồn tách rời (thông tư kê đơn BHYT, IDSA, UpToDate, eviQ, dữ liệu thuốc trên phần mềm OH, Gemini Notebook); điều dưỡng tự soạn nhiều phiếu từ y lệnh và tình trạng người bệnh.

## Capabilities and Constraints

Nguồn tri thức dự kiến: thông tư BHYT, khuyến cáo IDSA, eviQ, UpToDate, dữ liệu thuốc trên OH; NANDA, NIC, NOC, Sổ tay Hướng dẫn Can thiệp Chăm sóc Điều dưỡng 1 và 2.

Ràng buộc:
- Bản demo chỉ dùng dữ liệu giả định, không dùng bệnh án thật. Mọi màn hình ghi rõ "Dữ liệu minh họa".
- Công cụ không can thiệp vào dữ liệu lõi của hệ thống bệnh viện.
- Quy định bảo mật không cho dùng chatbot bên ngoài với dữ liệu người bệnh, nên về sau AI phải chạy trong phạm vi bệnh viện.
- Quyền sử dụng UpToDate, eviQ và dữ liệu thuốc trên OH chưa được xác nhận; chỉ hiển thị tên tài liệu, mục và tóm tắt ngắn, không chép nguyên văn nội dung có bản quyền.

Quy tắc sửa và xác nhận (đã chọn, cần khoa Nội xác nhận lại): mỗi vai sửa phần của mình, vai khác chỉ góp ý.
- Bác sĩ sửa dòng y lệnh (thuốc, liều, đường dùng, cận lâm sàng, chế độ ăn).
- Dược sĩ ghi ý kiến thẩm định thuốc; điều dưỡng ghi ý kiến về giờ dùng, đường dùng, khả năng thực hiện.
- Khi bác sĩ sửa một dòng, xác nhận của dược sĩ và điều dưỡng trên dòng đó bị đặt lại.
- Mỗi lần dược sĩ hoặc điều dưỡng xác nhận góp ý, hệ thống lưu vào lịch sử góp ý. Họ được điều chỉnh góp ý không giới hạn số lần và mọi phiên bản đều xem lại được.

Việc chưa quyết:
- Khi dược sĩ hoặc điều dưỡng điều chỉnh góp ý, xác nhận của vai khác (nhất là bác sĩ) có bị đặt lại không.
- Kế hoạch điều dưỡng có cần bác sĩ xác nhận lại không, và có cần Điều dưỡng trưởng duyệt thêm không.

Mặc định tạm cho bản demo (chưa được khoa xác nhận): bác sĩ chỉ xem kế hoạch điều dưỡng và có thể góp ý, không có bước xác nhận bắt buộc. Đầu mục cần chỉ định y khoa (thuốc, truyền dịch, đổi chế độ ăn, xét nghiệm) không đi qua kế hoạch điều dưỡng mà chuyển thành đề nghị gửi bác sĩ qua luồng y lệnh.

Để sau: căn cứ pháp lý. Chưa trích điều khoản nào vào sản phẩm hay bản demo cho đến khi có bản gốc đã đối chiếu.

Thuật ngữ dùng trong giao diện: y lệnh, thẩm định y lệnh, chẩn đoán điều dưỡng, can thiệp điều dưỡng, phiếu chăm sóc, BHYT, ADR, tương tác thuốc, "5 đúng".

## Evidence on Hand

- Phiếu xin xác nhận bài toán nhóm CP04 (Vinmec AI Exploration Sprint, VinUni × Vinmec), có số đo quan sát: thẩm định y lệnh thuốc và lập kế hoạch điều dưỡng. Có chỗ số liệu của vấn đề 1 chưa thống nhất giữa các mục trong phiếu.
- Một bản mẫu nhỏ đã làm trước đó cho điều dưỡng dùng thử; bản này làm lại từ đầu, không kế thừa mã nguồn.
- Chưa có: hồ sơ bệnh án thật, lời xác nhận chính thức của khoa, số liệu hiệu quả của AI. Không được bịa các thứ này.

## Product Principles

1. AI soạn nháp, người làm chuyên môn quyết định.
2. Mỗi đề xuất của AI đều truy được nguồn căn cứ.
3. Y lệnh chốt trước, kế hoạch điều dưỡng sinh ra sau.
4. Phân biệt rõ ai làm gì: AI đề xuất, người đã sửa, đã xác nhận.
5. Mỗi vai sửa phần của mình, vai khác góp ý; sửa xong thì xác nhận liên quan bị đặt lại, và mọi lần góp ý đều lưu lịch sử.

## Accessibility & Inclusion

Trạng thái (nguy hiểm, chờ, đã xác nhận) không được chỉ dựa vào màu: luôn kèm chữ hoặc icon. Số liệu lâm sàng luôn có đơn vị và khoảng tham chiếu. Giao diện tiếng Việt.
