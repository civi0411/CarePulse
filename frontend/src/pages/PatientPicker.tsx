// Trang 1 · Chọn người bệnh. Tìm theo buồng, giường, mã ICD-10, chẩn đoán, dị ứng, thuốc đang dùng; lọc theo việc cần làm.
// Chọn một ca → trang hồ sơ, trợ lý nhận ngữ cảnh ca đó (chỉ gửi mã ca). Hoặc hỏi kiến thức chung, không gắn người bệnh.
// Danh sách chỉ giữ trong bộ nhớ; ô tìm kiếm không lưu xuống trình duyệt.
import { AlertOctagon, ArrowRight, BookOpenCheck, CircleSlash, ClipboardList, Search, Workflow } from 'lucide-react'
import { useMemo, useRef, useState } from 'react'
import { Duck } from '../components/Decor'
import { roleOf, type RoleKey } from '../lib/roles'
import { STATUS_LABEL, signerOf, type CaseListItem } from '../lib/ward'
import { cn } from '../lib/utils'
import { Progress } from '../ward/bits'

// Số dòng còn chờ vai này ký. Điều dưỡng không ký y lệnh nên luôn là 0.
const mineLeft = (c: CaseListItem, r: RoleKey) => {
  const s = signerOf(r)
  return s && c.orders.lines ? c.orders.lines - (c.orders.confirmed[s] ?? 0) : 0
}

type Filter = 'all' | 'mine' | 'outpatient' | 'blocked' | 'allergy' | 'plan' | 'requests' | 'discharged'
const FILTERS: { key: Filter; label: string; test: (c: CaseListItem, r: RoleKey) => boolean }[] = [
  { key: 'all', label: 'Tất cả', test: () => true },
  { key: 'mine', label: 'Chờ vai tôi xác nhận', test: (c, r) => mineLeft(c, r) > 0 },
  { key: 'outpatient', label: 'Ngoại trú (TT 52)', test: (c) => !c.bed || c.bed === 'Ngoại trú' || c.room.toLowerCase().includes('khám') },
  { key: 'blocked', label: 'Có dòng bị chặn', test: (c) => c.orders.blocked > 0 },
  { key: 'allergy', label: 'Có dị ứng', test: (c) => c.allergies.length > 0 },
  { key: 'plan', label: 'Chưa lập kế hoạch ĐD', test: (c) => c.plan === 'none' },
  { key: 'requests', label: 'Có đề nghị chờ', test: (c) => c.openRequests > 0 },
  { key: 'discharged', label: 'Đã ra viện', test: (c) => !!c.dischargedAt },
]

const fold = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').toLowerCase()
const haystack = (c: CaseListItem) => fold([c.label, c.patientId, c.room, c.bed, c.sex, `${c.age}`, `N${c.treatmentDay}`, ...c.allergies,
  ...c.diagnoses.flatMap((d) => [d.icd10, d.title])].join(' '))

