import { Section } from '../components/Section'

const principles = [
  {
    term: 'Y lệnh chốt trước',
    text: 'AI chỉ đề xuất kế hoạch điều dưỡng sau khi bác sĩ, dược sĩ và điều dưỡng đã cùng xác nhận y lệnh.',
  },
  {
    term: 'Mỗi dòng đều mở được nguồn',
    text: 'Dòng y lệnh và đầu mục kế hoạch đều gắn tài liệu căn cứ. Bấm vào nguồn để xem phần liên quan.',
  },
  {
    term: 'Mỗi vai sửa phần của mình',
    text: 'Bác sĩ sửa dòng y lệnh. Dược sĩ và điều dưỡng ghi góp ý. Bác sĩ sửa dòng nào, xác nhận của hai vai kia trên dòng đó bị đặt lại.',
  },
  {
    term: 'Người quyết định, AI chuẩn bị',
    text: 'Mọi nội dung AI soạn đều mang nhãn "AI đề xuất" cho đến khi có người xác nhận hoặc sửa.',
  },
]

export function Intro() {
  return (
    <Section
      id="tong-quan"
      title="Trợ lý y lệnh và kế hoạch điều dưỡng"
      lead="Từ hồ sơ, phiếu xét nghiệm và chẩn đoán của người bệnh, AI soạn bản nháp y lệnh. Ba người duyệt cùng lúc. Y lệnh được chốt thì AI đề xuất danh sách đầu mục cho kế hoạch điều dưỡng, và điều dưỡng chọn, thêm."
    >
      <p className="max-w-[68ch] text-ink-2">
        Trang này giới thiệu cách hệ thống làm việc, từng vai trò dùng nó thế nào, và cho thử một ca giả định.
        Ưu tiên khoa Nội. Mọi số liệu là dữ liệu minh họa.
      </p>
      <dl className="mt-6 divide-y divide-line border-y border-line">
        {principles.map((p) => (
          <div key={p.term} className="grid gap-1 py-3 sm:grid-cols-[14rem_1fr] sm:gap-6">
            <dt className="font-semibold">{p.term}</dt>
            <dd className="text-ink-2">{p.text}</dd>
          </div>
        ))}
      </dl>
    </Section>
  )
}
