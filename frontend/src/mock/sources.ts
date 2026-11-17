import type { Source } from '../types'

/**
 * Nguồn minh chứng của ca minh họa. Phần tóm tắt do nhóm viết để minh họa,
 * chưa trích nguyên văn và chưa được dược sĩ khoa thẩm định.
 */
export const sources: Source[] = [
  {
    id: 'S-IDSA',
    kind: 'guideline',
    short: 'IDSA/ATS 2019',
    title: 'IDSA/ATS – Hướng dẫn viêm phổi mắc phải cộng đồng ở người lớn (2019)',
    locator: 'Phần điều trị nội trú, mức không nặng',
    summary:
      'Với người bệnh nội trú không nặng và không có yếu tố nguy cơ đặc biệt, khuyến cáo phối hợp beta-lactam với macrolid, hoặc dùng fluoroquinolon hô hấp đơn độc.',
  },
  {
    id: 'S-UTD-CAP',
    kind: 'guideline',
    short: 'UpToDate – CAP',
    title: 'UpToDate – Điều trị viêm phổi mắc phải cộng đồng ở người lớn',
    locator: 'Chủ đề điều trị kháng sinh theo mức độ nặng',
    summary:
      'Tóm tắt lựa chọn kháng sinh theo mức độ nặng và thời gian điều trị thường dùng. Nội dung có bản quyền: chỉ hiển thị tên chủ đề và tóm tắt ngắn.',
  },
  {
    id: 'S-UTD-INT',
    kind: 'drug-data',
    short: 'UpToDate – tương tác',
    title: 'UpToDate – Tương tác thuốc: macrolid và warfarin',
    locator: 'Chủ đề tương tác thuốc',
    summary:
      'Macrolid có thể làm tăng INR ở người đang dùng warfarin; thường cần theo dõi INR sát hơn trong và sau đợt điều trị.',
  },
  {
    id: 'S-OH-DRUG',
    kind: 'drug-data',
    short: 'OH – dữ liệu thuốc',
    title: 'Phần mềm OH – Dữ liệu thuốc của bệnh viện',
    locator: 'Hàm lượng, đường dùng, liều thường dùng',
    summary:
      'Đối chiếu tên thuốc, hàm lượng, đường dùng và liều thường dùng với danh mục thuốc đang có trên hệ thống. Dữ liệu minh họa.',
  },
  {
    id: 'S-OH-LAB',
    kind: 'record',
    short: 'OH – xét nghiệm',
    title: 'Phần mềm OH – Kết quả xét nghiệm và sinh hiệu',
    locator: 'Phiếu xét nghiệm và sinh hiệu của ca',
    summary:
      'Các kết quả AI đã đọc: bạch cầu, CRP, creatinine, eGFR, INR, nhiệt độ, nhịp thở, SpO₂. Dữ liệu minh họa.',
  },
  {
    id: 'S-OH-ALLERGY',
    kind: 'record',
    short: 'OH – tiền sử, thuốc đang dùng',
    title: 'Phần mềm OH – Tiền sử dị ứng và thuốc đang dùng',
    locator: 'Hồ sơ người bệnh',
    summary:
      'Ghi nhận phát ban nhẹ với penicillin và warfarin 3 mg uống mỗi tối. Dữ liệu minh họa.',
  },
  {
    id: 'S-BHYT',
    kind: 'insurance',
    short: 'Thông tư BHYT',
    title: 'Thông tư kê đơn bảo hiểm y tế – phạm vi thanh toán thuốc',
    locator: 'Chưa trích điều khoản trong bản demo',
    summary:
      'Dùng để kiểm tra thuốc được kê có thuộc phạm vi thanh toán bảo hiểm y tế hay không. Bản demo chưa trích điều khoản cụ thể.',
  },
  {
    id: 'S-NANDA',
    kind: 'nursing-taxonomy',
    short: 'NANDA-I',
    title: 'NANDA-I – Chẩn đoán điều dưỡng',
    locator: 'Tên chẩn đoán, yếu tố liên quan, dấu hiệu gợi ý',
    summary:
      'Thư viện tên chẩn đoán điều dưỡng kèm yếu tố liên quan và dấu hiệu gợi ý, dùng để chọn chẩn đoán phù hợp với tình trạng người bệnh.',
  },
  {
    id: 'S-NIC',
    kind: 'nursing-taxonomy',
    short: 'NIC',
    title: 'NIC – Phân loại can thiệp điều dưỡng',
    locator: 'Can thiệp tương ứng với chẩn đoán',
    summary: 'Danh sách can thiệp điều dưỡng và các hoạt động thường đi kèm, dùng để đề xuất can thiệp cho từng chẩn đoán.',
  },
  {
    id: 'S-NOC',
    kind: 'nursing-taxonomy',
    short: 'NOC',
    title: 'NOC – Phân loại kết quả điều dưỡng',
    locator: 'Kết quả mong đợi tương ứng với chẩn đoán',
    summary: 'Kết quả mong đợi và chỉ số đo, dùng để đặt mục tiêu chăm sóc và đánh giá sau can thiệp.',
  },
  {
    id: 'S-HB1',
    kind: 'handbook',
    short: 'Sổ tay can thiệp 1',
    title: 'Sổ tay Hướng dẫn Can thiệp Chăm sóc Điều dưỡng, tập 1',
    locator: 'Phần hướng dẫn can thiệp liên quan (minh họa)',
    summary: 'Cách viết và thực hiện can thiệp theo hướng dẫn thống nhất của khoa, để các điều dưỡng ghi phiếu chăm sóc cùng một cách.',
  },
  {
    id: 'S-HB2',
    kind: 'handbook',
    short: 'Sổ tay can thiệp 2',
    title: 'Sổ tay Hướng dẫn Can thiệp Chăm sóc Điều dưỡng, tập 2',
    locator: 'Phần hướng dẫn can thiệp liên quan (minh họa)',
    summary: 'Cách viết và thực hiện can thiệp theo hướng dẫn thống nhất của khoa, để các điều dưỡng ghi phiếu chăm sóc cùng một cách.',
  },
  {
    id: 'S-OH-VISIT',
    kind: 'record',
    short: 'OH – visit V2603-0117',
    title: 'Hồ sơ visit trước của cùng PID trên OH (V2603-0117)',
    locator: 'Tóm tắt ra viện, tháng 3/2026',
    summary:
      'Lần nhập viện trước: rung nhĩ mới phát hiện, bắt đầu warfarin, INR lúc ra viện 2,3. Ghi nhận tiền sử phát ban nhẹ với penicillin.',
  },
]

export const sourceById = (id: string): Source | undefined =>
  sources.find((s) => s.id === id)