function PatientCard({ c, role, onOpen, highlight }: { c: CaseListItem; role: RoleKey; onOpen: () => void; highlight?: boolean }) {
  const dx = c.diagnoses.find((d) => d.primary) ?? c.diagnoses[0]
  const others = c.diagnoses.filter((d) => d !== dx)
  const o = c.orders
  const left = mineLeft(c, role)
  return (
    <li>
      <button type="button" onClick={onOpen} data-case={c.id}
        className={cn('pcard', highlight && 'demo-flash ring-2 ring-sky', o.blocked > 0 && 'is-blocked')}>
        <div className="flex items-start gap-2">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
              <b className="font-display text-[17px] leading-tight">{c.label}</b>
              <span className="code !text-[12.5px]">{c.patientId}</span>
              <span className="code !text-[12.5px]">{c.room} · {c.bed}</span>
            </div>
            <p className="m-0 text-[13px] text-muted">{c.sex}, {c.age} tuổi · ngày điều trị {c.treatmentDay}</p>
          </div>
          <ArrowRight className="pcard-go mt-1 size-4 shrink-0 text-muted" aria-hidden />
        </div>
        <p className="m-0 mt-2 text-[14px] leading-snug"><span className="code mr-1 !text-ink-2">{dx.icd10}</span>{dx.title.split(' (')[0]}
          {dx.known === false && <span className="ml-1.5 rounded bg-soft px-1.5 text-[11.5px] text-muted">mã chưa có trong danh mục ICD-10</span>}</p>
        {others.length > 0 && <p className="m-0 text-[12.5px] text-muted">Kèm: {others.map((d) => `${d.icd10} ${d.title.split(' (')[0]}`).join('; ')}</p>}
        <div className="mt-2.5 mb-2.5 flex flex-wrap gap-1.5">
          {(!c.bed || c.bed === 'Ngoại trú' || c.room.toLowerCase().includes('khám')) && (
            <span className="rounded-full bg-sky-500/15 text-sky-700 px-2.5 py-0.5 text-[11.5px] font-bold border border-sky-500/30">
              Ngoại trú (TT 52)
            </span>
          )}
          {c.dischargedAt && (
            <span className="rounded-full bg-soft px-2.5 py-0.5 text-[11.5px] font-semibold text-ink-2 border border-line">
              Đã ra viện
            </span>
          )}
          {c.allergies.length > 0 && (
            <span className="inline-flex items-center gap-1 rounded-full bg-danger-soft px-2.5 py-0.5 text-[11.5px] font-bold text-danger border border-danger/30">
              <AlertOctagon className="size-3" aria-hidden /> Dị ứng: {c.allergies.join(', ')}
            </span>
          )}
          <span className={cn('rounded-full px-2.5 py-0.5 text-[11.5px] font-semibold border', o.status === 'official' ? 'bg-ok-soft text-ok border-ok/30' : o.status === 'degraded' || c.mode === 'manual' ? 'bg-warn-soft text-warn border-warn/30' : 'bg-soft text-ink-2 border-line')}>
            Y lệnh: {c.mode === 'manual' && o.status !== 'official' ? 'Bác sĩ tự kê' : STATUS_LABEL[o.status]}
          </span>
          {o.blocked > 0 && (
            <span className="inline-flex items-center gap-1 rounded-full bg-danger px-2.5 py-0.5 text-[11.5px] font-bold text-white shadow-xs">
              <CircleSlash className="size-3" aria-hidden /> {o.blocked} dòng bị chặn
            </span>
          )}
          {o.warnings > 0 && (
            <span className="rounded-full bg-warn-soft px-2 py-0.5 text-[11.5px] font-semibold text-warn border border-warn/30">
              {o.warnings} cảnh báo
            </span>
          )}
          <span className={cn('inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11.5px] border', c.plan === 'saved' ? 'bg-[var(--mint-soft)] text-[var(--mint-ink)] border-[var(--mint-soft)] font-medium' : 'bg-soft text-muted border-line')}>
            <ClipboardList className="size-3" aria-hidden />
            {c.plan === 'saved' ? 'Hồ sơ ĐD: Đã lập' : 'Hồ sơ ĐD: Chưa lập'}
          </span>
          {c.openRequests > 0 && (
            <span className="inline-flex items-center gap-1 rounded-full bg-[var(--mint-soft)] px-2 py-0.5 text-[11.5px] text-[var(--mint-ink)] font-semibold border border-[var(--mint-soft)]">
              <Workflow className="size-3" aria-hidden /> {c.openRequests} đề nghị
            </span>
          )}
        </div>
        <div className="mt-auto flex flex-wrap items-center justify-between gap-2 border-t border-dashed border-line-2 pt-2">
          {o.lines ? <Progress done={o.fullyConfirmed} total={o.lines} /> : <span className="text-[12.5px] text-muted">Chưa có dòng y lệnh</span>}
          {left > 0 && <span className="rounded-full bg-[var(--sky-soft)] px-2 py-0.5 text-[12px] font-semibold text-[var(--sky-ink)]">Việc của bạn: {left} dòng</span>}
        </div>
      </button>
    </li>
  )
}

