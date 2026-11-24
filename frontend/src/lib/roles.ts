// Hệ sinh thái Trợ lý Lâm sàng Đa tác nhân CarePulse (v4.1):
// 3 vai trò chuyên môn bình đẳng: Bác sĩ, Dược sĩ lâm sàng, Điều dưỡng.
export type RoleKey = 'doctor' | 'pharmacist' | 'nurse' | 'doctor_order' | 'doctor_drug'
export type Scope = 'general' | 'visit'

export type Example = { n: number; title: string; desc: string; example: string }
export type Role = {
  key: RoleKey; label: string; short: string; desc: string; hello: string; placeholder: string
  tools: { safety: boolean }; examples: Example[]
}

export const ROLES: Role[] = [
  {
    key: 'doctor', label: 'Bác sĩ · Kê y lệnh & Chẩn đoán', short: 'Bác sĩ',
    desc: 'Chẩn đoán phân biệt (DDx), CPOE y lệnh nháp, kháng sinh đồ WISCA, duyệt cổng Gate.',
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
    key: 'pharmacist', label: 'Dược sĩ lâm sàng · Thẩm định an toàn', short: 'Dược sĩ',
    desc: 'Thẩm định an toàn thuốc (DDI 320k cặp, chỉnh liều eGFR, chuỗi R1 dị ứng, tương kỵ IV, BHYT).',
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
    key: 'nurse', label: 'Điều dưỡng · Kế hoạch chăm sóc & 5 Đúng', short: 'Điều dưỡng',
    desc: 'Giám sát 5 Đúng, lịch tiêm truyền 24h (MAR), kế hoạch NANDA-I / NIC / NOC, quy trình kỹ thuật SOP.',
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

// Ánh xạ tương thích ngược cho các phiên hoặc khóa cũ
const ALIAS_MAP: Record<string, RoleKey> = {
  doctor_order: 'doctor',
  doctor_drug: 'pharmacist',
}

export const roleOf = (k: RoleKey | string): Role => {
  const resolvedKey = ALIAS_MAP[k] || k
  return ROLES.find((r) => r.key === resolvedKey) ?? ROLES[0]
}
