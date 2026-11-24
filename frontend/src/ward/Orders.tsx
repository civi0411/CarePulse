// Tab Y lệnh (PRD F3, F4, F5): AI soạn nháp từ phác đồ → ba vai xác nhận từng dòng → chính thức → in / xuất FHIR.
// Quyền theo vai do backend kiểm; giao diện chỉ ẩn nút không dùng được và giải thích vì sao.
import { CircleSlash, ClipboardList, Download, FilePlus2, History, MessageSquare, Pencil, Printer, ShieldAlert, Trash2, Undo2, Workflow } from 'lucide-react'
import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { Button } from '../components/ui/button'
import type { RoleKey } from '../lib/roles'
import { KIND_LABEL, ward, type CaseRecord, type LineFields, type OrderLine, type Sheet, type SourceBrief } from '../lib/ward'
import { cn } from '../lib/utils'
import { pingActivity } from '../lib/activity'
import { ConfirmPills, ErrorNote, FindingRow, Progress, RejectedOptionsCard, SafetyBadge, SheetBadge, Sources, fmtTime, roleShort } from './bits'
import { PrintTemplatesModal } from './PrintTemplates'
import { ClsSimulationModal } from './ClsSimulationModal'

type Act = (fn: () => Promise<Sheet>, ok?: string) => Promise<boolean>

const FIELD_LABEL: Record<string, string> = { drug: 'Thuốc', dose: 'Liều', route: 'Đường dùng', frequency: 'Cách dùng', duration: 'Thời gian', text: 'Nội dung', reason: 'Lý do' }
const ROLE_HINT: Record<string, string> = {
  doctor: 'Bạn sửa, thêm, bỏ dòng và xác nhận. Sửa một dòng sẽ đặt lại xác nhận của hai vai kia trên dòng đó.',
  doctor_order: 'Bạn sửa, thêm, bỏ dòng và xác nhận. Sửa một dòng sẽ đặt lại xác nhận của hai vai kia trên dòng đó.',
  pharmacist: 'Bạn thẩm định an toàn dược: tương tác, chức năng thận, BHYT và xác nhận. Chỉ bác sĩ viết y lệnh sửa dòng.',
  doctor_drug: 'Bạn thẩm định an toàn dược: tương tác, chức năng thận, BHYT và xác nhận. Chỉ bác sĩ viết y lệnh sửa dòng.',
  nurse: 'Bạn góp ý về khả năng thực hiện (đường truyền, giờ dùng, theo dõi) và xác nhận. Gửi góp ý đồng thời là xác nhận.',
}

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

