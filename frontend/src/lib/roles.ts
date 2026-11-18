// Vai dùng P0 theo PRD CP04 mục 3: bác sĩ (viết y lệnh, kiểm định thuốc) và điều dưỡng. Không có vai dược sĩ.
export type RoleKey = 'doctor_order' | 'doctor_drug' | 'nurse'
export type Scope = 'general' | 'visit'

export type Example = { n: number; title: string; desc: string; example: string }
export type Role = {
  key: RoleKey; label: string; short: string; desc: string; hello: string; placeholder: string
  tools: { safety: boolean }; examples: Example[]
}

export const ROLES: Role[] = [
  {
    key: 'nurse', label: 'Điều dưỡng', short: 'Điều dưỡng',
    desc: 'Tra quy trình, gợi ý đầu mục kế hoạch chăm sóc NANDA-I · NOC · NIC.',
    hello: 'hôm nay cần tra gì?',
    placeholder: 'Hỏi quy trình, hoặc mô tả tình trạng người bệnh (không ghi tên, mã)…',
    tools: { safety: false },
    examples: [
      { n: 1, title: 'Tra cứu quy trình', desc: 'Trả lời kèm nguồn từng ý.', example: 'Thứ tự mặc đồ phòng hộ khi vào buồng cách ly không khí là gì?' },
      { n: 2, title: 'Kế hoạch chăm sóc', desc: 'Nhận gợi ý đầu mục, điều dưỡng tự chọn.', example: 'Lập kế hoạch chăm sóc: nữ 70 tuổi, COPD đợt cấp, ho khạc đờm nhiều, khó thở, SpO2 89, lo lắng' },
      { n: 1, title: 'Theo dõi sau dùng thuốc', desc: 'Cần theo dõi gì, bao lâu.', example: 'Rửa tay bao lâu là đủ?' },
    ],
  },
  {
    key: 'doctor_order', label: 'Bác sĩ · viết y lệnh', short: 'BS · y lệnh',
    desc: 'Hỏi căn cứ khuyến cáo, lý do chọn thuốc, kháng sinh, kèm nguồn.',
    hello: 'cần căn cứ cho y lệnh nào?',
    placeholder: 'Hỏi căn cứ khuyến cáo, lý do chọn thuốc (không ghi tên, mã người bệnh)…',
    tools: { safety: false },
    examples: [
      { n: 1, title: 'Căn cứ chọn kháng sinh', desc: 'Khuyến cáo nào, mục nào.', example: 'Vì sao chọn ceftriaxone và azithromycin cho viêm phổi cộng đồng nội trú?' },
      { n: 1, title: 'Liều, chống chỉ định', desc: 'Theo nhãn thuốc và hướng dẫn.', example: 'Liều ceftriaxone cho viêm phổi cộng đồng nội trú là bao nhiêu?' },
    ],
  },
  {
    key: 'doctor_drug', label: 'Bác sĩ · kiểm định thuốc', short: 'BS · kiểm định',
    desc: 'Soát dị ứng, tương tác, chỉnh liều theo eGFR bằng luật cố định; hỏi thêm có nguồn.',
    hello: 'cần soát thuốc nào?',
    placeholder: 'Hỏi tương tác, chỉnh liều, BHYT. Dán y lệnh: Shift+Enter xuống dòng, dòng cuối là câu hỏi…',
    tools: { safety: true },
    examples: [
      { n: 3, title: 'Tương tác thuốc', desc: 'Cơ chế, cách xử trí.', example: 'Azithromycin tương tác với warfarin thế nào?' },
      { n: 3, title: 'Chỉnh liều theo thận', desc: 'Ngưỡng eGFR, liều khuyến cáo.', example: 'eGFR 48 có cần chỉnh liều levofloxacin không?' },
    ],
  },
]

export const roleOf = (k: RoleKey) => ROLES.find((r) => r.key === k) ?? ROLES[0]
