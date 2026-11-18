// 3 chương module (màu theo data-mod). Module 3 tắt: bấm chỉ để xem trạng thái.
export const EXAMPLES = [
  { n: 1, title: 'Tra cứu quy trình', desc: 'Hỏi về quy trình, quy định. Trả lời kèm nguồn từng ý.', go: 'Thử ví dụ',
    example: 'Thứ tự mặc đồ phòng hộ khi vào buồng cách ly không khí là gì?' },
  { n: 2, title: 'Kế hoạch chăm sóc', desc: 'Mô tả tình trạng người bệnh, nhận gợi ý NANDA-I · NOC · NIC.', go: 'Thử ví dụ',
    example: 'Lập kế hoạch chăm sóc: nữ 70 tuổi, COPD đợt cấp, ho khạc đờm nhiều, khó thở, SpO2 89, lo lắng' },
  { n: 3, title: 'Kiểm tra y lệnh', desc: 'Chờ Khoa Dược duyệt bộ tiêu chí. Chưa hoạt động.', go: 'Xem trạng thái',
    example: 'Kiểm tra y lệnh: Paracetamol 1 g uống mỗi 4 giờ' },
]
export const PRIMARY = EXAMPLES.filter((e) => e.n !== 3)
