# CarePulse Hospital Pharmacy & Medication Management Database

Thư mục này quản lý toàn bộ cơ sở dữ liệu Dược viện, Danh mục Biệt dược, Tồn kho khả dụng và Quy định chi trả BHYT (Thông tư 20/2022/TT-BYT).

## Cấu trúc dữ liệu:
- `formulary_schema.sql`: Định nghĩa cấu trúc DDL cho danh mục biệt dược, hoạt chất ATC, cảnh báo LASA / High-Alert và BHYT.
- `lookup/`: (Dẫn xuất từ `data/pharmacist/lookup/`) chứa các cơ sở dữ liệu tra cứu lớn:
  - `ddinter.sqlite`: Cơ sở dữ liệu tương tác thuốc mở rộng.
  - `bhyt_tt20_2022.json`: Danh mục thanh toán BHYT Thông tư 20/2022/TT-BYT.
  - `qd5948_ccd.json`: 633 cặp chống chỉ định theo Quyết định 5948/QĐ-BYT.
  - `renal_dosing.json`: Bảng tra cứu ngưỡng chỉnh liều suy thận theo eGFR.

