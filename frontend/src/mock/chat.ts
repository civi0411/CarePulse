export type VisitTab = 'overview' | 'orders' | 'plan' | 'progression'

export interface ChatQA {
  id: string
  /**
   * visit: chỉ hỏi được khi đang gắn visit minh họa; general: hỏi kiến thức chung;
   * any: hỏi được ở cả hai (vd dán y lệnh rồi hỏi). Với 'any', `answer` chỉ dựa vào nội dung
   * người dùng dán; `answerWithVisit` (nếu có) dùng khi đang gắn visit để bổ sung dữ liệu hồ sơ.
   */
  scope: 'visit' | 'general' | 'any'
  q: string
  /** Nội dung người dùng "gửi" khi bấm câu gợi ý (vd dán y lệnh để giám định). Mặc định chỉ gửi `q`. */
  userText?: string[]
  keywords: string[]
  answer: string[]
  /** Câu trả lời khi đang gắn visit minh họa (dùng thêm dữ liệu hồ sơ) */
  answerWithVisit?: string[]
  /** Câu trả lời thay thế khi y lệnh chưa chốt (chỉ áp dụng khi đang gắn visit) */
  answerBeforeFinal?: string[]
  sourceIds: string[]
  action?: { label: string; tab: VisitTab }
}

/**
 * Y lệnh thô như bác sĩ viết hằng ngày (viết tắt, không có mã dòng). Dùng cho các kịch bản
 * "dán y lệnh rồi hỏi". Nội dung lâm sàng chỉ để minh họa.
 * BẢO MẬT: chỉ giữ thông tin lâm sàng cần cho câu hỏi. Không đưa tên, mã người bệnh, mã visit,
 * tuổi, cân nặng, ngày cụ thể hay bất cứ thứ gì có thể suy ngược ra người bệnh.
 */
const rawOrder: string[] = [
  'Y lệnh: viêm phổi cộng đồng, đang dùng warfarin, tiền sử dị ứng penicillin nhẹ, eGFR 48',
  '1. Ceftriaxone 1g x 1 lọ TMC chậm/24h (5 ngày)',
  '2. Azithromycin 500mg x 1v uống/ngày (3 ngày)',
  '3. Paracetamol 500mg x 1v uống khi sốt >38.5, cách 6h, tối đa 4v/ngày',
  '4. Thở oxy 2l/p qua kính mũi, duy trì SpO2 94-98%',
  '5. XN lại INR, creatinin sau 48h',
]

