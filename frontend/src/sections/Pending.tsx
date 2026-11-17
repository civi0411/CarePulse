import { Section } from '../components/Section'

const open = [
  {
    q: 'Khi dược sĩ hoặc điều dưỡng sửa góp ý, xác nhận của vai khác có bị đặt lại không?',
    a: 'Bản demo mặc định: không. Chỉ khi bác sĩ sửa dòng y lệnh thì xác nhận của hai vai kia trên dòng đó mới bị đặt lại.',
  },
  {
    q: 'Kế hoạch điều dưỡng có cần điều dưỡng trưởng hoặc bác sĩ xác nhận không?',
    a: 'Tạm thời: không. Điều dưỡng tự lập. Bác sĩ chỉ xem và có thể góp ý. Cần khoa Nội thống nhất.',
  },
  {
    q: 'Đầu mục cần chỉ định y khoa (thuốc, truyền dịch, chế độ ăn, xét nghiệm) xử lý thế nào?',
    a: 'Tạm thời: không đưa vào kế hoạch điều dưỡng, chuyển thành đề nghị gửi bác sĩ theo luồng y lệnh.',
  },
  {
    q: 'Căn cứ pháp lý',
    a: 'Để sau. Bản demo chưa trích điều khoản nào.',
  },
  {
    q: 'Nội dung lâm sàng của ca minh họa',
    a: 'Chọn thuốc, liều và cảnh báo tương tác chỉ để minh họa. Cần dược sĩ lâm sàng rà soát trước khi trình bày cho khoa.',
  },
  {
    q: 'Quyền dùng nội dung UpToDate, eviQ, OH',
    a: 'Chưa xác nhận. Bản demo chỉ hiện tên tài liệu, phần liên quan và tóm tắt ngắn do nhóm viết.',
  },
]

export function Pending() {
  return (
    <Section
      id="cho-xac-nhan"
      title="Đang chờ khoa xác nhận"
      lead="Những điểm bản demo đang đặt mặc định tạm. Cần chốt với khoa Nội trước khi làm bản chạy thật."
    >
      <dl className="divide-y divide-line border-y border-line">
        {open.map((o) => (
          <div key={o.q} className="grid gap-1 py-3 md:grid-cols-[22rem_1fr] md:gap-6">
            <dt className="font-semibold">{o.q}</dt>
            <dd className="text-ink-2">{o.a}</dd>
          </div>
        ))}
      </dl>
    </Section>
  )
}
