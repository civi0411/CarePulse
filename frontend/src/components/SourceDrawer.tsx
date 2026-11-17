import { X } from 'lucide-react'
import { useEffect, useRef } from 'react'
import { carePlanItems } from '../mock/carePlan'
import { orderLines } from '../mock/orders'
import { sourceById } from '../mock/sources'
import type { SourceKind } from '../types'

const kindLabel: Record<SourceKind, string> = {
  guideline: 'Khuyến cáo điều trị',
  'drug-data': 'Dữ liệu thuốc',
  insurance: 'Bảo hiểm y tế',
  'nursing-taxonomy': 'Thư viện điều dưỡng',
  handbook: 'Sổ tay điều dưỡng',
  record: 'Dữ liệu hồ sơ',
}

export function SourceDrawer({ sourceId, onClose }: { sourceId: string | null; onClose: () => void }) {
  const closeRef = useRef<HTMLButtonElement>(null)
  const source = sourceId ? sourceById(sourceId) : undefined

  useEffect(() => {
    if (!source) return
    closeRef.current?.focus()
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [source, onClose])

  if (!source) return null

  const usedInOrders = orderLines.filter(
    (l) =>
      l.sourceIds.includes(source.id) ||
      l.warnings.some((w) => w.sourceIds.includes(source.id)),
  )
  const usedInPlan = carePlanItems.filter((c) => c.sourceIds.includes(source.id))

  return (
    <div className="fixed inset-0 z-50">
      <button
        type="button"
        aria-label="Đóng ngăn nguồn"
        onClick={onClose}
        className="fade-in absolute inset-0 bg-ink/30"
      />
      <aside
        role="dialog"
        aria-modal="true"
        aria-labelledby="source-title"
        className="drawer-in absolute right-0 top-0 flex h-full w-full max-w-[420px] flex-col border-l border-line bg-surface shadow-[-8px_0_24px_-12px_rgba(26,29,33,0.25)]"
      >
        <div className="flex items-start justify-between gap-3 border-b border-line px-5 py-4">
          <div>
            <p className="text-[13px] font-medium text-ink-3">{kindLabel[source.kind]}</p>
            <h2 id="source-title" className="mt-0.5 text-base font-semibold leading-snug">
              {source.title}
            </h2>
          </div>
          <button
            ref={closeRef}
            type="button"
            onClick={onClose}
            aria-label="Đóng"
            className="rounded-md border border-line-strong p-1.5 text-ink hover:border-ink"
          >
            <X size={16} aria-hidden />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto px-5 py-4 text-[15px]">
          <section>
            <h3 className="text-sm font-semibold">Phần liên quan</h3>
            <p className="mt-1 text-ink-2">{source.locator}</p>
          </section>
          <section>
            <h3 className="text-sm font-semibold">Tóm tắt</h3>
            <p className="mt-1 text-ink-2">{source.summary}</p>
          </section>
          {(usedInOrders.length > 0 || usedInPlan.length > 0) && (
            <section>
              <h3 className="text-sm font-semibold">Được dùng cho</h3>
              <ul className="mt-1 space-y-1 text-ink-2">
                {usedInOrders.map((l) => (
                  <li key={l.id}>Y lệnh: {l.title}</li>
                ))}
                {usedInPlan.map((c) => (
                  <li key={c.id}>Kế hoạch điều dưỡng: {c.title}</li>
                ))}
              </ul>
            </section>
          )}
        </div>

        <p className="border-t border-line bg-sunken px-5 py-3 text-[13px] text-ink-3">
          Bản demo chỉ hiển thị tên tài liệu, phần liên quan và tóm tắt ngắn. Nội dung minh họa, chưa trích nguyên văn.
        </p>
      </aside>
    </div>
  )
}