/** Câu hỏi và câu trả lời mẫu. Nội dung lâm sàng chỉ để minh họa. */
export const chatQAs: ChatQA[] = [
  {
    id: 'a-review-orders',
    scope: 'any',
    q: 'Dán y lệnh và hỏi: giám định thuốc',
    userText: [...rawOrder, 'Giám định thuốc giúp tôi y lệnh này.'],
    keywords: ['giám định', 'duyệt thuốc', 'soát thuốc', 'kiểm tra thuốc', 'rà soát y lệnh'],
    answer: [
      'Đã đối chiếu y lệnh với thông tin ghi trong y lệnh (viêm phổi cộng đồng, đang dùng warfarin, dị ứng penicillin nhẹ, eGFR 48). Có 3 dòng thuốc, không có cảnh báo mức "Nguy hiểm", có 2 dòng cần theo dõi.',
      'Ceftriaxone 1 g mỗi 24 giờ: liều và đường dùng phù hợp với viêm phổi cộng đồng nội trú mức không nặng; eGFR 48 không cần chỉnh liều. Cần theo dõi: dị ứng penicillin nhẹ, nên theo dõi phản ứng dị ứng trong và sau liều đầu.',
      'Azithromycin 500 mg mỗi ngày: cần theo dõi. Có thể làm tăng INR ở người đang dùng warfarin. Y lệnh không ghi INR hiện tại, nên cần có INR gần nhất làm mốc; giữ xét nghiệm INR sau 48 giờ.',
      'Paracetamol 500 mg, tối đa 4 viên mỗi ngày (2 g): trong giới hạn, không cần chỉnh theo eGFR 48. Thông tin: người bệnh dùng warfarin, nên ghi số liều mỗi ngày để đối chiếu cùng INR.',
      'Oxy và xét nghiệm INR, creatinine sau 48 giờ không có vấn đề về thuốc. Đề nghị dược sĩ đối chiếu thêm tương tác macrolid và warfarin, phác đồ viêm phổi cộng đồng trên UpToDate, và điều kiện thanh toán bảo hiểm y tế của 3 dòng thuốc. Đây là kết quả soát sơ bộ dựa trên nội dung được dán, dược sĩ là người xác nhận.',
    ],
    answerWithVisit: [
      'Đã đối chiếu y lệnh với hồ sơ của ca đang hỏi. Có 3 dòng thuốc (ceftriaxone, azithromycin, paracetamol), không có cảnh báo mức "Nguy hiểm", có 2 dòng cần theo dõi.',
      'Ceftriaxone 1 g mỗi 24 giờ: liều và đường dùng phù hợp với viêm phổi cộng đồng nội trú mức không nặng; eGFR 48 không cần chỉnh liều. Cần theo dõi: người bệnh có tiền sử phát ban nhẹ với penicillin, nên theo dõi phản ứng dị ứng trong và sau liều đầu.',
      'Azithromycin 500 mg mỗi ngày: cần theo dõi. Có thể làm tăng INR ở người đang dùng warfarin (INR hiện tại 2,4, mục tiêu 2,0–3,0). Giữ xét nghiệm INR sau 48 giờ và dược sĩ theo dõi kết quả.',
      'Paracetamol 500 mg: liều tối đa mỗi ngày trong giới hạn, không cần chỉnh theo eGFR 48. Thông tin: người bệnh đang dùng warfarin, nên ghi số liều mỗi ngày để đối chiếu cùng INR.',
      'Oxy và xét nghiệm INR, creatinine sau 48 giờ không có vấn đề về thuốc. Đề nghị dược sĩ đối chiếu thêm tương tác macrolid và warfarin, phác đồ viêm phổi cộng đồng trên UpToDate, và điều kiện thanh toán bảo hiểm y tế của 3 dòng thuốc. Đây là kết quả soát sơ bộ của AI, dược sĩ là người xác nhận.',
    ],
    sourceIds: ['S-IDSA', 'S-UTD-CAP', 'S-UTD-INT', 'S-OH-DRUG', 'S-BHYT'],
    action: { label: 'Mở bản nháp y lệnh', tab: 'orders' },
  },
  {
    id: 'a-orders-interaction',
    scope: 'any',
    q: 'Dán y lệnh và hỏi: tương tác thuốc',
    userText: [...rawOrder, 'Các thuốc trong y lệnh này có tương tác với nhau hoặc với warfarin không?'],
    keywords: ['tương tác trong y lệnh', 'y lệnh này có tương tác', 'các thuốc trong y lệnh', 'tương tác giữa các thuốc'],
    answer: [
      'Có một tương tác đáng chú ý: azithromycin với warfarin. Macrolid có thể làm tăng INR và tăng nguy cơ chảy máu, nên cần theo dõi INR sát hơn trong và sau đợt dùng. Y lệnh đã có xét nghiệm INR sau 48 giờ.',
      'Ceftriaxone với warfarin: kháng sinh nhóm cephalosporin có thể ảnh hưởng đông máu ở một số người, nên cùng theo dõi INR trong đợt điều trị.',
      'Paracetamol với warfarin: dùng đều đặn liều cao có thể làm INR tăng nhẹ. Với liều ghi trong y lệnh (khi sốt, tối đa 2 g mỗi ngày) nguy cơ thấp, nên ghi số liều mỗi ngày để đối chiếu.',
      'Giữa ba thuốc với nhau không có tương tác bất lợi nặng, và không có cặp nào mức "Nguy hiểm". Dược sĩ nên đối chiếu mục tương tác thuốc trên UpToDate trước khi xác nhận.',
    ],
    answerWithVisit: [
      'Có một tương tác đáng chú ý: azithromycin với warfarin. Macrolid có thể làm tăng INR; INR hiện tại của người bệnh là 2,4, trong mục tiêu 2,0–3,0. Bản nháp y lệnh đã gắn cảnh báo "Cần theo dõi" và có xét nghiệm INR sau 48 giờ.',
      'Ceftriaxone và paracetamol cũng có thể ảnh hưởng INR ở một số người; với liều ghi trong y lệnh nguy cơ thấp, nên cùng theo dõi INR và ghi số liều paracetamol mỗi ngày.',
      'Giữa ba thuốc với nhau không có tương tác bất lợi nặng, và không có cặp nào mức "Nguy hiểm". Dược sĩ nên đối chiếu mục tương tác thuốc trên UpToDate trước khi xác nhận.',
    ],
    sourceIds: ['S-UTD-INT', 'S-OH-DRUG'],
    action: { label: 'Mở bản nháp y lệnh', tab: 'orders' },
  },
  {
    id: 'a-orders-renal',
    scope: 'any',
    q: 'Dán y lệnh và hỏi: liều theo chức năng thận',
    userText: [...rawOrder, 'Liều và cách dùng các thuốc này có phù hợp với eGFR 48 không?'],
    keywords: ['liều và cách dùng', 'phù hợp với egfr', 'liều có phù hợp', 'chỉnh liều theo thận'],
    answer: [
      'Ở eGFR 48, cả ba thuốc trong y lệnh thường không cần chỉnh liều: ceftriaxone thải trừ qua cả thận và mật; azithromycin chủ yếu thải qua gan và mật; paracetamol giữ tối đa 4 viên 500 mg mỗi ngày như đã ghi.',
      'Cách dùng ghi trong y lệnh phù hợp: ceftriaxone tiêm tĩnh mạch chậm mỗi 24 giờ, azithromycin uống một lần mỗi ngày, paracetamol chỉ cho khi sốt trên ngưỡng.',
      'Nên giữ xét nghiệm lại creatinine sau 48 giờ (y lệnh đã có), vì chức năng thận có thể thay đổi trong đợt cấp. Nếu eGFR giảm thêm, cần xem lại liều. Dược sĩ xác nhận trước khi thực hiện.',
    ],
    sourceIds: ['S-OH-DRUG', 'S-OH-LAB'],
    action: { label: 'Mở bản nháp y lệnh', tab: 'orders' },
  },
  {
    id: 'a-plan-from-orders',
    scope: 'any',
    q: 'Dán y lệnh và hỏi: lập kế hoạch điều dưỡng',
    userText: [...rawOrder, 'Từ y lệnh này, tôi lập kế hoạch điều dưỡng như thế nào?'],
    keywords: ['lập kế hoạch', 'lên kế hoạch', 'từ y lệnh', 'cách lập'],
    answer: [
      'Kế hoạch điều dưỡng lập theo năm bước, đi từ y lệnh chính thức.',
      'Bước 1, đọc y lệnh cùng dữ liệu người bệnh để tìm vấn đề điều dưỡng (NANDA-I). Từ y lệnh này: thở oxy duy trì SpO₂ 94–98 % gợi ý "Thanh thải đường thở không hiệu quả" nếu có ho đờm hoặc thở nhanh; paracetamol khi sốt gợi ý "Tăng thân nhiệt" khi nhiệt độ vượt ngưỡng; azithromycin, xét nghiệm INR cùng warfarin gợi ý "Nguy cơ chảy máu".',
      'Bước 2, đặt kết quả mong đợi (NOC) cho từng vấn đề, ví dụ SpO₂ trong khoảng ghi ở y lệnh, nhiệt độ trở về khoảng tham chiếu, INR trong mục tiêu và không có dấu hiệu chảy máu.',
      'Bước 3, chọn can thiệp (NIC, Sổ tay can thiệp) và ghi dòng y lệnh làm căn cứ, ví dụ theo dõi hô hấp và SpO₂, đo nhiệt độ rồi cho thuốc hạ sốt theo y lệnh, quan sát dấu hiệu chảy máu và phối hợp lấy mẫu INR sau 48 giờ.',
      'Bước 4, điều dưỡng tích chọn đầu mục đưa vào kế hoạch hoặc viết thêm. Đầu mục cần chỉ định y khoa, như bù dịch qua đường truyền, không nằm trong kế hoạch mà gửi thành đề nghị cho bác sĩ. Bước 5, thực hiện và ghi phiếu chăm sóc mỗi ca, rồi đánh giá.',
    ],
    answerWithVisit: [
      'Kế hoạch điều dưỡng lập theo năm bước, đi từ y lệnh chính thức.',
      'Bước 1, đọc y lệnh cùng dữ liệu người bệnh để tìm vấn đề điều dưỡng (NANDA-I). Ví dụ: thở oxy 2 L/phút cùng SpO₂ 92 % và ho có đờm gợi ý "Thanh thải đường thở không hiệu quả"; paracetamol khi sốt cùng nhiệt độ 38,6 °C gợi ý "Tăng thân nhiệt"; azithromycin, xét nghiệm INR cùng warfarin gợi ý "Nguy cơ chảy máu".',
      'Bước 2, đặt kết quả mong đợi (NOC) cho từng vấn đề, ví dụ SpO₂ trong khoảng ghi ở y lệnh, nhiệt độ trở về khoảng tham chiếu, INR trong mục tiêu và không có dấu hiệu chảy máu.',
      'Bước 3, chọn can thiệp (NIC, Sổ tay can thiệp) và ghi dòng y lệnh làm căn cứ, ví dụ theo dõi hô hấp và SpO₂, đo nhiệt độ rồi cho thuốc hạ sốt theo y lệnh, quan sát dấu hiệu chảy máu và phối hợp lấy mẫu INR sau 48 giờ.',
      'Bước 4, điều dưỡng tích chọn đầu mục đưa vào kế hoạch hoặc viết thêm. Đầu mục cần chỉ định y khoa, như bù dịch qua đường truyền, không nằm trong kế hoạch mà gửi thành đề nghị cho bác sĩ. Bước 5, thực hiện và ghi phiếu chăm sóc mỗi ca, rồi đánh giá.',
    ],
    answerBeforeFinal: [
      'Kế hoạch điều dưỡng chỉ lập từ y lệnh chính thức, nên với y lệnh chưa đủ ba xác nhận tôi chưa đề xuất đầu mục cụ thể.',
      'Cách lập gồm năm bước: đọc y lệnh và dữ liệu người bệnh để tìm vấn đề điều dưỡng (NANDA-I), đặt kết quả mong đợi (NOC), chọn can thiệp (NIC, Sổ tay) ghi dòng y lệnh làm căn cứ, điều dưỡng tích chọn hoặc viết thêm, rồi thực hiện và ghi phiếu chăm sóc. Đầu mục cần chỉ định y khoa chuyển thành đề nghị gửi bác sĩ.',
      'Khi y lệnh được chốt, tôi sẽ đề xuất danh sách đầu mục cho visit này.',
    ],
    sourceIds: ['S-NANDA', 'S-NOC', 'S-NIC', 'S-HB1', 'S-HB2'],
    action: { label: 'Mở kế hoạch điều dưỡng', tab: 'plan' },
  },
  {
    id: 'a-orders-nursing',
    scope: 'any',
    q: 'Dán y lệnh và hỏi: điều dưỡng cần theo dõi gì',
    userText: [...rawOrder, 'Điều dưỡng cần theo dõi và ghi lại những gì khi thực hiện y lệnh này?'],
    keywords: ['theo dõi và ghi', 'ghi lại những gì', 'theo dõi những gì', 'ghi phiếu'],
    answer: [
      'Theo từng dòng y lệnh, điều dưỡng nên theo dõi và ghi lại:',
      'Ceftriaxone: ghi giờ liều đầu, tiêm chậm; theo dõi dấu hiệu dị ứng (phát ban, ngứa, khó thở) trong và sau liều đầu vì người bệnh dị ứng penicillin nhẹ.',
      'Azithromycin: cho cùng một giờ mỗi ngày và ghi giờ dùng để đối chiếu với kết quả INR. Paracetamol: đo nhiệt độ trước khi cho, ghi giờ và số liều trong ngày (tối đa 4 viên).',
      'Oxy: ghi lưu lượng và SpO₂ mỗi lần đo, điều chỉnh để SpO₂ trong 94–98 % theo y lệnh. Xét nghiệm INR, creatinine sau 48 giờ: lấy mẫu đúng giờ, báo bác sĩ nếu kết quả ngoài mục tiêu. Vì dùng warfarin, quan sát thêm dấu hiệu chảy máu.',
      'Đây là gợi ý nội dung cho phiếu chăm sóc. Thêm thuốc hay xét nghiệm mới cần chỉ định của bác sĩ, điều dưỡng gửi thành đề nghị.',
    ],
    sourceIds: ['S-NIC', 'S-HB1', 'S-HB2', 'S-OH-DRUG'],
    action: { label: 'Mở kế hoạch điều dưỡng', tab: 'plan' },
  },
  {
    id: 'q-summary',
    scope: 'visit',
    q: 'Tóm tắt visit này',
    keywords: ['tóm tắt', 'tổng quan'],
    answer: [
      'Nam, 67 tuổi, 62 kg, vào Nội tổng hợp ngày 13/11/2026 vì viêm phổi mắc phải cộng đồng mức độ trung bình.',
      'Bất thường chính: sốt 38,6 °C, nhịp thở 24 lần/phút, SpO₂ 92 % khí phòng, bạch cầu 14,2 ×10⁹/L, CRP 86 mg/L, eGFR 48.',
      'Cần lưu ý: đang dùng warfarin 3 mg (INR 2,4, trong mục tiêu) và có tiền sử phát ban nhẹ với penicillin.',
    ],
    sourceIds: ['S-OH-LAB', 'S-OH-ALLERGY', 'S-OH-VISIT'],
    action: { label: 'Mở tổng quan visit', tab: 'overview' },
  },
  {
    id: 'q-why-abx',
    scope: 'visit',
    q: 'Vì sao AI đề xuất ceftriaxone và azithromycin?',
    keywords: ['ceftriaxone', 'kháng sinh', 'vì sao'],
    answer: [
      'Với viêm phổi mắc phải cộng đồng điều trị nội trú mức không nặng, khuyến cáo phối hợp một beta-lactam với một macrolid. Bản nháp chọn ceftriaxone 1 g mỗi 24 giờ và azithromycin 500 mg mỗi ngày.',
      'AI đã soát thêm: tiền sử phát ban nhẹ với penicillin (gắn cảnh báo theo dõi sau liều đầu) và eGFR 48 (ceftriaxone không cần chỉnh liều).',
    ],
    sourceIds: ['S-IDSA', 'S-UTD-CAP', 'S-OH-DRUG'],
    action: { label: 'Mở bản nháp y lệnh', tab: 'orders' },
  },
  {
    id: 'q-interaction',
    scope: 'visit',
    q: 'Azithromycin có tương tác với warfarin không?',
    keywords: ['tương tác', 'warfarin', 'azithromycin', 'inr'],
    answer: [
      'Có thể. Azithromycin có thể làm tăng INR ở người đang dùng warfarin. INR hiện tại của người bệnh là 2,4, nằm trong mục tiêu 2,0–3,0.',
      'Bản nháp y lệnh đã gắn cảnh báo "Cần theo dõi" trên dòng azithromycin và thêm dòng xét nghiệm INR sau 48 giờ để dược sĩ theo dõi.',
    ],
    sourceIds: ['S-UTD-INT', 'S-OH-ALLERGY', 'S-OH-LAB'],
    action: { label: 'Mở bản nháp y lệnh', tab: 'orders' },
  },
  {
    id: 'q-renal',
    scope: 'visit',
    q: 'eGFR 48 có cần chỉnh liều thuốc nào không?',
    keywords: ['egfr', 'thận', 'chỉnh liều'],
    answer: [
      'Trong bản nháp hiện tại thì không: ceftriaxone và paracetamol không cần chỉnh liều ở eGFR 48.',
      'Bản nháp có dòng xét nghiệm lại creatinine sau 48 giờ để theo dõi chức năng thận.',
    ],
    sourceIds: ['S-OH-DRUG', 'S-OH-LAB'],
    action: { label: 'Mở bản nháp y lệnh', tab: 'orders' },
  },
  {
    id: 'q-prev',
    scope: 'visit',
    q: 'Lần nhập viện trước của người bệnh này thế nào?',
    keywords: ['lần trước', 'visit trước', 'nhập viện trước', 'tiền sử'],
    answer: [
      'PID 10023187 có một visit trước: V2603-0117, khoa Tim mạch, từ 09/03 đến 14/03/2026, chẩn đoán rung nhĩ mới phát hiện.',
      'Ở visit đó người bệnh bắt đầu warfarin, INR lúc ra viện 2,3, và được ghi nhận tiền sử phát ban nhẹ với penicillin. Hai thông tin này được AI dùng khi soạn y lệnh cho visit hiện tại.',
    ],
    sourceIds: ['S-OH-VISIT'],
  },
  {
    id: 'q-plan',
    scope: 'visit',
    q: 'Kế hoạch điều dưỡng nên gồm những gì?',
    keywords: ['kế hoạch', 'điều dưỡng', 'chăm sóc'],
    answer: [
      'Y lệnh đã chốt, nên AI đã đề xuất danh sách đầu mục: thanh thải đường thở không hiệu quả, tăng thân nhiệt, theo dõi hô hấp và SpO₂ theo y lệnh oxy, theo dõi phản ứng sau liều ceftriaxone đầu, hướng dẫn dùng đủ liệu trình kháng sinh.',
      'Điều dưỡng tích chọn đầu mục đưa vào kế hoạch hoặc viết thêm. Đầu mục cần chỉ định y khoa, như bù dịch qua đường truyền, sẽ gửi thành đề nghị cho bác sĩ.',
    ],
    answerBeforeFinal: [
      'Y lệnh của visit này chưa đủ ba xác nhận, nên tôi chưa đề xuất kế hoạch điều dưỡng. Kế hoạch chỉ được lập từ y lệnh chính thức.',
      'Khi y lệnh chốt, tôi sẽ đề xuất danh sách đầu mục theo NANDA-I, NIC, NOC và Sổ tay can thiệp để điều dưỡng chọn.',
    ],
    sourceIds: ['S-NANDA', 'S-NIC', 'S-NOC', 'S-HB1'],
    action: { label: 'Mở kế hoạch điều dưỡng', tab: 'plan' },
  },
  {
    id: 'g-cap',
    scope: 'general',
    q: 'Viêm phổi cộng đồng nội trú không nặng dùng kháng sinh thế nào?',
    keywords: ['viêm phổi', 'cộng đồng'],
    answer: [
      'Với người bệnh nội trú không nặng và không có yếu tố nguy cơ đặc biệt, khuyến cáo phối hợp beta-lactam với macrolid, hoặc dùng fluoroquinolon hô hấp đơn độc.',
      'Đây là tóm tắt khuyến cáo chung. Lựa chọn cho từng người bệnh do bác sĩ quyết định.',
    ],
    sourceIds: ['S-IDSA', 'S-UTD-CAP'],
  },
  {
    id: 'g-nnn',
    scope: 'general',
    q: 'NANDA, NIC và NOC khác nhau thế nào?',
    keywords: ['nanda', 'nic', 'noc'],
    answer: [
      'NANDA-I là hệ thống chẩn đoán điều dưỡng (vấn đề của người bệnh). NOC mô tả kết quả mong đợi (mục tiêu). NIC liệt kê can thiệp điều dưỡng để đạt mục tiêu đó.',
      'Trong hệ thống này, mỗi đầu mục kế hoạch AI đề xuất đều gắn với ít nhất một trong ba nguồn trên.',
    ],
    sourceIds: ['S-NANDA', 'S-NOC', 'S-NIC'],
  },
]
