// Mảnh giao diện dùng chung cho luồng theo người bệnh. Màu chỉ mang nghĩa trạng thái và luôn kèm chữ / biểu tượng.
import { AlertTriangle, BookOpen, Check, CircleSlash, Info, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { ROLES, type RoleKey } from '../lib/roles'
import { ROLE_ORDER, STATUS_LABEL, type Finding, type OrderLine, type SheetStatus, type SourceBrief } from '../lib/ward'
import { cn } from '../lib/utils'

export const roleShort = (r: RoleKey) => ROLES.find((x) => x.key === r)?.short ?? r

// Chip nguồn: bấm để xem tên đầy đủ, văn bản, phạm vi. Không có trong danh mục nguồn → báo rõ.
export function Sources({ ids, all }: { ids: string[]; all: Record<string, SourceBrief> }) {
  const [open, setOpen] = useState<string | null>(null)
  if (!ids.length) return null
  const cur = open ? all[open] : null
  return (
    <div className="mt-1">
      <div className="flex flex-wrap gap-1">
        {ids.map((id) => {
          const s = all[id]
          return (
            <button key={id} type="button" onClick={() => setOpen(open === id ? null : id)} aria-expanded={open === id}
              className={cn('inline-flex max-w-full cursor-pointer items-center gap-1 rounded-md border px-1.5 py-0.5 text-[11.5px] transition-colors',
                open === id ? 'border-sky bg-accent-soft text-ink' : 'border-line bg-paper text-muted hover:border-line-2 hover:text-ink')}>
              <BookOpen className="size-3 shrink-0" aria-hidden />
              <span className="truncate">{s?.ref || s?.title || id}</span>
            </button>
          )
        })}
      </div>
      {cur && (
        <div className="mt-1.5 rounded-lg border border-line bg-paper px-3 py-2 text-[13px]">
          <b className="text-ink">{cur.title}</b>
          {cur.known ? (
            <span className="block text-muted">{[cur.issuer, cur.ref, cur.year].filter(Boolean).join(' · ')}{cur.scope && <><br />Phạm vi: {cur.scope}</>}
              <br />Quyền truy cập: {cur.access === 'open' ? 'công khai' : cur.access || 'chưa ghi trong danh mục'} · Link, ngày lấy: chưa có trong danh mục nguồn</span>
          ) : <span className="block text-danger">Mã nguồn không có trong danh mục nguồn (knowledge/sources.yaml)</span>}
          <span className="code block">{cur.id}</span>
        </div>
      )}
    </div>
  )
}

export function SheetBadge({ status }: { status: SheetStatus }) {
  const cls = status === 'official' ? 'bg-ok-soft text-ok' : status === 'degraded' ? 'bg-warn-soft text-warn' : 'bg-soft text-ink-2'
  const Icon = status === 'official' ? ShieldCheck : status === 'degraded' ? CircleSlash : Info
  return <span className={cn('inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[12px] font-semibold', cls)}><Icon className="size-3.5" aria-hidden />{STATUS_LABEL[status]}</span>
}

export function SafetyBadge({ status }: { status: 'ok' | 'warning' | 'blocked' }) {
  if (status === 'blocked') return <span className="inline-flex items-center gap-1 rounded-full bg-danger px-2 py-0.5 text-[12px] font-bold text-white"><CircleSlash className="size-3.5" aria-hidden />Bị chặn</span>
  if (status === 'warning') return <span className="inline-flex items-center gap-1 rounded-full bg-warn-soft px-2 py-0.5 text-[12px] font-semibold text-warn"><AlertTriangle className="size-3.5" aria-hidden />Cảnh báo</span>
  return <span className="inline-flex items-center gap-1 rounded-full bg-ok-soft px-2 py-0.5 text-[12px] font-semibold text-ok"><Check className="size-3.5" aria-hidden />Đã soát</span>
}

export function FindingRow({ f, all }: { f: Finding; all: Record<string, SourceBrief> }) {
  const tone = f.level === 'block' ? 'border-danger/40 bg-danger-soft' : f.level === 'warning' ? 'border-warn/30 bg-warn-soft' : 'border-line bg-paper'
  const Icon = f.level === 'block' ? CircleSlash : f.level === 'warning' ? AlertTriangle : Info
  const label = f.level === 'block' ? 'Chặn' : f.level === 'warning' ? 'Cảnh báo' : 'Lưu ý'
  return (
    <li className={cn('rounded-lg border px-3 py-2 text-[13.5px]', tone)}>
      <div className={cn('flex items-start gap-1.5 font-semibold', f.level === 'block' ? 'text-danger' : f.level === 'warning' ? 'text-warn' : 'text-ink')}>
        <Icon className="mt-0.5 size-4 shrink-0" aria-hidden /><span><span className="sr-only">{label}: </span>{f.title}</span>
      </div>
      {f.text && <p className="m-0 mt-0.5 text-ink-2">{f.text}</p>}
      {f.action && <p className="m-0 mt-0.5"><b>Xử trí:</b> {f.action}</p>}
      <Sources ids={f.sources} all={all} />
    </li>
  )
}

// Ba ô xác nhận của một dòng: vai nào đã xác nhận, vai nào chưa (có chữ, không chỉ màu)
export function ConfirmPills({ confirm, me }: { confirm: OrderLine['confirm']; me: RoleKey }) {
  return (
    <ul className="m-0 flex list-none flex-wrap gap-1 p-0" aria-label="Xác nhận của ba vai">
      {ROLE_ORDER.map((r) => (
        <li key={r} className={cn('inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[12px]',
          confirm[r] ? 'border-ok/30 bg-ok-soft text-ok' : 'border-line bg-card text-muted', r === me && 'ring-1 ring-sky')}>
          {confirm[r] ? <Check className="size-3" aria-hidden /> : <span className="size-2 rounded-full border border-current" aria-hidden />}
          {roleShort(r)}<span className="sr-only">{confirm[r] ? ' đã xác nhận' : ' chưa xác nhận'}</span>
        </li>
      ))}
    </ul>
  )
}

export function Progress({ done, total }: { done: number; total: number }) {
  const pct = total ? Math.round((done / total) * 100) : 0
  return (
    <div className="flex items-center gap-2 text-[12.5px] text-muted">
      <div className="h-1.5 w-24 overflow-hidden rounded-full bg-soft-2" aria-hidden><div className="h-full rounded-full bg-ok transition-[width]" style={{ width: `${pct}%` }} /></div>
      {done}/{total} dòng đủ ba xác nhận
    </div>
  )
}

export function ErrorNote({ msg, onClose }: { msg: string | null; onClose: () => void }) {
  if (!msg) return null
  return (
    <div role="alert" className="flex items-start justify-between gap-2 rounded-lg bg-danger-soft px-3 py-2 text-[13.5px] text-danger">
      <span>{msg}</span><button type="button" className="link-btn !text-danger" onClick={onClose}>Đóng</button>
    </div>
  )
}

export const fmtTime = (iso: string) => {
  try { return new Date(iso).toLocaleString('vi-VN', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit' }) } catch { return iso }
}
