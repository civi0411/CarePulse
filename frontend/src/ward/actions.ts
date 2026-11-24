// Lối tắt chức năng theo vai khi đang làm việc trên một hồ sơ. Mỗi lối tắt chỉ là một câu gửi vào chat,
// đi qua cùng đường ống (ẩn định danh → phân loại → công cụ theo ca) như khi người dùng tự gõ.
import type { Example, RoleKey } from '../lib/roles'

const ACTIONS: Record<string, Example[]> = {
  doctor: [
    { n: 3, title: 'Chẩn đoán & Phân tầng nguy cơ', desc: 'Đánh giá CURB-65/PSI, khoanh vùng DDx 8 bước.', example: 'Đánh giá chẩn đoán và phân tầng nguy cơ' },
    { n: 3, title: 'Soạn y lệnh & Kháng sinh đồ', desc: 'Từ phác đồ, độ bao phủ WISCA, cảnh báo an toàn.', example: 'Soạn y lệnh nháp' },
    { n: 3, title: 'Soát an toàn thuốc', desc: 'Dị ứng, tương tác, chỉnh liều theo eGFR.', example: 'Soát an toàn thuốc' },
    { n: 1, title: 'Tóm tắt ca', desc: 'Sinh hiệu, xét nghiệm, CURB-65, diễn tiến.', example: 'Tóm tắt ca' },
  ],
  pharmacist: [
    { n: 3, title: 'Thẩm định an toàn dược', desc: 'DDI 320k cặp, QĐ 5948, chỉnh liều eGFR, chuỗi R1.', example: 'Soát an toàn thuốc' },
    { n: 3, title: 'Thẩm định y lệnh (GATE_4)', desc: 'Góp ý chuyên môn và xác nhận y lệnh dùng thuốc.', example: 'Mở phiếu y lệnh' },
    { n: 1, title: 'Tóm tắt an toàn ca', desc: 'Chức năng thận, dị ứng chéo, thuốc đang dùng, BHYT.', example: 'Tóm tắt ca' },
  ],
  nurse: [
    { n: 3, title: 'Phiếu y lệnh & 5 Đúng', desc: 'Góp ý khả năng thực hiện, đường truyền, xác nhận.', example: 'Mở phiếu y lệnh' },
    { n: 2, title: 'Lập kế hoạch chăm sóc', desc: 'NANDA-I · NOC · NIC và lịch tiêm truyền 24h MAR.', example: 'Lập kế hoạch chăm sóc' },
    { n: 2, title: 'Ghi phiếu chăm sóc', desc: 'AI soạn nháp mẫu 09/BV-01 từ quy trình điều dưỡng chuẩn.', example: 'Ghi phiếu chăm sóc' },
    { n: 1, title: 'Tóm tắt ca', desc: 'Sinh hiệu, xét nghiệm, thang điểm Braden/Morse.', example: 'Tóm tắt ca' },
  ],
}
ACTIONS.doctor_order = ACTIONS.doctor
ACTIONS.doctor_drug = ACTIONS.pharmacist

export const caseActions = (r: RoleKey | string) => ACTIONS[r] || ACTIONS.nurse
export const CASE_PLACEHOLDER = 'Hỏi về ca này: chẩn đoán, soạn y lệnh, soát thuốc, kế hoạch, phiếu chăm sóc…'