export function PatientPicker({ cases, role, onOpen, onGeneral, demoPick }: {
  cases: CaseListItem[] | null; role: RoleKey; onOpen: (id: string) => void; onGeneral: () => void; demoPick?: string | null
}) {
  const [q, setQ] = useState('')
  const [f, setF] = useState<Filter>('all')
  const input = useRef<HTMLInputElement>(null)
  const r = roleOf(role)
  const list = useMemo(() => {
    const words = fold(q).split(/\s+/).filter(Boolean)
    const test = FILTERS.find((x) => x.key === f)!.test
    return (cases ?? []).filter((c) => test(c, role) && words.every((w) => haystack(c).includes(w)))
  }, [cases, q, f, role])

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto grid w-full max-w-[1080px] gap-4 px-4 pt-6 pb-10">
        <section className="picker-hero">
          <span className="picker-duck" aria-hidden><Duck size={40} /></span>
          <div className="min-w-0">
            <h1 className="m-0 font-display text-[clamp(24px,3.4vw,34px)] leading-[1.1] font-extrabold tracking-[-0.03em]">Chào {r.short}, <mark>chọn người bệnh</mark> để bắt đầu</h1>
            <p className="m-0 mt-1.5 max-w-[60ch] text-[14.5px] text-ink-2">Trợ lý sẽ đọc hồ sơ của người bệnh đã chọn: y lệnh, xét nghiệm, kế hoạch chăm sóc. Mọi câu trả lời có nguồn, người làm chuyên môn quyết định cuối.</p>
          </div>
        </section>

        <div className="grid gap-2">
          <label className="relative block">
            <span className="sr-only">Tìm người bệnh</span>
            <Search className="pointer-events-none absolute top-1/2 left-3.5 size-4.5 -translate-y-1/2 text-muted" aria-hidden />
            <input ref={input} type="search" value={q} onChange={(e) => setQ(e.target.value)} autoComplete="off" spellCheck={false}
              onKeyDown={(e) => { if (e.key === 'Enter' && list[0]) onOpen(list[0].id) }}
              placeholder="Tìm theo mã người bệnh, buồng, giường, mã ICD-10, chẩn đoán, dị ứng…"
              className="h-12 w-full rounded-2xl border-[1.5px] border-line-2 bg-card pr-4 pl-10 text-base shadow-[var(--shadow-1)] outline-none focus:border-sky" />
          </label>
          <div className="flex gap-1.5 overflow-x-auto pb-1" role="radiogroup" aria-label="Lọc danh sách">
            {FILTERS.map((x) => {
              const n = (cases ?? []).filter((c) => x.test(c, role)).length
              return (
                <button key={x.key} type="button" role="radio" aria-checked={f === x.key} onClick={() => setF(x.key)}
                  className={cn('ghost flex-none whitespace-nowrap', f === x.key && '!border-ink !bg-ink !text-bg')}>{x.label} <span className="opacity-70">{n}</span></button>
              )
            })}
          </div>
        </div>

        <div className="flex items-baseline justify-between gap-2">
          <h2 className="m-0 font-display text-[16px] font-bold">Người bệnh nội trú · khoa Nội <span className="text-[13px] font-normal text-muted">({list.length}/{cases?.length ?? 0})</span></h2>
          <span className="text-[12px] text-muted">Nguồn: data/patients · tên hiển thị viết tắt</span>
        </div>

        {!cases && <p className="note m-0">Đang tải danh sách…</p>}
        {cases && !list.length && (
          <div className="rounded-2xl border border-dashed border-line-2 px-4 py-8 text-center text-muted">
            Không có người bệnh khớp. <button type="button" className="link-btn" onClick={() => { setQ(''); setF('all'); input.current?.focus() }}>Xóa bộ lọc</button>
          </div>
        )}
        <ul className="m-0 grid list-none gap-3 p-0 sm:grid-cols-2 lg:grid-cols-3">
          {list.map((c) => <PatientCard key={c.id} c={c} role={role} onOpen={() => onOpen(c.id)} highlight={demoPick === c.id} />)}
        </ul>

        <button type="button" onClick={onGeneral} className="general-card" data-mod="1">
          <span className="demo-ico"><BookOpenCheck className="size-[18px]" aria-hidden /></span>
          <span className="min-w-0 flex-1 text-left">
            <b className="block text-[15px]">Hỏi kiến thức chung</b>
            <span className="block text-[13px] text-muted">Tra quy trình, căn cứ khuyến cáo, tương tác thuốc… không gắn người bệnh nào.</span>
          </span>
          <ArrowRight className="size-4 shrink-0 text-muted" aria-hidden />
        </button>
      </div>
    </div>
  )
}
