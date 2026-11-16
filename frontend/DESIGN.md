# DESIGN

Công cụ nội bộ bệnh viện, bản demo giao diện. Tài liệu cuộn dọc, mục lục bên trái, tiếng Việt.

## Nguyên tắc
- Nền trung tính (#f6f6f3), bề mặt trắng, viền 1px. Không gradient, không hình minh họa, không logo bệnh viện.
- Chữ: IBM Plex Sans (có bộ ký tự tiếng Việt), số dùng tabular-nums, mono chỉ cho mã ca.
- Màu chỉ mang nghĩa: AI đề xuất (xanh dương), người đã sửa (tím), đã xác nhận (xanh lá), chờ / cần theo dõi (cam), nguy hiểm (đỏ). Luôn kèm chữ và icon (lucide), không bao giờ chỉ dùng màu.
- Chỉ số luôn có đơn vị và khoảng tham chiếu.
- Mỗi dòng AI đề xuất có chip nguồn; bấm mở ngăn nguồn bên phải.
- Banner "Dữ liệu minh họa, không phải hồ sơ thật" cố định ở đầu mọi màn hình.

## Chuyển động
Chỉ chuyển động có chức năng: ngăn nguồn trượt vào 200 ms, nội dung tab mờ vào 150 ms, nút nhấn scale 0.98. Đường cong cubic-bezier(0.23, 1, 0.32, 1). Tắt khi người dùng chọn giảm chuyển động.

## Trạng thái
Dòng y lệnh: AI đề xuất, Bác sĩ đã sửa. Xác nhận từng vai: chờ, đã xác nhận. Đầu mục kế hoạch: AI đề xuất, Đã chọn, Điều dưỡng thêm, Cần chỉ định y khoa.
