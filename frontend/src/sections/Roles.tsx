import { useState } from 'react'
import { Section } from '../components/Section'
import { roles } from '../mock/roles'
import type { RoleGuide } from '../types'

function List({ items, ordered = false }: { items: string[]; ordered?: boolean }) {
  const Tag = ordered ? 'ol' : 'ul'
  return (
    <Tag className={`space-y-1.5 pl-5 text-[15px] text-ink-2 ${ordered ? 'list-decimal' : 'list-disc'} marker:text-ink-3`}>
      {items.map((i) => (
        <li key={i}>{i}</li>
      ))}
    </Tag>
  )
}

function Block({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h4 className="mb-2 text-sm font-semibold">{title}</h4>
      {children}
    </div>
  )
}

function Guide({ role }: { role: RoleGuide }) {
  return (
    <div className="fade-in">
      <p className="text-ink-2">{role.job}</p>
      <p className="mt-3 rounded-lg border border-line bg-sunken px-4 py-3 font-medium">
        Câu hỏi của {role.name.toLowerCase()}: {role.question}
      </p>
      <div className="mt-6 grid gap-x-10 gap-y-6 md:grid-cols-2">
        <Block title="AI đọc gì"><List items={role.reads} /></Block>
        <Block title="AI xử lý thế nào"><List items={role.processing} /></Block>
        <Block title="Bạn nhận được gì"><List items={role.outputs} /></Block>
        <Block title="Nguồn minh chứng"><List items={role.evidence} /></Block>
        <Block title="Bạn làm gì"><List items={role.youDo} /></Block>
        <Block title="Các bước dùng"><List items={role.steps} ordered /></Block>
      </div>
      <div className="mt-6 border-t border-line pt-4">
        <Block title="Bạn đóng góp cho người khác như thế nào"><List items={role.contributes} /></Block>
      </div>
    </div>
  )
}

const handoffs: { from: string; to: string; what: string }[] = [
  { from: 'AI', to: 'Cả ba vai', what: 'Bản nháp y lệnh, từng dòng có lý do, cảnh báo, nguồn.' },
  { from: 'Dược sĩ', to: 'Bác sĩ', what: 'Góp ý về liều, tương tác, chức năng thận, bảo hiểm trên từng dòng thuốc.' },
  { from: 'Điều dưỡng', to: 'Bác sĩ', what: 'Góp ý về khả năng thực hiện: đường truyền, giờ dùng, theo dõi.' },
  { from: 'Bác sĩ', to: 'Dược sĩ, điều dưỡng', what: 'Dòng đã sửa kèm lý do. Xác nhận trên dòng đó được đặt lại để xem lại.' },
  { from: 'Cả ba vai', to: 'AI', what: 'Y lệnh chính thức. Đây là đầu vào để AI đề xuất kế hoạch điều dưỡng.' },
  { from: 'Điều dưỡng', to: 'Bác sĩ', what: 'Đầu mục cần chỉ định y khoa, gửi thành đề nghị qua luồng y lệnh.' },
]

export function Roles() {
  const [active, setActive] = useState(roles[0].id)
  const role = roles.find((r) => r.id === active) ?? roles[0]

  return (
    <Section
      id="ba-vai-tro"
      title="Ba vai trò"
      lead="Mỗi vai quan tâm một câu hỏi khác nhau về cùng một bản nháp. Chọn vai để xem."
    >
      <div role="tablist" aria-label="Chọn vai trò" className="inline-flex rounded-lg border border-line-strong bg-surface p-0.5">
        {roles.map((r) => {
          const on = r.id === active
          return (
            <button
              key={r.id}
              role="tab"
              type="button"
              id={`tab-${r.id}`}
              aria-selected={on}
              aria-controls={`panel-${r.id}`}
              onClick={() => setActive(r.id)}
              className={`rounded-md px-4 py-1.5 text-[15px] font-medium ${on ? 'bg-ink text-surface' : 'text-ink-2 hover:bg-sunken'}`}
            >
              {r.name}
            </button>
          )
        })}
      </div>
      <div
        role="tabpanel"
        id={`panel-${role.id}`}
        aria-labelledby={`tab-${role.id}`}
        className="mt-5 rounded-lg border border-line bg-surface p-5"
        key={role.id}
      >
        <Guide role={role} />
      </div>

      <h3 className="mt-10 text-base font-semibold">Ai trao gì cho ai</h3>
      <div className="mt-3 overflow-x-auto rounded-lg border border-line bg-surface">
        <table className="w-full min-w-[32rem] border-collapse text-left text-[15px]">
          <thead>
            <tr className="border-b border-line text-[13px] text-ink-3">
              <th scope="col" className="px-4 py-2 font-medium">Từ</th>
              <th scope="col" className="px-2 py-2 font-medium">Đến</th>
              <th scope="col" className="px-4 py-2 font-medium">Trao gì</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {handoffs.map((h) => (
              <tr key={h.from + h.to + h.what}>
                <th scope="row" className="whitespace-nowrap px-4 py-2 font-medium">{h.from}</th>
                <td className="px-2 py-2">{h.to}</td>
                <td className="px-4 py-2 text-ink-2">{h.what}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Section>
  )
}
