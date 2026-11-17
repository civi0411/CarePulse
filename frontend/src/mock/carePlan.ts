import type { CarePlanItem } from '../types'

/** Danh sách đầu mục AI đề xuất sau khi y lệnh chính thức. Điều dưỡng chọn hoặc viết thêm. */
export const carePlanItems: CarePlanItem[] = [
  {
    id: 'C1',
    kind: 'Chẩn đoán điều dưỡng',
    title: 'Thanh thải đường thở không hiệu quả',
    detail: 'Dấu hiệu gợi ý: ho có đờm, nhịp thở 24 lần/phút, SpO₂ 92 %.',
    goal: 'Đường thở thông thoáng, SpO₂ trong khoảng ghi ở y lệnh.',
    fromOrderIds: ['L4', 'L1'],
    sourceIds: ['S-NANDA', 'S-NOC', 'S-HB1'],
  },
  {
    id: 'C2',
    kind: 'Can thiệp',
    title: 'Quản lý đường thở và theo dõi hô hấp',
    detail:
      'Theo dõi nhịp thở, SpO₂, tính chất đờm; hướng dẫn ho khạc có hiệu quả; ghi lưu lượng oxy theo y lệnh.',
    fromOrderIds: ['L4'],
    sourceIds: ['S-NIC', 'S-HB1'],
  },
  {
    id: 'C3',
    kind: 'Chẩn đoán điều dưỡng',
    title: 'Tăng thân nhiệt',
    detail: 'Nhiệt độ 38,6 °C, cao hơn khoảng tham chiếu 36,5–37,5 °C.',
    goal: 'Nhiệt độ trở về khoảng tham chiếu.',
    fromOrderIds: ['L3'],
    sourceIds: ['S-NANDA', 'S-NOC'],
  },
  {
    id: 'C4',
    kind: 'Can thiệp',
    title: 'Theo dõi nhiệt độ và dùng thuốc hạ sốt theo y lệnh',
    detail:
      'Đo nhiệt độ định kỳ; cho paracetamol khi vượt ngưỡng ghi ở y lệnh; ghi lại giờ và số liều.',
    fromOrderIds: ['L3'],
    sourceIds: ['S-NIC', 'S-HB2'],
  },
  {
    id: 'C5',
    kind: 'Chẩn đoán điều dưỡng',
    title: 'Nguy cơ chảy máu',
    detail:
      'Đang dùng warfarin, INR 2,4, kháng sinh mới có thể làm INR thay đổi.',
    goal: 'Không xuất hiện dấu hiệu chảy máu; INR trong mục tiêu.',
    fromOrderIds: ['L2', 'L5'],
    sourceIds: ['S-NANDA', 'S-UTD-INT'],
  },
  {
    id: 'C6',
    kind: 'Can thiệp',
    title: 'Phòng ngừa chảy máu và lấy mẫu INR theo y lệnh',
    detail:
      'Quan sát dấu hiệu chảy máu; phối hợp lấy mẫu INR sau 48 giờ; báo bác sĩ khi kết quả bất thường.',
    fromOrderIds: ['L5'],
    sourceIds: ['S-NIC', 'S-HB2'],
  },
  {
    id: 'C7',
    kind: 'Can thiệp',
    title: 'Theo dõi phản ứng dị ứng sau liều ceftriaxone đầu tiên',
    detail: 'Người bệnh có tiền sử phát ban nhẹ với penicillin.',
    fromOrderIds: ['L1'],
    sourceIds: ['S-OH-ALLERGY', 'S-HB2'],
  },
  {
    id: 'C8',
    kind: 'Giáo dục sức khỏe',
    title: 'Hướng dẫn hoàn thành đủ liệu trình kháng sinh',
    detail: 'Giải thích mục đích, giờ dùng và lý do không tự ngừng thuốc.',
    fromOrderIds: ['L1', 'L2'],
    sourceIds: ['S-HB1'],
  },
  {
    id: 'C9',
    kind: 'Can thiệp',
    title: 'Bù dịch qua đường truyền',
    detail:
      'Có sốt và thở nhanh. Truyền dịch cần chỉ định của bác sĩ nên không đưa vào kế hoạch điều dưỡng.',
    fromOrderIds: [],
    sourceIds: ['S-HB1'],
    needsMedicalOrder: true,
  },
]

/** Từ khóa cho thấy đầu mục do điều dưỡng tự viết cần chỉ định y khoa. */
export const medicalOrderKeywords = [
  'truyền dịch',
  'bù dịch',
  'kháng sinh',
  'thuốc',
  'xét nghiệm',
  'chế độ ăn',
  'liều',
]
