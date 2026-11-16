import type { OrderLine } from '../types'

/** Bản nháp y lệnh do AI soạn cho ca minh họa. Nội dung lâm sàng chỉ để minh họa. */
export const orderLines: OrderLine[] = [
  {
    id: 'L1',
    category: 'Thuốc',
    title: 'Ceftriaxone 1 g',
    detail: 'Tiêm tĩnh mạch chậm, 1 lần mỗi 24 giờ, dự kiến 5 ngày.',
    reason:
      'Beta-lactam phù hợp viêm phổi mắc phải cộng đồng mức trung bình điều trị nội trú. Không cần chỉnh liều theo eGFR 48.',
    inputs: ['Chẩn đoán lâm sàng', 'Bạch cầu, CRP', 'eGFR', 'Tiền sử dị ứng'],
    warnings: [
      {
        id: 'W1',
        severity: 'watch',
        text: 'Tiền sử phát ban nhẹ với penicillin.',
        suggestion: 'Theo dõi phản ứng dị ứng trong và sau liều đầu.',
        sourceIds: ['S-OH-ALLERGY'],
      },
    ],
    sourceIds: ['S-IDSA', 'S-UTD-CAP', 'S-OH-DRUG', 'S-BHYT'],
    nurseNote: 'Tiêm chậm, ghi giờ liều đầu, theo dõi người bệnh sau liều đầu.',
  },
  {
    id: 'L2',
    category: 'Thuốc',
    title: 'Azithromycin 500 mg',
    detail: 'Uống 1 lần mỗi ngày, trong 3 ngày.',
    reason:
      'Macrolid phối hợp beta-lactam theo khuyến cáo cho viêm phổi nội trú không nặng.',
    inputs: ['Chẩn đoán lâm sàng', 'Thuốc đang dùng', 'INR'],
    warnings: [
      {
        id: 'W2',
        severity: 'watch',
        text: 'Azithromycin có thể làm tăng INR ở người đang dùng warfarin (INR hiện tại 2,4).',
        suggestion: 'Giữ dòng xét nghiệm INR sau 48 giờ; dược sĩ theo dõi.',
        sourceIds: ['S-UTD-INT', 'S-OH-ALLERGY'],
      },
    ],
    sourceIds: ['S-IDSA', 'S-UTD-CAP', 'S-OH-DRUG', 'S-BHYT'],
    nurseNote: 'Uống cùng một giờ mỗi ngày; ghi giờ dùng để đối chiếu với kết quả INR.',
  },
  {
    id: 'L3',
    category: 'Thuốc',
    title: 'Paracetamol 500 mg',
    detail: 'Uống mỗi 6 giờ khi sốt trên 38,5 °C, tối đa 4 lần mỗi ngày.',
    reason: 'Hạ sốt triệu chứng. Không cần chỉnh liều theo eGFR 48.',
    inputs: ['Nhiệt độ', 'eGFR', 'Thuốc đang dùng'],
    warnings: [
      {
        id: 'W3',
        severity: 'info',
        text: 'Người bệnh đang dùng warfarin: ghi số liều mỗi ngày để theo dõi cùng INR.',
        suggestion: 'Điều dưỡng ghi lại giờ và số liều đã dùng.',
        sourceIds: ['S-OH-ALLERGY'],
      },
    ],
    sourceIds: ['S-OH-DRUG', 'S-BHYT'],
    nurseNote: 'Đo nhiệt độ trước khi cho thuốc; ghi giờ và số liều trong ngày.',
  },
  {
    id: 'L4',
    category: 'Oxy',
    title: 'Oxy qua kính mũi',
    detail: '2 L/phút, điều chỉnh để SpO₂ trong khoảng 94–98 %.',
    reason: 'SpO₂ 92 % khi thở khí phòng, thấp hơn khoảng tham chiếu (≥ 95 %).',
    inputs: ['SpO₂', 'Nhịp thở'],
    warnings: [],
    sourceIds: ['S-OH-LAB', 'S-UTD-CAP'],
    nurseNote: 'Ghi lưu lượng oxy và SpO₂ mỗi lần đo.',
  },
  {
    id: 'L5',
    category: 'Cận lâm sàng',
    title: 'INR và creatinine',
    detail: 'Làm lại sau 48 giờ.',
    reason:
      'Azithromycin có thể làm tăng INR ở người dùng warfarin; kiểm tra lại chức năng thận trong đợt dùng kháng sinh.',
    inputs: ['INR', 'Creatinine, eGFR', 'Thuốc đang dùng'],
    warnings: [],
    sourceIds: ['S-UTD-INT', 'S-OH-LAB'],
    nurseNote: 'Lấy mẫu đúng giờ; báo bác sĩ nếu kết quả ngoài mục tiêu.',
  },
]
