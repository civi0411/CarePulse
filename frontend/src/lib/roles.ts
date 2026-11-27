// Hệ sinh thái Trợ lý Lâm sàng Đa tác nhân CarePulse (v4.1):
// Chế độ mặc định là Xem chung / Giám sát (1 nội dung chung hiển thị thống nhất, không phân mảnh rối mắt).
export type RoleKey = 'supervisor' | 'doctor_order' | 'doctor_drug' | 'nurse'
export type Scope = 'general' | 'visit'

export type Example = { n: number; title: string; desc: string; example: string }
export type Role = {
  key: RoleKey; label: string; short: string; desc: string; hello: string; placeholder: string
  tools: { safety: boolean }; examples: Example[]
}

export const ROLES: Role[] = [
  {
    key: 'supervisor', label: 'Xem chung · Giám sát & Điều phối', short: 'Giám sát',
    desc: 'Một màn hình chung thống nhất toàn bộ lâm sàng, y lệnh, thẩm định dược, điều dưỡng và Trợ lý AI.',
    hello: 'hôm nay cần xem hồ sơ ca bệnh hay hỏi Trợ lý AI điều gì?',
    placeholder: 'Hỏi chẩn đoán, tương tác thuốc, eGFR, quy trình điều dưỡng hoặc dán y lệnh (không ghi tên, mã NB)…',
    tools: { safety: true },
    examples: [
      { n: 1, title: 'Đánh giá & Chẩn đoán phân biệt', desc: 'CURB-65/PSI và chẩn đoán phân biệt', example: 'Đánh giá nguy cơ và chẩn đoán phân biệt cho bệnh nhân nam 68 tuổi viêm phổi' },
      { n: 3, title: 'Kiểm tra DDI & Chỉnh liều eGFR', desc: 'Tra bảng QĐ 5948, DDInter, QĐ 2147, BHYT TT 37/2024', example: 'eGFR 48 có cần chỉnh liều levofloxacin không?' },
      { n: 2, title: 'Kế hoạch & Quy trình Điều dưỡng', desc: 'NANDA-I · NIC · NOC và chuẩn thao tác CP03', example: 'Lập kế hoạch chăm sóc: nữ 70 tuổi, COPD đợt cấp, ho khạc đờm nhiều, khó thở, SpO2 89, lo lắng' },
    ],
  },
  {
    key: 'doctor_order', label: 'Bác sĩ điều trị', short: 'Bác sĩ',
    desc: 'Chẩn đoán 4 thành phần, phác đồ WISCA, ký duyệt y lệnh & cổng kiểm soát.',
    hello: 'cần hội đồng chẩn đoán hay y lệnh cho ca bệnh nào?',
    placeholder: 'Hỏi chẩn đoán, kháng sinh đồ WISCA, phác đồ điều trị (không ghi tên, mã người bệnh)…',
    tools: { safety: true },
    examples: [
      { n: 1, title: 'Chẩn đoán phân biệt & Phân tầng', desc: 'Đánh giá CURB-65/PSI và khoanh vùng bệnh', example: 'Đánh giá nguy cơ và chẩn đoán phân biệt cho bệnh nhân nam 68 tuổi viêm phổi' },
      { n: 1, title: 'Kháng sinh đồ & Xuống thang', desc: 'Độ bao phủ WISCA và tiêu chuẩn IV-to-PO', example: 'Ceftriaxone có đạt độ bao phủ kháng sinh đồ theo dịch tễ khoa không?' },
      { n: 1, title: 'Căn cứ chọn phác đồ', desc: 'Theo hướng dẫn Bộ Y tế và IDSA', example: 'Vì sao chọn ceftriaxone và azithromycin cho viêm phổi cộng đồng nội trú?' },
    ],
  },
  {
    key: 'doctor_drug', label: 'Dược sĩ lâm sàng', short: 'Dược sĩ',
    desc: 'Thẩm định an toàn thuốc (255/255 QĐ 5948, eGFR/CrCl, chuỗi R1, tương kỵ IV, BHYT TT 37/2024).',
    hello: 'cần thẩm định an toàn thuốc hay tương tác nào?',
    placeholder: 'Hỏi tương tác DDI, chỉnh liều eGFR, BHYT. Dán y lệnh: Shift+Enter xuống dòng, dòng cuối là câu hỏi…',
    tools: { safety: true },
    examples: [
      { n: 3, title: 'Tương tác thuốc (DDI)', desc: 'Cơ chế và mức độ (QĐ 5948 / DDInter)', example: 'Azithromycin tương tác với warfarin thế nào?' },
      { n: 3, title: 'Chỉnh liều theo thận (eGFR)', desc: 'Ngưỡng eGFR theo QĐ 2147/QĐ-BYT', example: 'eGFR 48 có cần chỉnh liều levofloxacin không?' },
      { n: 3, title: 'Dị ứng chéo & Tương kỵ IV', desc: 'Chuỗi nhánh R1 cephalosporin và Y-site', example: 'Dị ứng Cefuroxime có dùng được Ceftriaxone không?' },
    ],
  },
  {
    key: 'nurse', label: 'Điều dưỡng', short: 'Điều dưỡng',
    desc: 'MAR 24h, kiểm tra 5 Đúng, sinh hiệu/Foley, NANDA-I/NIC/NOC và Mẫu 37/BV2–38/BV2 (TT 32/2023).',
    hello: 'hôm nay cần tra cứu quy trình hay kế hoạch chăm sóc?',
    placeholder: 'Hỏi quy trình SOP, kế hoạch chăm sóc hoặc mô tả tình trạng người bệnh (không ghi tên, mã)…',
    tools: { safety: false },
    examples: [
      { n: 1, title: 'Kế hoạch chăm sóc NANDA/NIC', desc: 'Gợi ý can thiệp và theo dõi chuyên biệt', example: 'Lập kế hoạch chăm sóc: nữ 70 tuổi, COPD đợt cấp, ho khạc đờm nhiều, khó thở, SpO2 89, lo lắng' },
      { n: 1, title: 'Lịch tiêm truyền & Giám sát 5 Đúng', desc: 'Tốc độ truyền, thời điểm và phản ứng', example: 'Quy trình truyền Ceftriaxone 1g tĩnh mạch và theo dõi sốc phản vệ' },
      { n: 1, title: 'Tra cứu quy trình kỹ thuật SOP', desc: 'Chuẩn thao tác điều dưỡng', example: 'Thứ tự mặc đồ phòng hộ khi vào buồng cách ly không khí là gì?' },
    ],
  },
]

export const roleOf = (k: RoleKey | string): Role => ROLES.find((r) => r.key === k) ?? ROLES[0]
