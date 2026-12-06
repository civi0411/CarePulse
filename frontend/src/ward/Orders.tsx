// Tab Y lệnh (PRD F3, F4, F5): AI soạn nháp từ phác đồ → bác sĩ, dược sĩ xác nhận từng dòng → chính thức → in / xuất FHIR.
// Điều dưỡng không ký y lệnh (mệnh lệnh bắt buộc): chỉ góp ý thực hiện, nhận y lệnh qua MAR khi phiếu chính thức.
// Quyền theo vai do backend kiểm; giao diện chỉ ẩn nút không dùng được và giải thích vì sao.
import { CircleSlash, ClipboardList, Download, FilePlus2, History, MessageSquare, Pencil, ShieldAlert, Trash2, Undo2, Workflow } from 'lucide-react'
import { useState } from 'react'
import { Button } from '../components/ui/button'
import { policyFor } from '../domain/policies/rolePolicy'
import { AccessibleDialog } from '../presentation/design-system/AccessibleDialog'
import type { RoleKey } from '../lib/roles'
import { KIND_LABEL, signerOf, ward, type CaseRecord, type LineFields, type OrderLine, type Sheet, type SourceBrief } from '../lib/ward'
import { cn } from '../lib/utils'
import { pingActivity } from '../lib/activity'
import { ConfirmPills, ErrorNote, FindingRow, Progress, RejectedOptionsCard, SafetyBadge, SheetBadge, Sources, fmtTime, roleShort } from './bits'

type Act = (fn: () => Promise<Sheet>, ok?: string) => Promise<boolean>

const FIELD_LABEL: Record<string, string> = { drug: 'Thuốc', dose: 'Liều', route: 'Đường dùng', frequency: 'Cách dùng', duration: 'Thời gian', text: 'Nội dung', reason: 'Lý do' }

function Field({ label, value, onChange, wide, required }: { label: string; value: string; onChange: (v: string) => void; wide?: boolean; required?: boolean }) {
  return (
    <label className={cn('grid gap-0.5 text-[12.5px] text-muted', wide && 'sm:col-span-2')}>
      <span>{label}{required && <span className="text-danger"> *</span>}</span>
      <input className="field text-ink" value={value} maxLength={300} required={required} onChange={(e) => onChange(e.target.value)} />
    </label>
  )
}

function LineForm({ initial, kindFixed, submitLabel, onSubmit, onCancel, needReason }: {
  initial: LineFields; kindFixed?: boolean; submitLabel: string; needReason: boolean
  onSubmit: (f: LineFields, reason: string) => Promise<boolean>; onCancel: () => void
}) {
  const [f, setF] = useState(initial)
  const [reason, setReason] = useState('')
  const set = (k: keyof LineFields) => (v: string) => setF((x) => ({ ...x, [k]: v }))
  const drug = f.kind === 'drug'
  const valid = (drug ? f.drug.trim() : f.text.trim()) && (!needReason || reason.trim())
  return (
    <form className="mt-2 grid gap-2 rounded-xl border border-line bg-paper p-3" onSubmit={async (e) => { e.preventDefault(); if (valid && await onSubmit(f, reason)) onCancel() }}>
      {!kindFixed && (
        <div className="flex flex-wrap gap-1.5" role="radiogroup" aria-label="Loại y lệnh">
          {(Object.keys(KIND_LABEL) as LineFields['kind'][]).map((k) => (
            <button key={k} type="button" role="radio" aria-checked={f.kind === k} onClick={() => setF((x) => ({ ...x, kind: k }))}
              className={cn('ghost', f.kind === k && '!border-ink !bg-ink !text-bg')}>{KIND_LABEL[k]}</button>
          ))}
        </div>
      )}
      <div className="grid gap-2 sm:grid-cols-2">
        {drug ? <>
          <Field label="Thuốc (tên, hàm lượng)" value={f.drug} onChange={set('drug')} wide required />
          <Field label="Liều" value={f.dose} onChange={set('dose')} />
          <Field label="Đường dùng" value={f.route} onChange={set('route')} />
          <Field label="Cách dùng" value={f.frequency} onChange={set('frequency')} />
          <Field label="Thời gian" value={f.duration} onChange={set('duration')} />
        </> : <Field label="Nội dung y lệnh" value={f.text} onChange={set('text')} wide required />}
        <Field label="Lý do chỉ định" value={f.reason} onChange={set('reason')} wide />
        {needReason && <Field label="Lý do sửa (lưu vào lịch sử dòng)" value={reason} onChange={setReason} wide required />}
      </div>
      <div className="flex flex-wrap gap-2">
        <Button type="submit" size="sm" disabled={!valid}>{submitLabel}</Button>
        <Button type="button" size="sm" variant="outline" onClick={onCancel}>Hủy</Button>
      </div>
      <p className="note m-0">Không ghi họ tên, mã người bệnh: hệ thống tự ẩn trước khi lưu. Thuốc được soát lại ngay sau khi lưu.</p>
    </form>
  )
}

