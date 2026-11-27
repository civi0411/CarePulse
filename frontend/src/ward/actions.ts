// Lối tắt chức năng theo vai khi đang làm việc trên một hồ sơ. Mỗi lối tắt chỉ là một câu gửi vào chat,
// đi qua cùng đường ống (ẩn định danh → phân loại → công cụ theo ca) như khi người dùng tự gõ.
import type { Example, RoleKey } from '../lib/roles'

const ACTIONS: Record<string, Example[]> = {
  supervisor: [
    { n: 1, title: 'Tóm tắt toàn bộ ca', desc: 'Chẩn đoán, sinh hiệu, CLS, y lệnh và an toàn thuốc.', example: 'Tóm tắt ca' },
    { n: 1, title: 'Chẩn đoán & Phân tầng nguy cơ', desc: 'Đánh giá CURB-65/PSI và chẩn đoán phân biệt.', example: 'Đánh giá chẩn đoán và phân tầng nguy cơ' },
    { n: 3, title: 'Soát an toàn thuốc & eGFR', desc: 'DDI QĐ 5948, chỉnh liều eGFR, chuỗi R1, BHYT.', example: 'Soát an toàn thuốc' },
    { n: 2, title: 'Kế hoạch & Phiếu TT 32/2023', desc: 'NANDA-I · NIC · NOC và Mẫu 37/BV2 – 38/BV2.', example: 'Lập kế hoạch chăm sóc' },
  ],
  doctor: [
    { n: 3, title: 'Chẩn đoán & Phân tầng nguy cơ', desc: 'Đánh giá CURB-65/PSI, khoanh vùng DDx 8 bước.', example: 'Đánh giá chẩn đoán và phân tầng nguy cơ' },
    { n: 3, title: 'Soạn y lệnh & Kháng sinh đồ', desc: 'Từ phác đồ, độ bao phủ WISCA, cảnh báo an toàn.', example: 'Soạn y lệnh nháp' },
    { n: 3, title: 'Soát an toàn thuốc', desc: 'Dị ứng, tương tác, chỉnh liều theo eGFR.', example: 'Soát an toàn thuốc' },
    { n: 1, title: 'Tóm tắt ca', desc: 'Sinh hiệu, xét nghiệm, CURB-65, diễn tiến.', example: 'Tóm tắt ca' },
  ],
  pharmacist: [
    { n: 3, title: 'Thẩm định an toàn dược', desc: 'DDI 255/255 QĐ 5948, chỉnh liều eGFR, chuỗi R1, nhiễu XN.', example: 'Soát an toàn thuốc' },
    { n: 3, title: 'Thẩm định y lệnh & Ngoại lệ NĐ 131', desc: 'Rà soát tương tác, thận, BHYT Thông tư 37/2024.', example: 'Mở phiếu y lệnh' },
    { n: 1, title: 'Tóm tắt an toàn ca', desc: 'Chức năng thận, dị ứng chéo, thuốc đang dùng, BHYT.', example: 'Tóm tắt ca' },
  ],
  nurse: [
    { n: 3, title: 'Thực hiện y lệnh & 5 Đúng', desc: 'Xem lịch MAR 24h, cảnh báo Y-Site, ghi giờ thực hiện.', example: 'Mở phiếu y lệnh' },
    { n: 2, title: 'Lập kế hoạch chăm sóc', desc: 'NANDA-I · NOC · NIC và quy trình kỹ thuật CP03.', example: 'Lập kế hoạch chăm sóc' },
    { n: 2, title: 'Phiếu theo dõi TT 32/2023', desc: 'Soạn nháp Mẫu 37/BV2 – 38/BV2 từ hồ sơ và MAR.', example: 'Ghi phiếu chăm sóc' },
    { n: 1, title: 'Tóm tắt ca', desc: 'Sinh hiệu, xét nghiệm, thang điểm Braden/Morse.', example: 'Tóm tắt ca' },
  ],
}
ACTIONS.doctor_order = ACTIONS.doctor
ACTIONS.doctor_drug = ACTIONS.pharmacist

export const caseActions = (r: RoleKey | string) => ACTIONS[r] || ACTIONS.nurse
export const CASE_PLACEHOLDER = 'Hỏi về ca này: chẩn đoán, soạn y lệnh, soát thuốc, kế hoạch, phiếu chăm sóc…'
