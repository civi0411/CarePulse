// Lối tắt chức năng theo vai khi đang làm việc trên một hồ sơ. Mỗi lối tắt chỉ là một câu gửi vào chat,
// đi qua cùng đường ống (ẩn định danh → phân loại → công cụ theo ca) như khi người dùng tự gõ.
import type { Example, RoleKey } from '../lib/roles'

const ACTIONS: Record<RoleKey, Example[]> = {
  doctor_order: [
    { n: 3, title: 'Soạn y lệnh nháp', desc: 'Từ phác đồ, mỗi dòng có lý do, nguồn, cảnh báo.', example: 'Soạn y lệnh nháp' },
    { n: 3, title: 'Soát an toàn thuốc', desc: 'Dị ứng, tương tác, chỉnh liều theo eGFR.', example: 'Soát an toàn thuốc' },
    { n: 1, title: 'Tóm tắt ca', desc: 'Sinh hiệu, xét nghiệm, CURB-65.', example: 'Tóm tắt ca' },
  ],
  doctor_drug: [
    { n: 3, title: 'Soát an toàn thuốc', desc: 'Luật cố định, không dùng mô hình ngôn ngữ.', example: 'Soát an toàn thuốc' },
    { n: 3, title: 'Kiểm định phiếu y lệnh', desc: 'Góp ý và xác nhận từng dòng.', example: 'Mở phiếu y lệnh' },
    { n: 1, title: 'Tóm tắt ca', desc: 'Chức năng thận, dị ứng, thuốc đang dùng.', example: 'Tóm tắt ca' },
  ],
  nurse: [
    { n: 3, title: 'Phiếu y lệnh', desc: 'Góp ý khả năng thực hiện, xác nhận.', example: 'Mở phiếu y lệnh' },
    { n: 2, title: 'Lập kế hoạch chăm sóc', desc: 'NANDA-I · NOC · NIC từ y lệnh chính thức.', example: 'Lập kế hoạch chăm sóc' },
    { n: 2, title: 'Ghi phiếu chăm sóc', desc: 'Nháp theo mẫu 09/BV-01.', example: 'Ghi phiếu chăm sóc' },
    { n: 1, title: 'Tóm tắt ca', desc: 'Sinh hiệu, xét nghiệm, thang điểm.', example: 'Tóm tắt ca' },
  ],
}
export const caseActions = (r: RoleKey) => ACTIONS[r]
export const CASE_PLACEHOLDER = 'Hỏi về ca này: soạn y lệnh, soát thuốc, kế hoạch, phiếu chăm sóc… hoặc tra quy trình'