function lineTitle(l: OrderLine) {
  return l.kind === 'drug' ? l.drug : l.text
}

const OVERRIDE_REASONS = [
  { code: 'BENEFIT_OUTWEIGHS_RISK', label: 'Lợi ích điều trị vượt trội nguy cơ' },
  { code: 'NO_ALTERNATIVE_AVAILABLE', label: 'Không có thuốc thay thế phù hợp lâm sàng' },
  { code: 'PATIENT_TOLERATED_PREVIOUSLY', label: 'Người bệnh đã từng dung nạp tốt trước đây' },
  { code: 'SPECIALIST_CONSENSUS', label: 'Đồng thuận liên chuyên khoa / Hội chẩn' },
]

function LineCard({ l, role, sources, act, cid, sheetVersion, safetyVersion }: { l: OrderLine; role: RoleKey; sources: Record<string, SourceBrief>; act: Act; cid: string; sheetVersion: number; safetyVersion?: number }) {
  const [mode, setMode] = useState<'view' | 'edit' | 'comment' | 'remove' | 'override'>('view')
  const [text, setText] = useState('')
  const [overrideReason, setOverrideReason] = useState('BENEFIT_OUTWEIGHS_RISK')
  const [overrideNote, setOverrideNote] = useState('')
  const blocked = l.safety.status === 'blocked'
  const signer = signerOf(role)
  const mine = signer ? Boolean(l.confirm[signer]) : false
  const isDoctor = role === 'doctor_order' || role === 'supervisor'
  const canConfirm = !blocked || Boolean(l.overridden)
  const order = [...l.safety.findings].sort((a, b) => ['block', 'warning', 'info'].indexOf(a.level) - ['block', 'warning', 'info'].indexOf(b.level))
  const nurseNotes = [...l.safety.nurseNotes, ...l.notes]

  if (l.removed) {
    return (
      <li className="rounded-2xl border border-dashed border-line-2 px-4 py-2.5 text-[14px] text-muted">
        <span className="line-through">{lineTitle(l)}</span> · Bác sĩ đã bỏ dòng: {l.removeReason}
      </li>
    )
  }
  return (
    <li className={cn('answer !p-0', blocked && !l.overridden && 'is-error', l.overridden && 'border-warn/40 bg-warn-soft/20')} data-mod="3">
      <div className="px-4 pt-3 pb-3 sm:pl-5">
        <div className="mb-1 flex flex-wrap items-center gap-1.5 text-[12px]">
          <span className="code">{l.id}</span>
          <span className="rounded bg-soft px-1.5 py-0.5 font-semibold text-ink-2">{KIND_LABEL[l.kind]}</span>
          <span className="rounded bg-soft px-1.5 py-0.5 text-muted">{l.origin === 'ai' ? 'AI soạn từ phác đồ' : l.origin === 'nurse_request' ? 'Từ đề nghị điều dưỡng' : 'Bác sĩ kê'}</span>
          {l.edited && <span className="rounded bg-sun-soft px-1.5 py-0.5 font-semibold text-warn">Bác sĩ đã sửa</span>}
          {l.highAlert && <span className="rounded bg-danger-soft px-1.5 py-0.5 font-semibold text-danger">Nguy cơ cao</span>}
          {l.overridden && (
            <span className="rounded bg-amber-500/20 border border-amber-500/40 px-1.5 py-0.5 font-bold text-amber-800">
              ĐÃ GHI ĐÈ: {l.override_reason}
            </span>
          )}
          <span className="ml-auto"><SafetyBadge status={l.overridden ? 'warning' : l.safety.status} /></span>
        </div>

        <p className="m-0 text-[16px] font-semibold text-ink">{lineTitle(l)}</p>
        {l.kind === 'drug' && (
          <p className="m-0 text-[14px] text-ink-2">{[l.dose, l.route, l.frequency, l.duration].filter(Boolean).join(' · ') || <span className="text-muted">Chưa ghi liều, cách dùng</span>}</p>
        )}
        {l.reason && <p className="m-0 mt-0.5 text-[13.5px] text-muted">Lý do: {l.reason}</p>}
        {l.override_note && (
          <p className="m-0 mt-1 text-[12.5px] text-warn bg-warn-soft/60 p-2 rounded-lg border border-warn/30">
            <b>Ghi chú lâm sàng ghi đè:</b> {l.override_note} {l.overridden_by && <span className="text-muted font-normal">(BS: {l.overridden_by})</span>}
          </p>
        )}

        {blocked && !l.overridden && (
          <p className="m-0 mt-2 flex items-start gap-1.5 text-[13.5px] font-semibold text-danger"><CircleSlash className="mt-0.5 size-4 shrink-0" aria-hidden />
            Luật an toàn chặn dòng này. Bác sĩ cần sửa dòng, bỏ dòng hoặc chọn Vẫn chỉ định có kiểm soát (chuyển Dược hậu kiểm).</p>
        )}
        {l.safetyChanged && !blocked && (
          <p className="m-0 mt-2 rounded-lg bg-warn-soft px-2.5 py-1.5 text-[13px] text-warn">Kết quả soát an toàn vừa đổi do dòng khác thay đổi. Xác nhận của dược sĩ đã được đặt lại.</p>
        )}
        {order.length > 0 && <ul className="m-0 mt-2 grid list-none gap-1.5 p-0">{order.map((f, i) => <FindingRow key={i} f={f} all={sources} />)}</ul>}

        {nurseNotes.length > 0 && (
          <div className={cn('mt-2 rounded-lg border px-3 py-2 text-[13.5px]', role === 'nurse' ? 'border-mint/40 bg-[var(--mint-soft)]' : 'border-line bg-paper')}>
            <b className="flex items-center gap-1.5"><ClipboardList className="size-4" aria-hidden />AI soát về thực hiện</b>
            <ul className="m-0 mt-1 pl-5">{nurseNotes.map((n, i) => <li key={i}>{n.text}<Sources ids={n.sources} all={sources} /></li>)}</ul>
          </div>
        )}

        <details className="mt-2 text-[13.5px]">
          <summary className="cursor-pointer text-link">AI dựa vào đâu{l.sources.length ? ` · ${l.sources.length} nguồn` : ''}</summary>
          <div className="mt-1.5 rounded-lg bg-soft px-3 py-2">
            {l.dataRead.length > 0 && <><b>Dữ liệu đã đọc:</b><ul className="m-0 mb-1 pl-5">{l.dataRead.map((d) => <li key={d}>{d}</li>)}</ul></>}
            {l.sources.length ? <><b>Nguồn của dòng:</b><Sources ids={l.sources} all={sources} /></> : <span className="text-muted">Dòng do người kê, không có nguồn AI.</span>}
          </div>
        </details>

        {(l.history.length > 0 || l.comments.length > 0) && (
          <details className="mt-1 text-[13.5px]" open={l.comments.length > 0 && l.comments.length <= 2}>
            <summary className="cursor-pointer text-link"><History className="mr-1 inline size-3.5" aria-hidden />Lịch sử sửa và góp ý ({l.history.length + l.comments.length})</summary>
            <ol className="m-0 mt-1.5 grid list-none gap-1.5 p-0">
              {l.history.map((h) => (
                <li key={`h${h.rev}`} className="rounded-lg border border-line bg-paper px-3 py-1.5">
                  <b>Bác sĩ sửa (bản {h.rev})</b> · {fmtTime(h.at)} · Lý do: {h.reason}
                  <ul className="m-0 pl-5 text-muted">{Object.entries(h.changes).map(([k, d]) => <li key={k}>{FIELD_LABEL[k] ?? k}: <s>{d.from || '(trống)'}</s> → <b className="text-ink">{d.to}</b></li>)}</ul>
                </li>
              ))}
              {l.comments.map((c, i) => (
                <li key={`c${i}`} className="rounded-lg border border-line bg-paper px-3 py-1.5">
                  <b>{roleShort(c.role)} góp ý lần {c.n}</b> <span className="text-muted">· bản dòng {c.rev} · {fmtTime(c.at)}</span><br />{c.text}
                </li>
              ))}
            </ol>
          </details>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2 border-t border-dashed border-line-2 px-4 py-2 sm:pl-5">
        <ConfirmPills confirm={l.confirm} me={role} />
        <div className="ml-auto flex flex-wrap gap-1.5">
          {signer && (mine ? (
            <Button size="sm" variant="ghost" onClick={() => act(() => ward.confirm(cid, l.id, false, sheetVersion), 'Đã bỏ xác nhận')}><Undo2 />Bỏ xác nhận</Button>
          ) : (
            <Button size="sm" disabled={!canConfirm} title={!canConfirm ? 'Dòng bị chặn: cần sửa dòng hoặc ghi đè có lý do' : undefined}
              onClick={() => act(() => ward.confirm(cid, l.id, true, sheetVersion), 'Đã xác nhận dòng')}>Xác nhận</Button>
          ))}
          {isDoctor ? <>
            {blocked && !l.overridden && (
              <Button size="sm" variant="outline" className="border-danger/40 text-danger hover:bg-danger-soft" onClick={() => setMode(mode === 'override' ? 'view' : 'override')}>
                <ShieldAlert className="size-3.5 mr-1" />Vẫn chỉ định có kiểm soát
              </Button>
            )}
            <Button size="sm" variant="outline" onClick={() => setMode(mode === 'edit' ? 'view' : 'edit')}><Pencil />Sửa</Button>
            <Button size="sm" variant="outline" onClick={() => { setText(''); setMode(mode === 'remove' ? 'view' : 'remove') }}><Trash2 />Bỏ</Button>
          </> : (
            <Button size="sm" variant="outline" disabled={blocked && !l.overridden} onClick={() => { setText(''); setMode(mode === 'comment' ? 'view' : 'comment') }}><MessageSquare />Góp ý</Button>
          )}
        </div>
      </div>

      {mode === 'override' && (
        <form className="grid gap-2 border-t border-danger/30 bg-danger-soft/50 p-3 sm:px-5" onSubmit={async (e) => {
          e.preventDefault()
          if (!overrideNote.trim()) return
          const ok = await act(() => ward.overrideHardStop(cid, l.id, overrideReason, overrideNote.trim(), safetyVersion), 'Đã ghi đè phanh an toàn có lý do. Bác sĩ có thể xác nhận dòng.')
          if (ok) setMode('view')
        }}>
          <div className="flex items-center gap-1.5 font-semibold text-danger text-[13.5px]">
            <ShieldAlert className="size-4" /> Vẫn chỉ định có kiểm soát (Tự động đẩy hồ sơ Dược sĩ hậu kiểm):
          </div>
          <label className="grid gap-1 text-[13px] text-ink font-medium">
            Lý do chuyên môn khi vượt cảnh báo:
            <select className="field text-ink bg-card" value={overrideReason} onChange={(e) => setOverrideReason(e.target.value)}>
              {OVERRIDE_REASONS.map((r) => <option key={r.code} value={r.code}>{r.label}</option>)}
            </select>
          </label>
          <label className="grid gap-1 text-[13px] text-ink font-medium">
            Ghi chú lâm sàng / Biên bản hội chẩn (bắt buộc, tối thiểu 5 ký tự):
            <textarea className="field min-h-16 text-[14px] text-ink bg-card" placeholder="Nhập căn cứ chuyên môn, cân nhắc lợi ích/nguy cơ..." value={overrideNote} maxLength={1000} onChange={(e) => setOverrideNote(e.target.value)} required autoFocus />
          </label>
          <div className="flex gap-2">
            <Button type="submit" size="sm" variant="default" className="bg-danger hover:opacity-90 text-white font-semibold" disabled={overrideNote.trim().length < 5}>Ký Ghi Đè Phanh An Toàn</Button>
            <Button type="button" size="sm" variant="outline" onClick={() => setMode('view')}>Hủy</Button>
          </div>
        </form>
      )}

      {mode === 'edit' && (
        <div className="px-4 pb-3 sm:pl-5">
          <LineForm initial={l} kindFixed needReason submitLabel="Lưu sửa và xác nhận" onCancel={() => setMode('view')}
            onSubmit={(f, reason) => {
              const changes: Partial<LineFields> = {}
              for (const k of ['drug', 'dose', 'route', 'frequency', 'duration', 'text', 'reason'] as const) if (f[k] !== l[k]) changes[k] = f[k]
              return act(() => ward.editLine(cid, l.id, changes, reason, sheetVersion), 'Đã lưu sửa và soát lại. Dược sĩ cần xác nhận lại dòng này')
            }} />
        </div>
      )}
      {(mode === 'comment' || mode === 'remove') && (
        <form className="grid gap-2 px-4 pb-3 sm:pl-5" onSubmit={async (e) => {
          e.preventDefault()
          if (!text.trim()) return
          const ok = mode === 'comment'
            ? await act(() => ward.comment(cid, l.id, text), signer ? 'Đã gửi góp ý và xác nhận dòng' : 'Đã gửi góp ý cho bác sĩ')
            : await act(() => ward.removeLine(cid, l.id, text, sheetVersion), 'Đã bỏ dòng')
          if (ok) setMode('view')
        }}>
          <label className="grid gap-1 text-[13px] text-muted">
            {mode === 'comment' ? (signer ? 'Góp ý cho bác sĩ (gửi góp ý = xác nhận dòng)' : 'Góp ý cho bác sĩ về khả năng thực hiện (không phải ký duyệt)') : 'Lý do bỏ dòng'}
            <textarea className="field min-h-16 text-[14px] text-ink" value={text} maxLength={1000} onChange={(e) => setText(e.target.value)} autoFocus />
          </label>
          <div className="flex gap-2">
            <Button type="submit" size="sm" disabled={!text.trim()}>{mode === 'comment' ? (signer ? 'Gửi góp ý và xác nhận' : 'Gửi góp ý') : 'Bỏ dòng'}</Button>
            <Button type="button" size="sm" variant="outline" onClick={() => setMode('view')}>Hủy</Button>
          </div>
        </form>
      )}
    </li>
  )
}

function Requests({ sheet, role, cid, act }: { sheet: Sheet; role: RoleKey; cid: string; act: Act }) {
  const open = sheet.requests.filter((r) => r.status === 'open')
  if (!sheet.requests.length) return null
  return (
    <section className="rounded-2xl border border-mint/40 bg-[var(--mint-soft)] p-3">
      <h3 className="m-0 mb-1 flex items-center gap-1.5 text-[15px]"><Workflow className="size-4" aria-hidden />Đề nghị chỉ định từ điều dưỡng ({open.length} chờ xử lý)</h3>
      <ul className="m-0 grid list-none gap-1.5 p-0">
        {sheet.requests.map((r) => (
          <li key={r.id} className="flex flex-wrap items-center gap-2 rounded-lg bg-card px-3 py-2 text-[14px]">
            <span className="code">{r.id}</span><span className="min-w-0 flex-1">{r.text}
              {r.authority.matched.length > 0 && <span className="block text-[12px] text-muted">Cần y lệnh vì có: {r.authority.matched.join(', ')}</span>}</span>
            {r.status === 'open' ? (policyFor(role).canResolveNurseRequests() ? <>
              <Button size="sm" onClick={() => act(() => ward.resolve(cid, r.id, true), 'Đã thêm thành dòng y lệnh. Cần bác sĩ, dược sĩ xác nhận lại')}>Thêm vào y lệnh</Button>
              <Button size="sm" variant="outline" onClick={() => act(() => ward.resolve(cid, r.id, false), 'Đã từ chối đề nghị')}>Không chỉ định</Button>
            </> : <span className="text-[12.5px] text-muted">Chờ bác sĩ</span>)
              : <span className="text-[12.5px] text-muted">{r.status === 'accepted' ? `Đã thành dòng ${r.lineId}` : 'Bác sĩ không chỉ định'}</span>}
          </li>
        ))}
      </ul>
    </section>
  )
}

export function Orders({ cid, role, sheet, rec, onSheet, onToast }: {
  cid: string; role: RoleKey; sheet: Sheet; rec: CaseRecord; onSheet: (s: Sheet) => void; onReload?: () => void; onToast: (m: string) => void
}) {
  const [err, setErr] = useState<string | null>(null)
  const [adding, setAdding] = useState(false)
  const [statOpen, setStatOpen] = useState(false)
  const [statReason, setStatReason] = useState('Sốc nhiễm khuẩn cấp cứu ca đêm / Giờ vàng Hour-1 Bundle')
  const act: Act = async (fn, ok) => {
    try { onSheet(await fn()); setErr(null); if (ok) onToast(ok); return true } catch (e) { setErr(e instanceof Error ? (e instanceof Error ? e.message : String(e)) : 'Lỗi không xác định'); return false }
  }
  const s = sheet.summary
  const official = sheet.status === 'official'
  const lines = sheet.lines
  const isOutpatient = rec.clinicalBrief?.encounter_type === 'outpatient' || (rec.clinicalBrief && !rec.clinicalBrief.is_inpatient)
  const hasIvToPoHardExclusion = rec.diagnoses.some((d) =>
    ['I33', 'G00', 'G01', 'G02', 'G03', 'G04', 'G06', 'M86', 'J86', 'T81.4', 'A41.0', 'A41.9', 'D70'].some((k) => d.icd10.startsWith(k))
  )
  const downloadFhir = async () => {
    try {
      const b = await ward.fhir(cid)
      const url = URL.createObjectURL(new Blob([JSON.stringify(b, null, 2)], { type: 'application/fhir+json' }))
      const a = Object.assign(document.createElement('a'), { href: url, download: `y-lenh-${cid}-ban-${sheet.version}.fhir.json` })
      a.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
      pingActivity(cid)
      onToast('Đã tải bundle FHIR (MedicationRequest, ServiceRequest, Provenance)')
    } catch (e) { setErr(e instanceof Error ? e.message : String(e) || 'Không xuất được') }
  }
  const [inspectFhir, setInspectFhir] = useState<Record<string, unknown> | null>(null)
  const [loadingFhir, setLoadingFhir] = useState(false)

  const canWriteOrders = role === 'doctor_order' || role === 'supervisor'
  const egfrLab = rec.labs.find((l) => l.loinc === '33914-3' || l.name.toLowerCase().includes('egfr'))
  const creatLab = rec.labs.find((l) => l.loinc === '2160-0' || l.name.toLowerCase().includes('creatinin'))
  const rejectedOpts = sheet.evidenceBundle?.rejected_options || rec.evidenceBundle?.rejected_options
  return (
    <div className="grid gap-3">
      {/* Thanh tóm tắt Dược & An toàn 1 dòng */}
      <section className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-card px-4 py-2.5 text-[12.5px] tabular-nums">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <span>
            <span className="text-muted">eGFR:</span>{' '}
            <b className={egfrLab && egfrLab.value < 50 ? 'text-warn' : 'text-ink'}>{egfrLab ? egfrLab.value : '—'}</b>
          </span>
          <span>
            <span className="text-muted">Creat:</span> <b>{creatLab ? creatLab.value : '—'}</b>
          </span>
          <span>
            <span className="text-muted">Cân nặng:</span> <b>{rec.weightKg ? `${rec.weightKg} kg` : '—'}</b>
          </span>
          <span className="text-muted">
            {rec.clinicalBrief?.pk_tail_watch
              ? `PK: ${rec.clinicalBrief.pk_tail_watch.drug} (${rec.clinicalBrief.pk_tail_watch.target_trough})`
              : '255/255 QĐ 5948 · BHYT TT 37/2024'}
          </span>
        </div>
        <span className={cn('font-semibold', s.blocked > 0 ? 'text-danger' : s.warnings > 0 ? 'text-warn' : 'text-ok')}>
          {s.blocked > 0 ? `${s.blocked} dòng chặn · ${s.warnings} cảnh báo` : s.warnings > 0 ? `${s.warnings} cảnh báo thận trọng` : 'Đơn thuốc đạt an toàn'}
        </span>
      </section>
      {rejectedOpts && rejectedOpts.length > 0 && <RejectedOptionsCard options={rejectedOpts} />}
      <section className="rounded-xl border border-line bg-card p-4">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="m-0 text-[16px] font-bold text-ink">Phiếu y lệnh</h2>
          <SheetBadge status={sheet.status} />
          {sheet.stat_break_the_glass && (
            <span className="rounded-full border border-danger/35 bg-danger-soft px-2.5 py-0.5 text-[11.5px] font-bold text-danger">
              CẤP CỨU KHẨN (STAT)
            </span>
          )}
          {isOutpatient && (
            <span className="rounded-full border border-sky/35 bg-sky-soft px-2.5 py-0.5 text-[11.5px] font-semibold text-sky-ink">
              NGOẠI TRÚ (TT 52/2017)
            </span>
          )}
          <span className="code">v{sheet.version}</span>
          <span className="ml-auto"><Progress done={s.fullyConfirmed} total={s.lines} /></span>
        </div>
        {sheet.pathway ? (
          <p className="m-0 mt-1 text-[13px] text-ink-2">Theo phác đồ <b>{sheet.pathway.title}</b> · ngày {sheet.pathway.day}: {sheet.pathway.phase}</p>
        ) : null}
        {s.blocked > 0 && <p className="m-0 mt-2 flex items-center gap-1.5 text-[13px] font-semibold text-danger"><ShieldAlert className="size-4" aria-hidden />{s.blocked} dòng bị luật an toàn chặn: chưa thể chốt y lệnh.</p>}
        <div className="mt-3 flex flex-wrap items-center gap-2">
          {!official && canWriteOrders && s.lines > 0 && s.fullyConfirmed < s.lines && (
            <Button
              size="sm"
              onClick={() =>
                act(
                  () =>
                    ward
                      .confirmAllSafe(cid, 3000, sheet.version, sheet.safety_version)
                      .then((res) => res.sheet),
                  'Đã xác nhận toàn bộ dòng an toàn',
                )
              }
            >
              Xác nhận tất cả dòng an toàn
            </Button>
          )}
          {!official && canWriteOrders && (
            <Button
              size="sm"
              variant="outline"
              className="border-danger/40 text-danger hover:bg-danger-soft font-semibold"
              onClick={() => setStatOpen((v) => !v)}
            >
              <ShieldAlert className="size-3.5" /> Cấp cứu Khẩn (STAT)
            </Button>
          )}
          <Button size="sm" variant="outline" disabled={!official} onClick={downloadFhir}><Download />Tải FHIR</Button>
          <Button
            size="sm"
            variant="ghost"
            disabled={loadingFhir}
            onClick={async () => {
              setLoadingFhir(true)
              try {
                const b = await ward.fhir(cid)
                setInspectFhir(b)
              } catch (e: unknown) {
                setErr((e instanceof Error ? e.message : String(e)) || 'Không thể tải gói tin FHIR')
              } finally {
                setLoadingFhir(false)
              }
            }}
          >
            <ClipboardList className="size-3.5" />
            {loadingFhir ? 'Đang xuất…' : 'Xem FHIR'}
          </Button>
          {!official && (
            <span className="text-[12px] text-muted">
              {isOutpatient ? 'Đơn ngoại trú: Bác sĩ ký ban hành.' : '2 làn: Bác sĩ ký ban hành ngay · Dược sĩ hậu kiểm ngoại lệ.'}
            </span>
          )}
        </div>

        {statOpen && !official && canWriteOrders && (
          <form
            className="mt-3 grid gap-2 rounded-xl border border-danger/35 bg-danger-soft/50 p-3 text-[13px]"
            onSubmit={async (e) => {
              e.preventDefault()
              if (!statReason.trim()) return
              const ok = await act(
                () => ward.statBreakTheGlass(cid, statReason.trim(), sheet.version),
                'Đã kích hoạt Y lệnh Cấp cứu Khẩn (STAT). Y lệnh có hiệu lực ngay.',
              )
              if (ok) setStatOpen(false)
            }}
          >
            <label className="grid gap-1 font-medium text-danger">
              Lý do cấp cứu kích hoạt Y lệnh khẩn (STAT):
              <input
                className="field bg-card text-ink"
                value={statReason}
                onChange={(e) => setStatReason(e.target.value)}
                required
                autoFocus
              />
            </label>
            <div className="flex justify-end gap-2">
              <Button type="button" size="sm" variant="outline" onClick={() => setStatOpen(false)}>Hủy</Button>
              <Button type="submit" size="sm" className="bg-danger text-white hover:opacity-90" disabled={!statReason.trim()}>
                Xác nhận kích hoạt STAT
              </Button>
            </div>
          </form>
        )}
      </section>

      {sheet.mode === 'manual' && (
        <div role="status" className="flex items-start gap-2 rounded-2xl border border-warn/30 bg-warn-soft px-4 py-3 text-[14px] text-warn">
          <CircleSlash className="mt-0.5 size-4 shrink-0" aria-hidden />
          <span><b>Chế độ an toàn: AI không soạn nháp.</b> {sheet.degradedReason}</span>
        </div>
      )}
      {sheet.homeMedsOutside.length > 0 && (
        <details className="rounded-xl border border-line bg-paper px-3.5 py-2.5 text-[13px]">
          <summary className="cursor-pointer font-semibold text-ink">
            Thuốc ngoại viện đang dùng chưa đưa vào phiếu ({sheet.homeMedsOutside.length})
          </summary>
          <p className="m-0 mt-1.5 text-ink-2">
            {sheet.homeMedsOutside.join('; ')}.{' '}
            <span className="text-muted">AI không tự tiếp tục hay tạm ngưng thuốc ngoài phác đồ; bác sĩ quyết định.</span>
          </p>
        </details>
      )}
      <ErrorNote msg={err} onClose={() => setErr(null)} />
      {hasIvToPoHardExclusion && (
        <div role="alert" className="flex items-start gap-2.5 rounded-2xl border border-danger/40 bg-danger-soft p-3.5 text-[13.5px] text-ink">
          <ShieldAlert className="mt-0.5 size-4 shrink-0 text-danger" aria-hidden />
          <div>
            <b className="font-semibold text-danger">CHỐNG CHỈ ĐỊNH XUỐNG THANG KHÁNG SINH UỐNG (IV-to-PO Hard Exclusion):</b>
            <p className="m-0 mt-0.5">Người bệnh có chẩn đoán nhiễm trùng sâu hoặc nguy cơ cao (Viêm nội tâm mạc / Áp xe sâu / Viêm xương tủy / Cấy ghép). Bắt buộc duy trì kháng sinh đường truyền tĩnh mạch đủ thời gian điều trị theo QĐ 5642/QĐ-BYT & Hướng dẫn Sanford.</p>
          </div>
        </div>
      )}
      <Requests sheet={sheet} role={role} cid={cid} act={act} />

      <ol className="m-0 grid list-none gap-3 p-0">
        {lines.map((l) => <LineCard key={`${l.id}-${l.rev}`} l={l} role={role} sources={sheet.sources} act={act} cid={cid} sheetVersion={sheet.version} safetyVersion={sheet.safety_version} />)}
      </ol>
      {!lines.length && <p className="m-0 rounded-2xl border border-dashed border-line-2 px-4 py-6 text-center text-muted">Chưa có dòng y lệnh nào.{!canWriteOrders && ' Chờ bác sĩ viết y lệnh kê.'}</p>}

      {canWriteOrders && (adding ? (
        <LineForm initial={{ kind: 'drug', drug: '', dose: '', route: '', frequency: '', duration: '', text: '', reason: '' }} needReason={false}
          submitLabel="Thêm dòng (bác sĩ tự xác nhận)" onCancel={() => setAdding(false)}
          onSubmit={(f) => act(() => ward.addLine(cid, f, sheet.version), 'Đã thêm dòng y lệnh')} />
      ) : (
        <div><Button variant="outline" onClick={() => setAdding(true)}><FilePlus2 />Thêm dòng y lệnh</Button></div>
      ))}
      <AccessibleDialog
        open={Boolean(inspectFhir)}
        title="Gói dữ liệu liên thông HL7 FHIR R4"
        subtitle="Chuẩn dữ liệu trao đổi y lệnh và xét nghiệm với hệ thống HIS."
        maxWidthClass="max-w-2xl"
        onClose={() => setInspectFhir(null)}
      >
        <div className="max-h-[65vh] overflow-y-auto">
          <pre className="m-0 rounded-lg border border-line bg-paper p-3 font-mono text-[11.5px] text-ink-2 overflow-x-auto">
            {JSON.stringify(inspectFhir, null, 2)}
          </pre>
        </div>
        <div className="mt-3 flex justify-end border-t border-line pt-2.5">
          <Button size="sm" onClick={() => setInspectFhir(null)}>
            Đóng
          </Button>
        </div>
      </AccessibleDialog>
    </div>
  )
}