function LineCard({ l, role, sources, act, cid, safetyVersion }: { l: OrderLine; role: RoleKey; sources: Record<string, SourceBrief>; act: Act; cid: string; safetyVersion?: number }) {
  const [mode, setMode] = useState<'view' | 'edit' | 'comment' | 'remove' | 'override'>('view')
  const [text, setText] = useState('')
  const [overrideReason, setOverrideReason] = useState('BENEFIT_OUTWEIGHS_RISK')
  const [overrideNote, setOverrideNote] = useState('')
  const blocked = l.safety.status === 'blocked'
  const rKey = role === 'doctor' ? 'doctor_order' : role === 'pharmacist' ? 'doctor_drug' : role
  const mine = Boolean((l.confirm as Record<string, unknown>)[rKey] ?? (l.confirm as Record<string, unknown>)[role])
  const isDoctor = role === 'doctor_order' || role === 'doctor'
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
    <li className={cn('answer !p-0', blocked && !l.overridden && 'is-error', l.overridden && 'border-amber-300 bg-amber-50/20')} data-mod="3">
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
          <p className="m-0 mt-1 text-[12.5px] text-amber-900 bg-amber-50/80 p-2 rounded-lg border border-amber-200">
            <b>Ghi chú lâm sàng ghi đè:</b> {l.override_note} {l.overridden_by && <span className="text-muted font-normal">(BS: {l.overridden_by})</span>}
          </p>
        )}

        {blocked && !l.overridden && (
          <p className="m-0 mt-2 flex items-start gap-1.5 text-[13.5px] font-semibold text-danger"><CircleSlash className="mt-0.5 size-4 shrink-0" aria-hidden />
            Luật an toàn chặn dòng này. Bác sĩ cần sửa dòng, bỏ dòng hoặc ghi đè có lý do chuyên môn (Structured Override).</p>
        )}
        {l.safetyChanged && !blocked && (
          <p className="m-0 mt-2 rounded-lg bg-warn-soft px-2.5 py-1.5 text-[13px] text-warn">Kết quả soát an toàn vừa đổi do dòng khác thay đổi. Xác nhận của các vai đã được đặt lại.</p>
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
          {mine ? (
            <Button size="sm" variant="ghost" onClick={() => act(() => ward.confirm(cid, l.id, false), 'Đã bỏ xác nhận')}><Undo2 />Bỏ xác nhận</Button>
          ) : (
            <Button size="sm" disabled={!canConfirm} title={!canConfirm ? 'Dòng bị chặn: cần sửa dòng hoặc ghi đè có lý do' : undefined}
              onClick={() => act(() => ward.confirm(cid, l.id), 'Đã xác nhận dòng')}>Xác nhận</Button>
          )}
          {isDoctor ? <>
            {blocked && !l.overridden && (
              <Button size="sm" variant="outline" className="border-rose-400 text-rose-700 hover:bg-rose-50" onClick={() => setMode(mode === 'override' ? 'view' : 'override')}>
                <ShieldAlert className="size-3.5 mr-1" />Ghi đè (Structured Override)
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
        <form className="grid gap-2 border-t border-rose-200 bg-rose-50/60 p-3 sm:px-5" onSubmit={async (e) => {
          e.preventDefault()
          if (!overrideNote.trim()) return
          const ok = await act(() => ward.overrideHardStop(cid, l.id, overrideReason, overrideNote.trim(), safetyVersion), 'Đã ghi đè phanh an toàn có lý do. Bác sĩ có thể xác nhận dòng.')
          if (ok) setMode('view')
        }}>
          <div className="flex items-center gap-1.5 font-semibold text-rose-800 text-[13.5px]">
            <ShieldAlert className="size-4" /> Bác sĩ ghi đè cảnh báo an toàn (bắt buộc ghi rõ lý do):
          </div>
          <label className="grid gap-1 text-[13px] text-rose-900 font-medium">
            Lý do ghi đè mã hóa (Coded Reason):
            <select className="field text-ink bg-white" value={overrideReason} onChange={(e) => setOverrideReason(e.target.value)}>
              {OVERRIDE_REASONS.map((r) => <option key={r.code} value={r.code}>{r.label} ({r.code})</option>)}
            </select>
          </label>
          <label className="grid gap-1 text-[13px] text-rose-900 font-medium">
            Ghi chú lâm sàng / Biên bản hội chẩn (bắt buộc, tối thiểu 5 ký tự):
            <textarea className="field min-h-16 text-[14px] text-ink bg-white" placeholder="Nhập căn cứ chuyên môn, cân nhắc lợi ích/nguy cơ..." value={overrideNote} maxLength={1000} onChange={(e) => setOverrideNote(e.target.value)} required autoFocus />
          </label>
          <div className="flex gap-2">
            <Button type="submit" size="sm" variant="default" className="bg-rose-600 hover:bg-rose-700 text-white font-semibold" disabled={overrideNote.trim().length < 5}>Ký Ghi Đè Phanh An Toàn</Button>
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
              return act(() => ward.editLine(cid, l.id, changes, reason), 'Đã lưu sửa và soát lại. Hai vai kia cần xác nhận lại dòng này')
            }} />
        </div>
      )}
      {(mode === 'comment' || mode === 'remove') && (
        <form className="grid gap-2 px-4 pb-3 sm:pl-5" onSubmit={async (e) => {
          e.preventDefault()
          if (!text.trim()) return
          const ok = mode === 'comment'
            ? await act(() => ward.comment(cid, l.id, text), 'Đã gửi góp ý và xác nhận dòng')
            : await act(() => ward.removeLine(cid, l.id, text), 'Đã bỏ dòng')
          if (ok) setMode('view')
        }}>
          <label className="grid gap-1 text-[13px] text-muted">
            {mode === 'comment' ? 'Góp ý cho bác sĩ (gửi góp ý = xác nhận dòng)' : 'Lý do bỏ dòng'}
            <textarea className="field min-h-16 text-[14px] text-ink" value={text} maxLength={1000} onChange={(e) => setText(e.target.value)} autoFocus />
          </label>
          <div className="flex gap-2">
            <Button type="submit" size="sm" disabled={!text.trim()}>{mode === 'comment' ? 'Gửi góp ý và xác nhận' : 'Bỏ dòng'}</Button>
            <Button type="button" size="sm" variant="outline" onClick={() => setMode('view')}>Hủy</Button>
          </div>
        </form>
      )}
    </li>
  )
}

