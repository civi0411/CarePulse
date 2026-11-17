import type { RoleGuide, RoleId } from '../types'

export const roleLabel: Record<RoleId, string> = {
  doctor: 'Bác sĩ',
  nurse: 'Điều dưỡng',
}

export const roles: RoleGuide[] = [
  {
    id: 'doctor',
    name: 'Bác sĩ',
    job: 'Ra chỉ định và chịu trách nhiệm y lệnh.',
    question: 'AI đề xuất dựa trên dữ liệu nào, theo khuyến cáo nào, và tôi kiểm lại ở đâu?',
    reads: [
      'Chẩn đoán lâm sàng và diễn biến',
      'Kết quả xét nghiệm và sinh hiệu',
      'Tiền sử, dị ứng, thuốc đang dùng',
    ],
    processing: [
      'Đối chiếu chẩn đoán với khuyến cáo điều trị và dữ liệu thuốc.',
      'Chọn thuốc, liều, đường dùng, cận lâm sàng cần thêm.',
      'Tự soát chống chỉ định, tương tác, chức năng thận và phạm vi BHYT trước khi đưa bác sĩ xem.',
    ],
    outputs: [
      'Bản nháp y lệnh từng dòng, mỗi dòng có lý do, cảnh báo (nếu có) và nhãn "AI đề xuất".',
      'Danh sách dữ liệu AI đã đọc cho từng dòng.',
    ],
    evidence: ['IDSA/ATS 2019', 'UpToDate', 'Dữ liệu thuốc trên OH', 'Thông tư BHYT'],
    youDo: [
      'Đọc lý do, cảnh báo và mở nguồn của từng dòng.',
      'Sửa dòng chưa phù hợp. Dòng đó chuyển nhãn "Bác sĩ đã sửa".',
      'Xác nhận từng dòng, đọc lịch sử góp ý của dược sĩ và điều dưỡng.',
      'Xem kế hoạch điều dưỡng ở chế độ chỉ đọc và góp ý khi cần.',
    ],
    steps: [
      'Mở ca người bệnh và xem tóm tắt dữ liệu AI đã đọc.',
      'Đọc bản nháp y lệnh: lý do và cảnh báo của từng dòng.',
      'Bấm vào nguồn để kiểm tra căn cứ của dòng cần cân nhắc.',
      'Sửa dòng cần thay đổi và ghi lý do.',
      'Xác nhận, rồi chờ dược sĩ và điều dưỡng.',
    ],
    contributes: [
      'Y lệnh đã chốt là đầu vào duy nhất để AI đề xuất kế hoạch điều dưỡng.',
      'Dòng bạn sửa hiện rõ để dược sĩ và điều dưỡng biết cần xem lại.',
    ],
  },
  {
    id: 'nurse',
    name: 'Điều dưỡng',
    job: 'Thực hiện y lệnh và lập kế hoạch chăm sóc.',
    question: 'Y lệnh này tôi thực hiện được không, vào lúc nào, và kế hoạch chăm sóc sinh ra từ đâu?',
    reads: [
      'Y lệnh nháp, rồi y lệnh chính thức',
      'Tình trạng người bệnh và các nguy cơ',
    ],
    processing: [
      'Soát giờ dùng, đường dùng và khả năng thực hiện của từng dòng.',
      'Sau khi y lệnh chốt: đề xuất chẩn đoán điều dưỡng, mục tiêu và can thiệp từ y lệnh và tình trạng người bệnh.',
    ],
    outputs: [
      'Lịch thực hiện thuốc và ghi chú thực hiện cho từng dòng.',
      'Danh sách đầu mục kế hoạch điều dưỡng, mỗi đầu mục gắn dòng y lệnh gốc và nguồn.',
    ],
    evidence: ['NANDA-I', 'NIC', 'NOC', 'Sổ tay can thiệp 1 và 2'],
    youDo: [
      'Góp ý về khả năng thực hiện y lệnh và xác nhận.',
      'Tích chọn đầu mục đưa vào kế hoạch hoặc viết thêm đầu mục.',
      'Đầu mục cần chỉ định y khoa thì gửi đề nghị cho bác sĩ, không đưa vào kế hoạch.',
    ],
    steps: [
      'Mở y lệnh nháp và đọc ghi chú thực hiện của từng dòng.',
      'Góp ý nếu giờ dùng hay đường dùng khó thực hiện, rồi xác nhận.',
      'Khi y lệnh chốt, mở danh sách đầu mục kế hoạch AI đề xuất.',
      'Tích chọn đầu mục phù hợp, viết thêm nếu cần, rồi chốt kế hoạch.',
      'Thực hiện, ghi phiếu chăm sóc và đánh giá theo mục tiêu.',
    ],
    contributes: [
      'Phản hồi của bạn cho bác sĩ biết dòng nào khó thực hiện trước khi y lệnh chốt.',
      'Kế hoạch chỉ chứa đầu mục trong phạm vi điều dưỡng; bác sĩ xem và góp ý.',
    ],
  },
]
