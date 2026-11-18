// Nút "Gắn ca" cạnh ô chat: chọn một ca (dữ liệu minh họa) làm ngữ cảnh. Không gắn thì chat là kiến thức chung.
import { UserRoundPlus } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { RoleKey } from '../lib/roles'
import type { CaseListItem } from '../lib/ward'
import { cn } from '../lib/utils'
import { ContextBar } from './ContextBar'

// demoPick: mẫu hướng dẫn đang "bấm hộ" người dùng → mở danh sách và đánh dấu ca sắp chọn
export function CaseContext({ cases, current, role, showActions, onAttach, onClear, onAsk, demoPick, flash }: {
  cases: CaseListItem[] | null; current: CaseListItem | null; role: RoleKey; showActions: boolean
  onAttach: (id: string) => void; onClear: () => void; onAsk: (q: string) => void; demoPick?: string | null; flash?: boolean
}) {
  const [userOpen, setOpen] = useState(false)
  const open = userOpen || !!demoPick
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const off = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !box.current?.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', off)
    document.addEventListener('keydown', off)
    return () => { document.removeEventListener('mousedown', off); document.removeEventListener('keydown', off) }
  }, [open])

  if (current) return <div className={flash ? 'demo-flash' : undefined}><ContextBar c={current} role={role} showActions={showActions} onAsk={onAsk} onClear={onClear} /></div>
  return (
    <div ref={box} className="relative mb-2 flex items-center gap-2 text-[13px]">
      <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-haspopup="listbox"
        className={cn('inline-flex cursor-pointer items-center gap-1.5 rounded-full border border-dashed border-line-2 bg-card px-3 py-1 text-muted transition-colors hover:border-ink hover:text-ink',
          demoPick && 'demo-flash !border-ink text-ink')}>
        <UserRoundPlus className="size-3.5" aria-hidden />Gắn ca bệnh
      </button>
      <span className="text-[12px] text-muted">Đang hỏi kiến thức chung</span>
      {open && (
        <div role="listbox" aria-label="Chọn ca làm ngữ cảnh"
          className="absolute bottom-full left-0 z-30 mb-2 grid w-[min(380px,calc(100vw-32px))] gap-1 rounded-2xl border border-line bg-card p-2 shadow-[var(--shadow-2)]">
          <p className="m-0 px-2 pt-1 pb-0.5 text-[12px] font-semibold text-muted">Chọn ca (dữ liệu minh họa) · chat chỉ gửi mã ca</p>
          {!cases && <p className="m-0 px-2 py-1 text-muted">Đang tải…</p>}
          {cases?.map((c) => {
            const dx = c.diagnoses.find((d) => d.primary) ?? c.diagnoses[0]
            return (
              <button key={c.id} type="button" role="option" aria-selected={false} onClick={() => { onAttach(c.id); setOpen(false) }}
                className={cn('flex cursor-pointer flex-col rounded-xl px-2.5 py-2 text-left hover:bg-soft', demoPick === c.id && 'bg-soft ring-2 ring-sky')}>
                <span className="font-semibold text-ink">{c.label} · {c.room} {c.bed}
                  {c.allergies.length > 0 && <span className="ml-1.5 rounded bg-danger-soft px-1 text-[11px] text-danger">Dị ứng</span>}</span>
                <span className="text-[12.5px] text-muted">{c.sex}, {c.age} tuổi · N{c.treatmentDay} · <span className="code">{dx.icd10}</span> {dx.title.split(' (')[0]}</span>
              </button>
            )
          })}
        </div>
      )}
    </div>
  )
}