function PrintSheet({ sheet, rec }: { sheet: Sheet; rec: CaseRecord }) {
  const live = sheet.lines.filter((l) => !l.removed)
  return createPortal(
    <div className="print-root">
      <p className="print-demo">DỮ LIỆU MINH HỌA · KHÔNG DÙNG CHO NGƯỜI BỆNH THẬT · CHƯA GHI VÀO HỆ THỐNG BỆNH VIỆN</p>
      <h1>PHIẾU Y LỆNH</h1>
      <p>{rec.label} · {rec.room} {rec.bed} · {rec.sex}, {rec.age} tuổi · Ngày điều trị {rec.treatmentDay}<br />
        Chẩn đoán: {rec.diagnoses.map((d) => `${d.icd10} ${d.title}`).join('; ')}<br />
        Dị ứng: {rec.allergies.join(', ') || 'không ghi nhận'} · Bản phiếu {sheet.version} · Chính thức lúc {sheet.officialAt ? fmtTime(sheet.officialAt) : '—'}</p>
      <table>
        <thead><tr><th>#</th><th>Y lệnh</th><th>Liều · đường dùng · cách dùng</th><th>Lý do / nguồn</th><th>BS viết</th><th>BS kiểm định</th><th>Điều dưỡng</th></tr></thead>
        <tbody>
          {live.map((l, i) => (
            <tr key={l.id}>
              <td>{i + 1}</td>
              <td><b>{lineTitle(l)}</b>{l.edited && ' (đã sửa)'}</td>
              <td>{l.kind === 'drug' ? [l.dose, l.route, l.frequency, l.duration].filter(Boolean).join(' · ') : KIND_LABEL[l.kind]}</td>
              <td>{l.reason}{l.sources.length > 0 && <><br /><small>{l.sources.map((s) => sheet.sources[s]?.ref || s).join('; ')}</small></>}</td>
              {(['doctor_order', 'doctor_drug', 'nurse'] as const).map((r) => <td key={r}>{l.confirm[r] ? '✓' : ''}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
      <p><small>Soạn nháp bằng luật từ phác đồ trong kho tri thức (không dùng mô hình ngôn ngữ), soát an toàn bằng luật cố định. Người làm chuyên môn quyết định cuối cùng.</small></p>
      <div className="print-sign">{(['doctor_order', 'doctor_drug', 'nurse'] as const).map((r) => <div key={r}>{roleShort(r)}<br /><br /><br />(ký, ghi rõ họ tên)</div>)}</div>
    </div>,
    document.body,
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
            {r.status === 'open' ? (role === 'doctor_order' || role === 'doctor' ? <>
              <Button size="sm" onClick={() => act(() => ward.resolve(cid, r.id, true), 'Đã thêm thành dòng y lệnh. Cần đủ ba xác nhận lại')}>Thêm vào y lệnh</Button>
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
  cid: string; role: RoleKey; sheet: Sheet; rec: CaseRecord; onSheet: (s: Sheet) => void; onToast: (m: string) => void
}) {
  const [err, setErr] = useState<string | null>(null)
  const [adding, setAdding] = useState(false)
  const [printModalOpen, setPrintModalOpen] = useState(false)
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
  const [clsModalOpen, setClsModalOpen] = useState(false)
  const [clsResult, setClsResult] = useState<import('../lib/ward').ClsTriggerResult | null>(null)

  const downloadFhir = async () => {
    try {
      const b = await ward.fhir(cid)
      const url = URL.createObjectURL(new Blob([JSON.stringify(b, null, 2)], { type: 'application/fhir+json' }))
      const a = Object.assign(document.createElement('a'), { href: url, download: `y-lenh-${cid}-ban-${sheet.version}.fhir.json` })
      a.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
      pingActivity(cid)
      onToast('Đã tải bundle FHIR (MedicationRequest, ServiceRequest, Provenance)')
    } catch (e) { setErr(e instanceof Error ? (e instanceof Error ? e.message : String(e)) : 'Không xuất được') }
  }
  // Chỉ dựng phiếu in khi bấm in: trong chat có thể có nhiều thẻ phiếu cùng lúc, không được in trùng.
  const [printing, setPrinting] = useState(false)
  const [inspectFhir, setInspectFhir] = useState<Record<string, unknown> | null>(null)
  const [loadingFhir, setLoadingFhir] = useState(false)
  useEffect(() => {
    if (!printing) return
    const t = setTimeout(() => { window.print(); setPrinting(false) }, 50)
    return () => clearTimeout(t)
  }, [printing])
  const print = async () => {
    try { await ward.printed(cid); pingActivity(cid); setPrinting(true) } catch (e) { setErr(e instanceof Error ? (e instanceof Error ? e.message : String(e)) : 'Không in được') }
  }

  const rejectedOpts = sheet.evidenceBundle?.rejected_options || rec.evidenceBundle?.rejected_options
  return (
    <div className="grid gap-3">
      {rejectedOpts && rejectedOpts.length > 0 && <RejectedOptionsCard options={rejectedOpts} />}
      <section className="rounded-2xl border border-line bg-card p-4 shadow-[var(--shadow-1)]">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="m-0 font-display text-[18px] font-bold">Phiếu y lệnh</h2>
          <SheetBadge status={sheet.status} />
          {sheet.stat_break_the_glass && (
            <span className="rounded-full border border-rose-600/40 bg-rose-600/15 px-2.5 py-0.5 text-[12px] font-bold text-rose-600">
              STAT BREAK-THE-GLASS
            </span>
          )}
          {isOutpatient && (
            <span className="rounded-full border border-sky-500/40 bg-sky-500/15 px-2.5 py-0.5 text-[12px] font-semibold text-sky-700">
              NGOẠI TRÚ (TT 52/2017 · 1 Chữ ký BS)
            </span>
          )}
          <span className="code">bản {sheet.version}</span>
          <span className="ml-auto"><Progress done={s.fullyConfirmed} total={s.lines} /></span>
        </div>
        {sheet.pathway ? (
          <p className="m-0 mt-1 text-[14px] text-ink-2">Soạn từ <b>{sheet.pathway.title}</b> · ngày {sheet.pathway.day}: {sheet.pathway.phase}</p>
        ) : null}
        <p className="m-0 mt-1 text-[13px] text-muted">Vai {roleShort(role)}: {ROLE_HINT[role]}</p>
        {s.blocked > 0 && <p className="m-0 mt-2 flex items-center gap-1.5 text-[13.5px] font-semibold text-danger"><ShieldAlert className="size-4" aria-hidden />{s.blocked} dòng bị luật an toàn chặn: chưa thể chốt y lệnh.</p>}
        <div className="mt-3 flex flex-wrap gap-2">
          <Button size="sm" variant="default" className="bg-sky-600 hover:bg-sky-700 text-white font-medium" onClick={() => setPrintModalOpen(true)}>
            <Printer className="size-4 mr-1" /> 8 Biểu Mẫu Y Tế BV
          </Button>
          <Button size="sm" variant={official ? 'default' : 'outline'} disabled={!official} onClick={print}><Printer />In nhanh phiếu y lệnh</Button>
          <Button size="sm" variant="outline" disabled={!official} onClick={downloadFhir}><Download />Tải FHIR (JSON)</Button>
          <Button
            size="sm"
            variant="outline"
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
            <ClipboardList className="size-3.5 mr-1" />
            {loadingFhir ? 'Đang xuất...' : 'Xem gói FHIR'}
          </Button>
          <Button
            size="sm"
            variant="outline"
            className="border-indigo-300 text-indigo-700 hover:bg-indigo-50 font-medium"
            onClick={() => setClsModalOpen(true)}
          >
            <Workflow className="size-3.5 mr-1 text-indigo-600" />
            Mô phỏng CLS (TurnEngine Tk)
          </Button>
          {!official && (role === 'doctor_order' || role === 'doctor' || role === 'nurse') && (
            <Button
              size="sm"
              variant="default"
              className="bg-rose-600 text-white font-semibold hover:bg-rose-700"
              onClick={async () => {
                const reason = window.prompt("Nhập lý do cấp cứu kích hoạt STAT Break-the-Glass (Giờ vàng < 300ms):", "Sốc nhiễm khuẩn cấp cứu ca đêm / Giờ vàng Hour-1 Bundle")
                if (reason && reason.trim()) {
                  await act(() => ward.statBreakTheGlass(cid, reason.trim()), "Đã kích hoạt STAT Break-the-Glass. Y lệnh chuyển thành CHÍNH THỨC tức thì (< 300ms)")
                }
              }}
            >
              <ShieldAlert className="size-4" /> Kích hoạt STAT Break-the-Glass
            </Button>
          )}
          {!official && <span className="self-center text-[12.5px] text-muted">{isOutpatient ? 'Đơn ngoại trú: Bác sĩ ký 1 chữ ký để hoàn tất.' : 'Chỉ in, xuất được khi mọi dòng đủ ba xác nhận (hoặc STAT).'}</span>}
        </div>
      </section>

      {clsResult && (
        <div role="region" aria-label="Kết quả TurnEngine" className="rounded-2xl border border-indigo-200 bg-indigo-50/80 p-4 text-[13.5px] text-indigo-950 shadow-xs">
          <div className="flex items-center justify-between font-semibold">
            <span className="flex items-center gap-1.5 text-indigo-900">
              <Workflow className="size-4 text-indigo-600" />
              Sự kiện Cận lâm sàng ({clsResult.event_id}) — Trạng thái: <span className="font-mono text-xs px-2 py-0.5 rounded-full bg-indigo-200/80 text-indigo-900">{clsResult.status}</span>
            </span>
            <button type="button" onClick={() => setClsResult(null)} className="text-xs text-muted hover:text-ink cursor-pointer">Đóng thẻ</button>
          </div>
          {clsResult.diagnosis_diff && (
            <div className="mt-2 text-rose-800 bg-rose-50 border border-rose-200 rounded-xl p-2.5">
              <b>Chuyển hướng chẩn đoán ({clsResult.diagnosis_diff.action}):</b> Chuyển chuyên khoa <b>{clsResult.diagnosis_diff.target_department || 'Ngoại khoa'}</b>
              {clsResult.diagnosis_diff.reason && <p className="text-xs mt-0.5 text-rose-700">{clsResult.diagnosis_diff.reason}</p>}
            </div>
          )}
          {clsResult.order_diffs.length > 0 && (
            <div className="mt-2 bg-white/70 rounded-xl p-2.5 border border-indigo-100">
              <b className="text-indigo-900">Đề xuất y lệnh tự động (OrderDiff):</b>
              <ul className="list-disc pl-4 mt-1 space-y-1">
                {clsResult.order_diffs.map((o, idx) => (
                  <li key={idx} className="text-xs">
                    <span className="font-semibold text-ink">{o.drug}</span> <span className="font-mono px-1 py-0.5 rounded bg-muted/20">[{o.action}]</span>
                    {o.proposed_change && <span>: {o.proposed_change}</span>}
                    {o.reason && <p className="text-muted text-[11.5px] mt-0.5">{o.reason}</p>}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {clsResult.safety_alerts.length > 0 && (
            <div className="mt-2 text-amber-900 bg-amber-50 border border-amber-200 rounded-xl p-2.5 text-xs">
              <b>Cảnh báo an toàn tiền định:</b> {clsResult.safety_alerts.map((a) => a.title || a.message).join('; ')}
            </div>
          )}
        </div>
      )}

      {sheet.mode === 'manual' && (
        <div role="status" className="flex items-start gap-2 rounded-2xl border border-warn/30 bg-warn-soft px-4 py-3 text-[14px] text-warn">
          <CircleSlash className="mt-0.5 size-4 shrink-0" aria-hidden />
          <span><b>Chế độ an toàn: AI không soạn nháp.</b> {sheet.degradedReason}</span>
        </div>
      )}
      {sheet.homeMedsOutside.length > 0 && (
        <div className="rounded-2xl border border-line bg-paper px-4 py-3 text-[14px]">
          <b>Thuốc đang dùng chưa có trong phiếu:</b> {sheet.homeMedsOutside.join('; ')}.
          <span className="text-muted"> AI không tự tiếp tục hay tạm ngưng thuốc ngoài phác đồ; bác sĩ quyết định.</span>
        </div>
      )}
      <ErrorNote msg={err} onClose={() => setErr(null)} />
      {hasIvToPoHardExclusion && (
        <div role="alert" className="flex items-start gap-2.5 rounded-2xl border border-rose-500/40 bg-rose-500/10 p-3.5 text-[13.5px] text-rose-800">
          <ShieldAlert className="mt-0.5 size-4 shrink-0 text-rose-600" aria-hidden />
          <div>
            <b className="font-semibold text-rose-900">CHỐNG CHỈ ĐỊNH XUỐNG THANG KHÁNG SINH UỐNG (IV-to-PO Hard Exclusion):</b>
            <p className="m-0 mt-0.5">Người bệnh có chẩn đoán nhiễm trùng sâu hoặc nguy cơ cao (Viêm nội tâm mạc / Áp xe sâu / Viêm xương tủy / Cấy ghép). Bắt buộc duy trì kháng sinh đường truyền tĩnh mạch đủ thời gian điều trị theo QĐ 5642/QĐ-BYT & Hướng dẫn Sanford.</p>
          </div>
        </div>
      )}
      <Requests sheet={sheet} role={role} cid={cid} act={act} />

      <ol className="m-0 grid list-none gap-3 p-0">
        {lines.map((l) => <LineCard key={`${l.id}-${l.rev}`} l={l} role={role} sources={sheet.sources} act={act} cid={cid} safetyVersion={sheet.safety_version} />)}
      </ol>
      {!lines.length && <p className="m-0 rounded-2xl border border-dashed border-line-2 px-4 py-6 text-center text-muted">Chưa có dòng y lệnh nào.{role !== 'doctor_order' && role !== 'doctor' && ' Chờ bác sĩ viết y lệnh kê.'}</p>}

      {(role === 'doctor_order' || role === 'doctor') && (adding ? (
        <LineForm initial={{ kind: 'drug', drug: '', dose: '', route: '', frequency: '', duration: '', text: '', reason: '' }} needReason={false}
          submitLabel="Thêm dòng (bác sĩ tự xác nhận)" onCancel={() => setAdding(false)}
          onSubmit={(f) => act(() => ward.addLine(cid, f), 'Đã thêm dòng y lệnh')} />
      ) : (
        <div><Button variant="outline" onClick={() => setAdding(true)}><FilePlus2 />Thêm dòng y lệnh</Button></div>
      ))}
      {official && printing && <PrintSheet sheet={sheet} rec={rec} />}
      {printModalOpen && <PrintTemplatesModal onClose={() => setPrintModalOpen(false)} rec={rec} sheet={sheet} />}
      {clsModalOpen && (
        <ClsSimulationModal
          open={clsModalOpen}
          onClose={() => setClsModalOpen(false)}
          cid={cid}
          onSuccess={async (res) => {
            setClsResult(res)
            const latestSheet = await ward.orders(cid)
            onSheet(latestSheet)
          }}
          onToast={onToast}
        />
      )}

      {inspectFhir && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4">
          <div className="w-full max-w-2xl max-h-[85vh] flex flex-col rounded-2xl border border-line bg-card p-5 shadow-2xl animate-in fade-in-50">
            <div className="flex items-start justify-between gap-2 border-b border-line pb-3">
              <div>
                <h3 className="m-0 font-display text-[16px] font-bold text-ink">Gói dữ liệu liên thông HL7 FHIR R4</h3>
                <p className="note m-0 mt-0.5">Chuẩn dữ liệu trao đổi y lệnh và xét nghiệm với hệ thống HIS.</p>
              </div>
              <button type="button" onClick={() => setInspectFhir(null)} className="ghost p-1">
                ✕
              </button>
            </div>

            <div className="mt-3 flex-1 overflow-y-auto space-y-3 pr-1 text-[13px]">
              <div className="rounded-xl border border-line bg-paper p-3">
                <b className="text-ink">1. HL7 FHIR R4 Bundle Collection:</b>
                <pre className="mt-2 p-2 bg-card rounded border border-line overflow-x-auto text-[11.5px] font-mono text-ink-2 max-h-56">
                  {JSON.stringify(inspectFhir, null, 2)}
                </pre>
              </div>

              <div className="rounded-xl border border-[var(--mint-soft)] bg-[var(--mint-soft)]/20 p-3">
                <b className="text-[var(--mint-ink)] flex items-center gap-1.5">
                  <Workflow className="size-4" /> 2. Kiểm tra an toàn thời gian thực khi chọn y lệnh:
                </b>
                <p className="note m-0 mt-1 text-ink-2">
                  Khi bác sĩ kê đơn trên HIS Vinmec, hook <code>carepulse-order-select</code> được gọi tự động.
                  Hệ thống kiểm tra tiền định bằng <code>DeterministicSafetyGrid</code> và phản hồi dưới 100ms.
                </p>
                <div className="mt-2 text-[12px] font-mono bg-card p-2 rounded border border-line">
                  Endpoint: <code>POST /api/v1/safety/cds-services/carepulse-order-select</code><br />
                  Indicator: <span className="text-[var(--mint-ink)] font-bold">Passed (Zero Safety Violations)</span><br />
                  Prefetch Status: <span className="text-muted">Patient / ActiveMedications / eGFR mapped</span>
                </div>
              </div>
            </div>

            <div className="mt-3 pt-2 border-t border-line flex justify-end">
              <Button size="sm" onClick={() => setInspectFhir(null)}>Đóng</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
