// Luồng tuần tự đơn giản: 1 Chọn vai → 2 Chọn phạm vi → 3 Hỏi. Mỗi bước một quyết định, đổi lại được bất kỳ lúc nào.
import { Check, FlaskConical, Pill, Stethoscope, UserRound } from 'lucide-react'
import { ROLES, type RoleKey, type Scope } from '../lib/roles'
import { cn } from '../lib/utils'

const ICON = { nurse: UserRound, doctor_order: Stethoscope, doctor_drug: Pill } as const

export function Stepper({ role, scope, onStep }: { role: RoleKey | null; scope: Scope | null; onStep: (s: 1 | 2) => void }) {
  const r = ROLES.find((x) => x.key === role)
  const steps = [
    { n: 1, label: 'Vai', value: r?.short, done: !!role },
    { n: 2, label: 'Phạm vi', value: scope === 'general' ? 'Kiến thức chung' : undefined, done: !!scope },
    { n: 3, label: 'Hỏi', value: undefined, done: false },
  ]
  const now = !role ? 1 : !scope ? 2 : 3
  return (
    <nav aria-label="Các bước" className="border-b border-line bg-card/60 px-3 py-1.5 sm:px-4">
      <ol className="mx-auto flex max-w-[820px] list-none items-center gap-1 p-0 text-[13px]">
        {steps.map((s, i) => (
          <li key={s.n} className="flex min-w-0 items-center gap-1">
            {i > 0 && <span className="mx-1 h-px w-4 flex-none bg-line-2 sm:w-8" aria-hidden />}
            <button
              type="button" disabled={s.n === 3 || (s.n === 2 && !role)}
              onClick={() => s.n < 3 && onStep(s.n as 1 | 2)}
              aria-current={now === s.n ? 'step' : undefined}
              className={cn('flex min-w-0 items-center gap-1.5 rounded-full px-2 py-1 enabled:cursor-pointer enabled:hover:bg-soft',
                now === s.n ? 'font-semibold text-ink' : 'text-muted')}
            >
              <span className={cn('grid size-5 flex-none place-items-center rounded-full text-[11px] font-bold',
                s.done ? 'bg-ok text-white' : now === s.n ? 'bg-ink text-bg' : 'bg-line-2 text-muted')}>
                {s.done ? <Check className="size-3" aria-label="xong" /> : s.n}
              </span>
              <span className="truncate">{s.label}{s.value && <span className="hidden font-normal text-muted sm:inline">: {s.value}</span>}</span>
            </button>
          </li>
        ))}
      </ol>
    </nav>
  )
}

function Card({ active, onClick, icon: Icon, title, desc, disabled, badge }: {
  active?: boolean; onClick: () => void; icon: typeof Pill; title: string; desc: string; disabled?: boolean; badge?: string
}) {
  return (
    <button type="button" onClick={onClick} disabled={disabled} aria-pressed={active}
      className={cn('flex w-full items-start gap-3 rounded-2xl border-[1.5px] bg-card p-4 text-left transition-colors',
        'enabled:cursor-pointer enabled:hover:border-sky disabled:opacity-60', active ? 'border-sky' : 'border-line')}>
      <span className="grid size-10 flex-none place-items-center rounded-xl bg-soft text-ink"><Icon className="size-5" aria-hidden /></span>
      <span className="min-w-0">
        <span className="flex flex-wrap items-center gap-2 font-semibold text-ink">{title}
          {badge && <span className="rounded-md bg-warn-soft px-1.5 py-0.5 text-[11.5px] font-medium text-warn">{badge}</span>}
        </span>
        <span className="mt-0.5 block text-[14px] text-muted">{desc}</span>
      </span>
    </button>
  )
}

export function RolePick({ value, onPick }: { value: RoleKey | null; onPick: (r: RoleKey) => void }) {
  return (
    <section className="mx-auto w-full max-w-[640px] px-4 py-6 sm:py-10">
      <p className="text-[13px] font-semibold text-muted">Bước 1/3</p>
      <h1 className="mt-1 mb-1 font-display text-[26px] font-bold tracking-tight">Bạn đang làm việc với vai nào?</h1>
      <p className="mb-5 text-muted">Trợ lý gợi ý câu hỏi và công cụ theo vai. Đổi vai bất kỳ lúc nào ở thanh bước phía trên.</p>
      <div className="grid gap-3">
        {ROLES.map((r) => <Card key={r.key} active={value === r.key} onClick={() => onPick(r.key)} icon={ICON[r.key]} title={r.label} desc={r.desc} />)}
      </div>
    </section>
  )
}

export function ScopePick({ value, onPick }: { value: Scope | null; onPick: (s: Scope) => void }) {
  return (
    <section className="mx-auto w-full max-w-[640px] px-4 py-6 sm:py-10">
      <p className="text-[13px] font-semibold text-muted">Bước 2/3</p>
      <h1 className="mt-1 mb-1 font-display text-[26px] font-bold tracking-tight">Hỏi trong phạm vi nào?</h1>
      <p className="mb-5 text-muted">Câu hỏi luôn được che định danh trước khi xử lý và không được lưu lại.</p>
      <div className="grid gap-3">
        <Card active={value === 'general'} onClick={() => onPick('general')} icon={FlaskConical}
          title="Kiến thức chung" desc="Hỏi quy trình, khuyến cáo, thuốc. Không gắn với người bệnh cụ thể." />
        <Card onClick={() => onPick('visit')} icon={UserRound} disabled badge="Chưa mở"
          title="Theo visit" desc="Hỏi theo hồ sơ một lần khám. Chưa nối hồ sơ bệnh án (PRD F2 chưa chốt)." />
      </div>
    </section>
  )
}
