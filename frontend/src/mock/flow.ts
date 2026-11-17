import type { FlowStage } from '../types'

export const flowStages: FlowStage[] = [
  {
    id: 1,
    label: 'Đầu vào',
    actor: 'data',
    input: 'Hồ sơ người bệnh, phiếu xét nghiệm, chẩn đoán lâm sàng; kho tri thức điều trị và điều dưỡng.',
    happens: 'Dữ liệu của ca được gom vào một chỗ. Không có bước nào do AI quyết định ở đây.',
    decidedBy: 'Không có. Đây là dữ liệu nguồn.',
    basis: 'Phần mềm OH, khuyến cáo IDSA, UpToDate, eviQ, thông tư BHYT; NANDA, NIC, NOC; Sổ tay can thiệp 1 và 2.',
  },
  {
    id: 2,
    label: 'AI soạn y lệnh nháp',
    actor: 'ai',
    input: 'Dữ liệu của ca và kho tri thức điều trị.',
    happens:
      'AI đối chiếu chẩn đoán với khuyến cáo, chọn thuốc, liều, đường dùng, cận lâm sàng, rồi tự soát chống chỉ định, tương tác, chức năng thận, phạm vi BHYT. Mỗi dòng có lý do, cảnh báo và nguồn.',
    decidedBy: 'Chưa ai. Đây mới là bản nháp.',
    basis: 'Khuyến cáo điều trị, dữ liệu thuốc, thông tư BHYT.',
  },
  {
    id: 3,
    label: 'Ba người duyệt cùng lúc',
    actor: 'human',
    input: 'Bản nháp y lệnh, kèm cảnh báo và nguồn của từng dòng.',
    happens:
      'Bác sĩ, dược sĩ, điều dưỡng cùng xem. Bác sĩ sửa dòng y lệnh; dược sĩ và điều dưỡng ghi góp ý trên dòng, điều chỉnh bao nhiêu lần cũng được, mọi phiên bản được lưu. Bác sĩ sửa dòng nào thì xác nhận của hai vai kia trên dòng đó bị đặt lại.',
    decidedBy: 'Bác sĩ, dược sĩ, điều dưỡng.',
    basis: 'Lịch sử góp ý và nguồn của từng dòng.',
  },
  {
    id: 4,
    label: 'Y lệnh chính thức',
    actor: 'human',
    input: 'Tất cả dòng đã có đủ ba xác nhận.',
    happens: 'Y lệnh được chốt. Chỉ từ lúc này AI mới đề xuất kế hoạch điều dưỡng.',
    decidedBy: 'Bác sĩ chịu trách nhiệm chỉ định; ba xác nhận đều cần có.',
    basis: 'Y lệnh đã chốt cùng lịch sử góp ý.',
  },
  {
    id: 5,
    label: 'AI đề xuất đầu mục kế hoạch',
    actor: 'ai',
    input: 'Y lệnh chính thức và tình trạng người bệnh.',
    happens:
      'AI đề xuất danh sách chẩn đoán điều dưỡng, mục tiêu và can thiệp. Mỗi đầu mục gắn với dòng y lệnh gốc và nguồn.',
    decidedBy: 'Chưa ai. Điều dưỡng sẽ chọn.',
    basis: 'NANDA, NIC, NOC; Sổ tay can thiệp 1 và 2.',
  },
  {
    id: 6,
    label: 'Điều dưỡng chọn và thêm',
    actor: 'human',
    input: 'Danh sách đầu mục AI đề xuất.',
    happens:
      'Điều dưỡng tích chọn đầu mục đưa vào kế hoạch hoặc viết thêm. Đầu mục cần chỉ định y khoa không vào kế hoạch mà chuyển thành đề nghị gửi bác sĩ. Bác sĩ xem kế hoạch và có thể góp ý.',
    decidedBy: 'Điều dưỡng.',
    basis: 'Nguồn kèm từng đầu mục; y lệnh gốc.',
  },
  {
    id: 7,
    label: 'Thực hiện và ghi phiếu',
    actor: 'human',
    input: 'Kế hoạch điều dưỡng và lịch thuốc theo y lệnh.',
    happens: 'Điều dưỡng thực hiện, đối chiếu "5 đúng" khi dùng thuốc, ghi phiếu chăm sóc.',
    decidedBy: 'Điều dưỡng.',
    basis: 'Y lệnh chính thức, kế hoạch điều dưỡng.',
  },
  {
    id: 8,
    label: 'Đánh giá',
    actor: 'human',
    input: 'Diễn biến người bệnh sau can thiệp.',
    happens:
      'So với mục tiêu, điều chỉnh can thiệp. Có diễn biến hoặc kết quả xét nghiệm mới, hoặc đổi y lệnh thì quay lại bước 1.',
    decidedBy: 'Điều dưỡng, bác sĩ.',
    basis: 'Mục tiêu của kế hoạch; kết quả mới.',
  },
]
