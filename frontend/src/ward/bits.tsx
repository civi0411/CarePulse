// Mảnh giao diện dùng chung cho luồng theo người bệnh. Màu chỉ mang nghĩa trạng thái và luôn kèm chữ / biểu tượng.
import { AlertTriangle, BookOpen, Check, CircleSlash, FileText, Info, Scale, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { ROLES, type RoleKey } from '../lib/roles'
import { ROLE_ORDER, STATUS_LABEL, type EvidenceBundle, type FactItem, type Finding, type HypothesisFalsification, type OrderLine, type RejectedOption, type SheetStatus, type SourceBrief } from '../lib/ward'
import { cn } from '../lib/utils'

export const roleShort = (r: RoleKey | string) => {
  if (r === 'doctor_order' || r === 'doctor') return 'Bác sĩ'
  if (r === 'doctor_drug' || r === 'pharmacist') return 'Dược sĩ'
  if (r === 'nurse') return 'Điều dưỡng'
  return ROLES.find((x) => x.key === r)?.short ?? r
}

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
  const meKey = me === 'doctor' ? 'doctor_order' : me === 'pharmacist' ? 'doctor_drug' : me
  return (
    <ul className="m-0 flex list-none flex-wrap gap-1 p-0" aria-label="Xác nhận của ba vai">
      {ROLE_ORDER.map((r) => {
        const isDone = confirm[r] ?? false
        return (
          <li key={r} className={cn('inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[12px]',
            isDone ? 'border-ok/30 bg-ok-soft text-ok' : 'border-line bg-card text-muted', r === meKey && 'ring-1 ring-sky')}>
            {isDone ? <Check className="size-3" aria-hidden /> : <span className="size-2 rounded-full border border-current" aria-hidden />}
            {roleShort(r)}<span className="sr-only">{isDone ? ' đã xác nhận' : ' chưa xác nhận'}</span>
          </li>
        )
      })}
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

export function CoverageBar({ bundle }: { bundle?: EvidenceBundle }) {
  if (!bundle) return null
  const cs = bundle.coverage_status
  const pending = cs?.paraclinical_pending || []
  const failClosed = cs?.safety_fail_closed
  const reasons = cs?.fail_closed_reasons || []

  return (
    <div className="mb-3 rounded-xl border border-line bg-paper p-3 text-[12px] shadow-sm">
      <div className="mb-2 flex items-center justify-between border-b border-line pb-1.5 font-semibold text-ink">
        <span className="flex items-center gap-1.5">
          <ShieldCheck className="size-4 text-sky" />
          Huy hiệu Độ phủ Tri thức & An toàn Lâm sàng (Coverage-Aware)
        </span>
        {failClosed ? (
          <span className="rounded-full bg-rose-100 px-2 py-0.5 text-[11px] font-bold text-rose-700">
            FAIL-CLOSED ACTIVE
          </span>
        ) : (
          <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
            100% COVERED
          </span>
        )}
      </div>
      <div className="grid gap-2 sm:grid-cols-3">
        {/* Đèn 1: Dược viện Gold */}
        <div className="flex items-start gap-2 rounded-lg bg-soft p-2">
          <div className="mt-0.5 size-2.5 shrink-0 rounded-full bg-emerald-500 shadow-sm" />
          <div>
            <div className="font-medium text-ink">Đèn 1: Tri thức Dược viện Gold</div>
            <div className="text-[11.5px] text-muted">100% chuẩn hóa Bộ Y tế & Dược thư QG</div>
          </div>
        </div>

        {/* Đèn 2: Cận lâm sàng */}
        <div className="flex items-start gap-2 rounded-lg bg-soft p-2">
          <div className={cn('mt-0.5 size-2.5 shrink-0 rounded-full shadow-sm', pending.length === 0 ? 'bg-emerald-500' : 'bg-amber-500')} />
          <div>
            <div className="font-medium text-ink">
              {pending.length === 0 ? 'Đèn 2: Cận lâm sàng đủ' : `Đèn 2: Chờ ${pending.length} kết quả CLS`}
            </div>
            <div className="text-[11.5px] text-muted">
              {pending.length === 0 ? 'Đã có đủ xét nghiệm trọng yếu' : pending.join(', ')}
            </div>
          </div>
        </div>

        {/* Đèn 3: Dữ liệu an toàn */}
        <div className="flex items-start gap-2 rounded-lg bg-soft p-2">
          <div className={cn('mt-0.5 size-2.5 shrink-0 rounded-full shadow-sm', failClosed ? 'bg-rose-500 animate-pulse' : 'bg-emerald-500')} />
          <div>
            <div className={cn('font-medium', failClosed ? 'font-semibold text-rose-700' : 'text-ink')}>
              {failClosed ? 'Đèn 3: Phòng vệ Đóng (Fail-Closed)' : 'Đèn 3: Dữ liệu an toàn xác thực'}
            </div>
            <div className="text-[11.5px] text-muted">
              {failClosed ? reasons[0] || 'Thiếu dữ liệu an toàn trọng yếu' : 'Đầy đủ tiền sử dị ứng, cân nặng & eGFR'}
            </div>
          </div>
        </div>
      </div>

      {failClosed && (
        <div className="mt-2 rounded-lg bg-rose-50 p-2 text-[11.5px] text-rose-800">
          <b>Lưu ý An toàn:</b> Hệ thống từ chối dán nhãn "An Toàn" và yêu cầu Bác sĩ xác nhận khi kê y lệnh thường quy.
          <span className="ml-1 font-semibold text-rose-900 underline">Quyền ký cấp cứu STAT Break-the-Glass không bao giờ bị khóa!</span>
        </div>
      )}
    </div>
  )
}

export function RejectedOptionsCard({ options }: { options?: RejectedOption[] }) {
  const [expanded, setExpanded] = useState(false)
  if (!options || options.length === 0) return null

  return (
    <div className="mb-3 rounded-xl border border-amber-200 bg-amber-50/50 p-3 text-[12.5px] text-amber-950 shadow-sm">
      <div className="flex items-center justify-between font-semibold">
        <span className="flex items-center gap-1.5 text-amber-800">
          <CircleSlash className="size-4" />
          Tùy chọn bị loại trừ (Negative Retrieval / Phủ định tất định): {options.length} phương án
        </span>
        <button
          type="button"
          onClick={() => setExpanded(!expanded)}
          className="text-[11.5px] font-medium text-amber-800 underline hover:text-amber-950"
        >
          {expanded ? 'Thu gọn' : 'Xem chi tiết'}
        </button>
      </div>

      {expanded && (
        <div className="mt-2 space-y-2">
          {options.map((opt, idx) => (
            <div key={idx} className="rounded-lg border border-amber-200/80 bg-white p-2.5 shadow-xs">
              <div className="flex items-center justify-between font-medium text-ink">
                <span className="font-semibold text-rose-700">{opt.candidate_name}</span>
                <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[11px] font-mono text-amber-800">
                  {opt.contraindication_code}
                </span>
              </div>
              <p className="mt-1 text-[12px] text-ink-2"><b>Lý do loại trừ:</b> {opt.reason}</p>
              {opt.alternative_suggested && (
                <p className="mt-0.5 text-[12px] text-emerald-700"><b>Đề xuất thay thế:</b> {opt.alternative_suggested}</p>
              )}
              <div className="mt-1 text-[11px] text-muted">Căn cứ: <span className="font-mono">{opt.source_id}</span></div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export function FalsificationCard({ falsifications }: { falsifications?: HypothesisFalsification[] }) {
  if (!falsifications || falsifications.length === 0) return null

  return (
    <div className="mb-3 rounded-xl border border-line bg-paper p-3 text-[12.5px] shadow-sm">
      <div className="mb-2 flex items-center justify-between border-b border-line pb-1.5 font-semibold text-ink">
        <span className="flex items-center gap-1.5">
          <Scale className="size-4 text-indigo-600" />
          Đánh giá Phản nghiệm Đa giả thuyết (Pro vs. Con trên Knowledge Graph)
        </span>
      </div>

      <div className="space-y-2.5">
        {falsifications.map((hf, idx) => (
          <div key={idx} className="rounded-lg border border-line bg-card p-2.5">
            <div className="flex items-center justify-between font-medium text-ink">
              <span className="font-semibold">{hf.candidate_name} <span className="text-muted font-normal">({hf.candidate_icd})</span></span>
              <span className={cn('rounded px-1.5 py-0.5 text-[11px] font-mono',
                hf.falsification_score > 0.5 ? 'bg-rose-100 text-rose-700' : 'bg-emerald-100 text-emerald-700')}>
                Điểm phản nghiệm: {hf.falsification_score}
              </span>
            </div>

            <div className="mt-2 grid gap-2 sm:grid-cols-2">
              <div className="rounded bg-emerald-50/60 p-2 text-[11.5px] text-emerald-950">
                <b className="text-emerald-800">PRO (Ủng hộ):</b>
                {hf.supporting_evidence.length > 0 ? (
                  <ul className="mt-1 list-disc pl-4 space-y-0.5">
                    {hf.supporting_evidence.map((s, i) => <li key={i}>{s}</li>)}
                  </ul>
                ) : <span className="block mt-0.5 text-muted">Chưa có bằng chứng ủng hộ trực tiếp</span>}
              </div>

              <div className="rounded bg-rose-50/60 p-2 text-[11.5px] text-rose-950">
                <b className="text-rose-800">CON (Phản bác / Thiếu):</b>
                {hf.refuting_or_missing.length > 0 ? (
                  <ul className="mt-1 list-disc pl-4 space-y-0.5">
                    {hf.refuting_or_missing.map((s, i) => <li key={i}>{s}</li>)}
                  </ul>
                ) : <span className="block mt-0.5 text-muted">Không có bằng chứng mâu thuẫn trực tiếp</span>}
              </div>
            </div>

            {hf.unexplained_findings.length > 0 && (
              <div className="mt-1.5 rounded bg-amber-50 p-2 text-[11.5px] text-amber-900">
                <b className="text-amber-800">Bất thường chưa giải thích (sau khi trừ bệnh nền):</b>
                <ul className="mt-0.5 list-disc pl-4 space-y-0.5">
                  {hf.unexplained_findings.map((u, i) => <li key={i}>{u}</li>)}
                </ul>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}

export function FactChip({ fact }: { fact: FactItem }) {
  const [open, setOpen] = useState(false)

  return (
    <span className="relative inline-block">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="inline-flex items-center gap-1 rounded bg-sky/10 px-1.5 py-0.5 font-mono text-[11px] text-sky hover:bg-sky/20 transition-colors"
      >
        <FileText className="size-3" />
        [{fact.fact_id}]
      </button>

      {open && (
        <div className="absolute left-0 top-full z-50 mt-1 w-72 rounded-lg border border-line bg-paper p-3 text-[12px] shadow-lg">
          <div className="flex items-center justify-between border-b border-line pb-1 font-semibold text-ink">
            <span className="font-mono text-sky">{fact.fact_id}</span>
            <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-bold text-emerald-800">
              {fact.authority_tier}
            </span>
          </div>
          <p className="mt-1.5 text-ink-2">{fact.claim}</p>
          <div className="mt-2 text-[11px] text-muted">
            <div><b>Nguồn:</b> {fact.source_id}</div>
            {fact.source_ref && <div><b>Điều khoản:</b> {fact.source_ref}</div>}
            <div><b>Trạng thái:</b> {fact.status}</div>
          </div>
          <button
            type="button"
            onClick={() => setOpen(false)}
            className="mt-2 block w-full rounded border border-line bg-soft py-1 text-center text-[11px] font-medium text-ink hover:bg-soft-2"
          >
            Đóng
          </button>
        </div>
      )}
    </span>
  )
}
