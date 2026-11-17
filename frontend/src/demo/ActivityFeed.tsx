import { orderLines } from '../mock/orders'
import { roleLabel } from '../mock/roles'
import type { Note } from '../lib/review'

export function ActivityFeed({ notes }: { notes: Note[] }) {
  const title = (id: string) => orderLines.find((l) => l.id === id)?.title ?? id
  const items = [...notes].reverse()
  return (
    <section aria-label="Nhật ký hoạt động" className="rounded-lg border border-line bg-surface">
      <h3 className="border-b border-line px-4 py-2.5 text-sm font-semibold">Nhật ký hoạt động</h3>
      {items.length === 0 ? (
        <p className="px-4 py-3 text-[14px] text-ink-3">Chưa có góp ý hay chỉnh sửa nào.</p>
      ) : (
        <ul className="max-h-72 divide-y divide-line overflow-y-auto">
          {items.map((n) => (
            <li key={n.id} className="px-4 py-2.5 text-[14px]">
              <p className="text-[12px] text-ink-3">
                <span className="tnum">{n.time}</span> · {roleLabel[n.role]} · {title(n.lineId)}
                {n.kind === 'comment' ? ` · góp ý v${n.version}` : n.kind === 'edit' ? ' · sửa dòng' : ' · đặt lại'}
              </p>
              <p className="mt-0.5">{n.text}</p>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
