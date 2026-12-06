// Lịch sử thao tác trên một hồ sơ: sự kiện máy chủ (Event Store) + lượt dùng trợ lý trong phiên (RAM).
import { Bot, ClipboardList, Eye, FileText, History, RefreshCw, Settings2 } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { describe, onActivity, sessionItems, type ActivityGroup, type ActivityItem } from '../lib/activity'
import { ward } from '../lib/ward'
import { cn } from '../lib/utils'
import { onSheet } from './live'

const GROUPS: { key: ActivityGroup | 'all'; label: string }[] = [
  { key: 'all', label: 'Tất cả' }, { key: 'orders', label: 'Y lệnh' }, { key: 'plan', label: 'Kế hoạch' },
  { key: 'chat', label: 'Trợ lý' }, { key: 'record', label: 'Mở hồ sơ' },
]
const ICON: Record<ActivityGroup, typeof History> = { record: Eye, orders: FileText, plan: ClipboardList, chat: Bot, system: Settings2 }
const MOD: Record<ActivityGroup, number | undefined> = { record: 1, orders: 3, plan: 2, chat: undefined, system: undefined }

const time = (iso: string) => {
  const d = new Date(iso)
  return { hm: d.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }), day: d.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' }) }
}

export function useActivity(cid: string) {
  const [server, setServer] = useState<ActivityItem[] | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [tick, setTick] = useState(0)
  const load = useCallback(() => {
    ward.activity(cid).then((evs) => { setServer(evs.map(describe)); setErr(null) }).catch(() => setErr('Không tải được lịch sử thao tác'))
  }, [cid])
  useEffect(() => {
    load()
    const offA = onActivity((id) => { if (id === cid || id === '*') { setTick((t) => t + 1); load() } })
    const offS = onSheet((id) => { if (id === cid) load() })
    // Thao tác của vai khác (máy khác) cũng hiện ra: tải lại định kỳ khi tab đang mở
    const t = setInterval(() => { if (document.visibilityState === 'visible') load() }, 15_000)
    return () => { offA(); offS(); clearInterval(t) }
  }, [cid, load])
  const items = useMemo(() => [...(server ?? []), ...sessionItems(cid)].sort((a, b) => b.at.localeCompare(a.at)), [server, cid, tick])
  return { items, loading: server === null && !err, err, reload: load }
}

export function ActivityList({ items, limit }: { items: ActivityItem[]; limit?: number }) {
  const shown = limit ? items.slice(0, limit) : items
  if (!shown.length) return <p className="note m-0 py-2">Chưa có thao tác nào trên hồ sơ này.</p>
  let lastDay = ''
  return (
    <ol className="activity m-0 list-none p-0">
      {shown.map((it) => {
        const { hm, day } = time(it.at)
        const showDay = day !== lastDay
        lastDay = day
        const Icon = ICON[it.group]
        return (
          <li key={it.id} data-mod={MOD[it.group]}>
            {showDay && !limit && <div className="activity-day">{day}</div>}
            <div className="activity-row">
              <span className="activity-dot" aria-hidden><Icon className="size-3.5" /></span>
              <div className="min-w-0 flex-1">
                <p className="m-0 text-[13.5px] leading-snug text-ink">{it.title}</p>
                <p className="m-0 text-[12px] text-muted">
                  <time dateTime={it.at}>{hm}{limit ? ` · ${day}` : ''}</time> · {it.actor}
                  {it.session && <span className="ml-1 rounded bg-soft px-1 text-[11px]">trong phiên, không lưu</span>}
                </p>
              </div>
            </div>
          </li>
        )
      })}
    </ol>
  )
}

export function Activity({ cid }: { cid: string }) {
  const { items, loading, err, reload } = useActivity(cid)
  const [g, setG] = useState<ActivityGroup | 'all'>('all')
  const list = g === 'all' ? items : items.filter((i) => i.group === g)
  return (
    <section className="rounded-2xl border border-line bg-card p-4 shadow-[var(--shadow-1)]">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <h2 className="m-0 flex items-center gap-1.5 font-display text-[16px] font-bold"><History className="size-4" aria-hidden />Lịch sử thao tác</h2>
        <span className="code">{items.length} mục</span>
        <button type="button" className="ghost ml-auto inline-flex items-center gap-1" onClick={reload}><RefreshCw className="size-3.5" aria-hidden />Tải lại</button>
      </div>
      <div className="mb-3 flex flex-wrap gap-1.5" role="radiogroup" aria-label="Lọc theo loại thao tác">
        {GROUPS.map((x) => {
          const n = x.key === 'all' ? items.length : items.filter((i) => i.group === x.key).length
          return (
            <button key={x.key} type="button" role="radio" aria-checked={g === x.key} onClick={() => setG(x.key)}
              className={cn('ghost', g === x.key && '!border-ink !bg-ink !text-bg')}>{x.label} <span className="opacity-70">{n}</span></button>
          )
        })}
      </div>
      {err && <p className="note m-0 text-danger">{err}</p>}
      {loading ? <p className="note m-0">Đang tải lịch sử…</p> : <ActivityList items={list} />}
      <p className="note mt-3 mb-0">Thao tác trên hồ sơ lấy từ nhật ký chỉ ghi thêm của máy chủ: chỉ có mã dòng, phiên bản, số đếm, không có nội dung góp ý hay lý do sửa.
        Lượt hỏi trợ lý chỉ giữ trong phiên này và chỉ ghi loại công cụ đã dùng, không ghi câu hỏi.</p>
    </section>
  )
}
