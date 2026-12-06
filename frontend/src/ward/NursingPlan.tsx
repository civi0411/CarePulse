// Tab Kế hoạch điều dưỡng (PRD F6, F7): mở khi y lệnh chính thức. AI đề xuất đầu mục NANDA-I · NOC · NIC,
// điều dưỡng chọn, sửa, viết thêm. Đầu mục cần chỉ định y khoa → đề nghị gửi bác sĩ (không nằm trong kế hoạch).
import { Activity, ArrowRightLeft, Check, CheckCircle2, Clock, Lock, PauseCircle, Plus, Send, ShieldAlert, Stethoscope, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Button } from '../components/ui/button'
import type { Diagnosis } from '../lib/api'
import type { RoleKey } from '../lib/roles'
import { MarFiveRightsValidator } from '../domain/policies/marFiveRightsValidator'
import { policyFor } from '../domain/policies/rolePolicy'
import { ward, type Authority, type CarePlanState, type CaseRecord, type FiveRights, type NursingTaskItem, type Plan, type PlanPayload } from '../lib/ward'
import { cn } from '../lib/utils'
import { pingActivity } from '../lib/activity'
import { ErrorNote, fmtTime, roleShort } from './bits'

const TIMEFRAMES = ['24 giờ', '48 giờ', '72 giờ', 'thời gian nằm viện']
type Act = { text: string; on: boolean; custom: boolean; auth?: Authority }
type Item = { id: string; code: string; name: string; nameEn: string; evidence: string
  noc: { code: string; name: string; target: number; time: string }[]; nic: { code: string; name: string; acts: Act[] }[] }
type Custom = { text: string; auth: Authority }

const fromDx = (d: Diagnosis): Item => ({
  id: d.id, code: d.code, name: d.name, nameEn: d.nameEn, evidence: d.evidence ?? '',
  noc: d.noc.map((n) => ({ code: n.code, name: n.name, target: n.default_target, time: n.default_timeframe })),
  nic: d.nic.map((n) => ({ code: n.code, name: n.name, acts: n.activities.map((text) => ({ text, on: true, custom: false })) })),
})
const fromPlan = (p: Plan): Item[] => p.diagnoses.map((d) => ({ ...d, nic: d.nic.map((n) => ({ ...n, acts: n.acts.map((a) => ({ ...a, on: true })) })) }))
const toPayload = (items: Item[], custom: Custom[], reviewed: boolean): PlanPayload => ({
  diagnoses: items.map((it) => ({ id: it.id, evidence: it.evidence, noc: it.noc.map(({ code, target, time }) => ({ code, target, time })),
    nic: it.nic.map((n) => ({ code: n.code, acts: n.acts.filter((a) => a.on).map((a) => a.text) })) })),
  custom: custom.map((c) => c.text), reviewed,
})

function NeedsOrder({ auth }: { auth?: Authority }) {
  if (auth?.authority !== 'ORDER_REQUIRED') return null
  return <span className="ml-1 inline-flex items-center gap-1 rounded bg-warn-soft px-1.5 text-[11.5px] font-semibold text-warn"><ArrowRightLeft className="size-3" aria-hidden />Cần y lệnh ({auth.matched.join(', ')}): sẽ chuyển thành đề nghị gửi bác sĩ</span>
}

function AddInput({ label, onAdd }: { label: string; onAdd: (text: string) => Promise<void> | void }) {
  const [v, setV] = useState('')
  const go = async () => { const t = v.trim(); if (!t) return; await onAdd(t.slice(0, 300)); setV('') }
  return (
    <div className="mt-1 flex flex-wrap gap-1.5">
      <input className="field min-w-[160px] flex-1" value={v} maxLength={300} placeholder={label} aria-label={label}
        onChange={(e) => setV(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); void go() } }} />
      <button type="button" className="ghost inline-flex items-center gap-1" onClick={() => void go()}><Plus className="size-3.5" />Thêm</button>
    </div>
  )
}

function PlanView({ plan }: { plan: Plan }) {
  return (
    <div className="grid gap-2">
      {plan.diagnoses.map((d, i) => (
        <section key={d.id} className="dxcard">
          <div className="code">NANDA-I {d.code} · {d.nameEn}</div><b>{i + 1}. {d.name}</b>
          {d.noc.map((n) => <div key={n.code} className="text-[14px]"><span className="code">NOC {n.code}</span> {n.name}: mục tiêu {n.target}/5 trong {n.time}</div>)}
          {d.nic.map((n) => (
            <div key={n.code} className="mt-1 text-[14px]"><b>NIC {n.code} {n.name}</b>
              <ul className="m-0 pl-5">{n.acts.map((a, k) => <li key={k}>{a.text}{a.custom && <span className="code ml-1">(điều dưỡng thêm)</span>}</li>)}</ul></div>
          ))}
        </section>
      ))}
      {plan.custom.length > 0 && <section className="dxcard"><b>Đầu mục điều dưỡng tự viết</b><ul className="m-0 pl-5">{plan.custom.map((c) => <li key={c}>{c}</li>)}</ul></section>}
      <p className="note m-0">Bản {plan.version} · lưu lúc {fmtTime(plan.savedAt)}</p>
    </div>
  )
}

const HOLD_REASONS = [
  'Người bệnh nôn ói sau uống',
  'Huyết áp tụt < 90/60 mmHg',
  'Chờ kết quả xét nghiệm Kali máu',
  'Bệnh nhân đi làm thủ thuật CLS',
  'Nghi ngờ phản ứng dị ứng / quá mẫn',
]

export function QuickBedsideVitalsBar({
  cid,
  rec,
  onToast,
  onChanged,
}: {
  cid: string
  rec: CaseRecord
  onToast: (m: string) => void
  onChanged: () => void
}) {
  const vMap = Object.fromEntries(rec.vitals.map((v) => [v.key, v.value]))
  const [spo2, setSpo2] = useState(vMap.spo2 ? String(vMap.spo2) : '')
  const [hr, setHr] = useState(vMap.hr ? String(vMap.hr) : '')
  const [sbp, setSbp] = useState(vMap.sbp ? String(vMap.sbp) : '')
  const [temp, setTemp] = useState(vMap.temp ? String(vMap.temp) : '')
  const [urine, setUrine] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    const next = Object.fromEntries(rec.vitals.map((v) => [v.key, v.value]))
    setSpo2(next.spo2 ? String(next.spo2) : '')
    setHr(next.hr ? String(next.hr) : '')
    setSbp(next.sbp ? String(next.sbp) : '')
    setTemp(next.temp ? String(next.temp) : '')
  }, [cid, rec.vitals])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    try {
      const payload: Record<string, number> = {}
      if (spo2.trim()) payload.spo2 = Number(spo2)
      if (hr.trim()) payload.hr = Number(hr)
      if (sbp.trim()) payload.sbp = Number(sbp)
      if (temp.trim()) payload.temp = Number(temp)
      if (urine.trim()) payload.urine_output_ml_hr = Number(urine)
      if (rec.weightKg) payload.weight_kg = rec.weightKg
      const res = await ward.recordVitals(cid, payload)
      if (res.aki_alert?.triggered) {
        onToast(`⚠️ Đã lưu & bật cảnh báo KDIGO AKI thiểu niệu (${res.aki_alert.ml_per_kg_hr} mL/kg/giờ) sang Bác sĩ!`)
      } else {
        onToast('Đã cập nhật sinh hiệu & nước tiểu tại giường.')
      }
      onChanged()
    } catch (err) {
      onToast(err instanceof Error ? err.message : 'Không lưu được sinh hiệu')
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="rounded-xl border border-line bg-card p-3.5">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <h3 className="m-0 flex items-center gap-1.5 font-display text-[14.5px] font-bold text-ink">
          <Activity className="size-4 text-sky" /> Nhập nhanh Sinh hiệu & Nước tiểu Foley Tại giường
        </h3>
        <span className="text-[12px] text-muted">Nước tiểu Foley &lt; 0,5 mL/kg/giờ sẽ báo ngay Bác sĩ (KDIGO AKI)</span>
      </div>
      <form onSubmit={(e) => void submit(e)} className="grid gap-2 sm:grid-cols-6 items-end text-[12.5px]">
        <label className="grid gap-0.5">
          <span className="text-muted">SpO₂ (%)</span>
          <input type="number" className="field tabular-nums" value={spo2} onChange={(e) => setSpo2(e.target.value)} placeholder="95" />
        </label>
        <label className="grid gap-0.5">
          <span className="text-muted">Mạch (l/p)</span>
          <input type="number" className="field tabular-nums" value={hr} onChange={(e) => setHr(e.target.value)} placeholder="88" />
        </label>
        <label className="grid gap-0.5">
          <span className="text-muted">HA tâm thu</span>
          <input type="number" className="field tabular-nums" value={sbp} onChange={(e) => setSbp(e.target.value)} placeholder="120" />
        </label>
        <label className="grid gap-0.5">
          <span className="text-muted">Nhiệt độ (°C)</span>
          <input type="number" step="0.1" className="field tabular-nums" value={temp} onChange={(e) => setTemp(e.target.value)} placeholder="37.0" />
        </label>
        <label className="grid gap-0.5">
          <span className="text-muted font-semibold text-ink">Nước tiểu Foley (mL/h)</span>
          <input type="number" step="1" className="field tabular-nums border-sky/40" value={urine} onChange={(e) => setUrine(e.target.value)} placeholder="vd: 20" />
        </label>
        <Button type="submit" size="sm" disabled={saving} className="min-h-[38px]">
          {saving ? 'Đang lưu...' : 'Lưu sinh hiệu'}
        </Button>
      </form>
      {rec.clinical_radar?.aki_oliguria_alert?.triggered && (
        <div role="alert" className="mt-2.5 rounded-lg border border-danger/35 bg-danger-soft px-3 py-2 text-[12.5px] font-semibold text-danger">
          {rec.clinical_radar.aki_oliguria_alert.message}
        </div>
      )}
    </section>
  )
}

export function NursingTaskBoard({ cid, role, rec, sheetVersion, onToast, onChanged }: { cid: string; role: RoleKey; rec?: CaseRecord; sheetVersion?: number; onToast: (m: string) => void; onChanged?: () => void }) {
  const [tasks, setTasks] = useState<NursingTaskItem[]>([])
  const [shiftFilter, setShiftFilter] = useState<'all' | 'urgent' | 'morning' | 'evening' | 'done'>('all')
  const [activeTask, setActiveTask] = useState<NursingTaskItem | null>(null)
  const [holdTaskTarget, setHoldTaskTarget] = useState<NursingTaskItem | null>(null)
  const [holdReason, setHoldReason] = useState('')
  const [holding, setHolding] = useState(false)
  const [fiveRights, setFiveRights] = useState<FiveRights>(() => MarFiveRightsValidator.createInitial())
  const [secondNurse, setSecondNurse] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const dualSignEnforced = Boolean(rec?.ward_feature_config?.high_alert_dual_sign_enforced)

  const load = () => {
    ward.tasks(cid)
      .then(setTasks)
      .catch((e) => setErr((e instanceof Error ? e.message : String(e))))
  }

  useEffect(() => { load() }, [cid, sheetVersion])

  const complete = async () => {
    if (!activeTask) return
    const check = MarFiveRightsValidator.validate(fiveRights, Boolean(activeTask.requires_double_check), dualSignEnforced, secondNurse)
    if (!check.valid) {
      setErr(check.errorMessage)
      return
    }
    setSubmitting(true)
    setErr(null)
    try {
      await ward.completeTask(cid, activeTask.task_id, fiveRights, secondNurse.trim() || undefined)
      onToast(`Đã ghi nhận thực hiện: ${activeTask.title}`)
      setActiveTask(null)
      setFiveRights(MarFiveRightsValidator.createInitial())
      setSecondNurse('')
      load()
      onChanged?.()
    } catch (e: unknown) {
      setErr((e instanceof Error ? e.message : String(e)) || 'Lỗi khi hoàn tất nhiệm vụ')
    } finally {
      setSubmitting(false)
    }
  }

  const handleHoldTask = async () => {
    if (!holdTaskTarget || !holdReason.trim()) return
    setHolding(true)
    setErr(null)
    try {
      await ward.holdTask(cid, holdTaskTarget.task_id, holdReason.trim())
      onToast(`Đã ghi nhận hoãn cữ thuốc: ${holdTaskTarget.title}`)
      setHoldTaskTarget(null)
      load()
      onChanged?.()
    } catch (e: unknown) {
      setErr((e instanceof Error ? e.message : String(e)) || 'Lỗi khi hoãn cữ y lệnh')
    } finally {
      setHolding(false)
    }
  }

  const completedCount = tasks.filter((t) => t.status === 'COMPLETED').length
  const heldCount = tasks.filter((t) => t.status === 'HELD').length
  const lockedCount = tasks.filter((t) => !!t.lock_reason && t.status !== 'HELD').length

  const filteredTasks = tasks.filter((t) => {
    if (shiftFilter === 'done') return t.status === 'COMPLETED'
    if (shiftFilter === 'urgent') return t.status === 'PENDING' && (t.scheduled_time === 'STAT' || Boolean(t.ysite_alert) || Boolean(t.soft_blood_culture_reminder))
    if (shiftFilter === 'morning') return t.status !== 'COMPLETED' && ['06:00', '08:00', '12:00'].includes(t.scheduled_time)
    if (shiftFilter === 'evening') return t.status !== 'COMPLETED' && ['14:00', '16:00', '18:00', '20:00', '00:00'].includes(t.scheduled_time)
    return true
  })

  const translateLockReason = (reason: string) =>
    reason.includes('GATE_4') ? 'Chờ Bác sĩ ký duyệt y lệnh chính thức' : reason

  return (
    <section className="rounded-xl border border-line bg-card p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
        <div>
          <h2 className="m-0 flex items-center gap-2 font-display text-[16px] font-bold text-ink">
            <Clock className="size-4 text-sky" aria-hidden />
            Lịch Thực Hiện Y Lệnh MAR 24 Giờ (Chuẩn 5 Đúng)
          </h2>
          <p className="note m-0 mt-0.5 text-ink-2">
            Tự động phân rã theo khung giờ ca trực từ y lệnh đã duyệt.
          </p>
        </div>
        <div className="flex items-center gap-2 text-[12px] tabular-nums">
          <span className="rounded-full bg-paper px-2.5 py-1 border border-line font-medium">
            Tổng: <b>{tasks.length}</b>
          </span>
          <span className="rounded-full bg-ok-soft text-ok px-2.5 py-1 font-semibold">
            Đã xong: <b>{completedCount}</b>
          </span>
          {heldCount > 0 && (
            <span className="rounded-full bg-warn-soft text-warn px-2.5 py-1 font-semibold flex items-center gap-1 border border-warn/30">
              <PauseCircle className="size-3" /> Hoãn cữ: <b>{heldCount}</b>
            </span>
          )}
          {lockedCount > 0 && (
            <span className="rounded-full bg-warn-soft text-warn px-2.5 py-1 font-semibold flex items-center gap-1">
              <Lock className="size-3" /> Chờ duyệt: <b>{lockedCount}</b>
            </span>
          )}
        </div>
      </div>

      {/* Bộ lọc ca trực */}
      <div className="mt-3 flex flex-wrap gap-1.5" role="radiogroup" aria-label="Lọc theo khung giờ ca trực">
        {[
          { key: 'all', label: `Tất cả (${tasks.length})` },
          { key: 'urgent', label: 'Cần chú ý / STAT' },
          { key: 'morning', label: 'Ca Sáng (06h–12h)' },
          { key: 'evening', label: 'Ca Chiều–Đêm (14h–00h)' },
          { key: 'done', label: `Đã xong (${completedCount})` },
        ].map((f) => (
          <button
            key={f.key}
            type="button"
            role="radio"
            aria-checked={shiftFilter === f.key}
            onClick={() => setShiftFilter(f.key as typeof shiftFilter)}
            className={cn('ghost text-[12px]', shiftFilter === f.key && '!border-ink !bg-ink !text-bg')}
          >
            {f.label}
          </button>
        ))}
      </div>

      {err && <div className="mt-3"><ErrorNote msg={err} onClose={() => setErr(null)} /></div>}

      <div className="mt-3 grid gap-2.5">
        {filteredTasks.map((t) => {
          const isDone = t.status === 'COMPLETED'
          const isHeld = t.status === 'HELD'
          const isLocked = Boolean(t.lock_reason) && !isHeld
          const isCancelled = t.status === 'CANCELLED'
          const ysite = t.ysite_alert

          return (
            <div
              key={t.task_id}
              className={cn(
                'flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-xl border p-3.5 transition-colors',
                isDone ? 'border-line/70 bg-paper/60 opacity-75'
                : isHeld ? 'border-warn/50 bg-warn-soft/35'
                : isCancelled ? 'border-danger/30 bg-danger-soft/20 opacity-70'
                : isLocked ? 'border-warn/30 bg-warn-soft/15'
                : 'border-line bg-paper',
              )}
            >
              <div className="flex items-start gap-3 flex-1 min-w-0">
                <span className="code font-bold min-w-[56px] text-center text-[13px] bg-card px-2 py-1.5 rounded-lg border border-line tabular-nums">
                  {t.scheduled_time}
                </span>
                <div className="flex-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className={cn('text-[14.5px] font-bold text-ink', isCancelled && 'line-through')}>{t.title}</span>
                    {t.diff_badge === 'NEW' && (
                      <span className="rounded bg-sky-soft px-2 py-0.5 text-[11px] font-bold text-sky-ink border border-sky/30">MỚI KÊ</span>
                    )}
                    {t.diff_badge === 'MODIFIED' && (
                      <span className="rounded bg-warn-soft px-2 py-0.5 text-[11px] font-bold text-warn border border-warn/30">ĐỔI LIỀU</span>
                    )}
                    {t.diff_badge === 'STOPPED' && (
                      <span className="rounded bg-danger-soft px-2 py-0.5 text-[11px] font-bold text-danger border border-danger/30">ĐÃ NGỪNG</span>
                    )}
                    {isHeld && (
                      <span className="inline-flex items-center gap-1 rounded bg-warn-soft px-2 py-0.5 text-[11px] font-bold text-warn border border-warn/40">
                        <PauseCircle className="size-3" /> ĐÃ HOÃN CỮ
                      </span>
                    )}
                    {t.requires_double_check && (
                      <span className="inline-flex items-center gap-1 rounded bg-danger-soft px-2 py-0.5 text-[11px] font-bold text-danger border border-danger/30">
                        <ShieldAlert className="size-3" /> Thuốc Nguy Cơ Cao
                      </span>
                    )}
                    {isLocked && t.lock_reason && (
                      <span className="inline-flex items-center gap-1 rounded bg-warn-soft px-2 py-0.5 text-[11px] font-semibold text-warn">
                        <Lock className="size-3" /> {translateLockReason(t.lock_reason)}
                      </span>
                    )}
                  </div>

                  {ysite && (
                    <div className={cn(
                      'mt-1.5 rounded-lg border px-2.5 py-1.5 text-[12px] font-semibold',
                      ysite.severity === 'HARD_BLOCK_NEONATE' ? 'border-danger/45 bg-danger-soft text-danger' : 'border-warn/40 bg-warn-soft text-warn',
                    )}>
                      {ysite.message}
                    </div>
                  )}

                  {t.soft_blood_culture_reminder && !isDone && (
                    <div className="mt-1.5 rounded-lg border border-sky/30 bg-sky-soft/60 px-2.5 py-1.5 text-[12px] text-sky-ink">
                      {t.soft_blood_culture_reminder}
                    </div>
                  )}

                  {t.description && <p className="m-0 mt-1 text-[12.5px] text-muted">{t.description}</p>}
                  {isHeld && (
                    <p className="m-0 mt-1 text-[12px] text-warn bg-warn-soft/50 p-1.5 rounded border border-warn/30 font-medium">
                      Lý do hoãn cữ: {t.held_reason || t.lock_reason || 'Điều dưỡng tạm hoãn cữ theo dõi lâm sàng'}
                    </p>
                  )}
                  {isDone && (
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-[11.5px] text-muted">
                      <span className="inline-flex items-center gap-1 text-ok font-medium">
                        <CheckCircle2 className="size-3.5" /> Đã thực hiện bởi {t.executed_by}
                      </span>
                      {t.double_check_nurse_id && <span>· ĐD đối kiểm: <b>{t.double_check_nurse_id}</b></span>}
                      {t.five_rights && <span className="code">5 Đúng: Đạt</span>}
                    </div>
                  )}
                </div>
              </div>

              {!isDone && !isHeld && !isLocked && !isCancelled && policyFor(role).canRecordVitalsAndMar() && (
                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <Button
                    size="sm"
                    className="min-h-[44px] px-4"
                    onClick={() => {
                      setFiveRights(MarFiveRightsValidator.createInitial())
                      setSecondNurse('')
                      setActiveTask(t)
                      setErr(null)
                    }}
                  >
                    <Check className="size-4 mr-1" /> Xác nhận 5 Đúng
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    className="min-h-[44px] border-warn/40 text-warn hover:bg-warn-soft"
                    onClick={() => { setHoldTaskTarget(t); setHoldReason(''); setErr(null) }}
                  >
                    <PauseCircle className="size-4 mr-1" /> Hoãn cữ
                  </Button>
                </div>
              )}
            </div>
          )
        })}
      </div>

      {holdTaskTarget && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Hoãn Cữ Thuốc Tại Giường"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
          onKeyDown={(e) => { if (e.key === 'Escape' && !holding) setHoldTaskTarget(null) }}
          onClick={(e) => { if (e.target === e.currentTarget && !holding) setHoldTaskTarget(null) }}
        >
          <div className="w-full max-w-md rounded-2xl border border-line bg-card p-5 shadow-2xl">
            <div className="flex items-start justify-between gap-2 border-b border-line pb-3">
              <div>
                <h3 className="m-0 font-display text-[16px] font-bold text-warn flex items-center gap-1.5">
                  <PauseCircle className="size-5" /> Hoãn Cữ Thuốc Tại Giường
                </h3>
                <p className="note m-0 mt-0.5">{holdTaskTarget.title} ({holdTaskTarget.scheduled_time})</p>
              </div>
              <button type="button" onClick={() => setHoldTaskTarget(null)} className="ghost p-1"><X className="size-4" /></button>
            </div>
            <div className="mt-3 grid gap-2.5 text-[13px]">
              <p className="text-muted m-0">Chọn nhanh lý do lâm sàng:</p>
              <div className="flex flex-wrap gap-1">
                {HOLD_REASONS.map((r) => (
                  <button key={r} type="button" onClick={() => setHoldReason(r)} className="text-[11.5px] rounded-full border border-line bg-paper px-2 py-1 text-ink hover:border-ink">
                    {r}
                  </button>
                ))}
              </div>
              <label className="grid gap-1 text-[13px] font-medium text-ink">
                Lý do hoãn cữ (bắt buộc):
                <textarea className="field min-h-16 text-[14px]" value={holdReason} onChange={(e) => setHoldReason(e.target.value)} autoFocus required />
              </label>
            </div>
            <div className="mt-4 flex justify-end gap-2">
              <Button variant="outline" onClick={() => setHoldTaskTarget(null)}>Hủy</Button>
              <Button disabled={holding || holdReason.trim().length < 3} onClick={handleHoldTask}>
                {holding ? 'Đang lưu...' : 'Xác Nhận Hoãn Cữ'}
              </Button>
            </div>
          </div>
        </div>
      )}

      {activeTask && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Bảng Kiểm 5 Đúng & Ghi Giờ Thực Hiện"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
          onKeyDown={(e) => { if (e.key === 'Escape' && !submitting) setActiveTask(null) }}
          onClick={(e) => { if (e.target === e.currentTarget && !submitting) setActiveTask(null) }}
        >
          <div className="w-full max-w-lg rounded-2xl border border-line bg-card p-5 shadow-2xl">
            <div className="flex items-start justify-between gap-2 border-b border-line pb-3">
              <div>
                <h3 className="m-0 font-display text-[16px] font-bold text-ink">Bảng Kiểm 5 Đúng & Ghi Giờ Thực Hiện</h3>
                <p className="note m-0 mt-0.5">{activeTask.title}</p>
              </div>
              <button type="button" onClick={() => setActiveTask(null)} className="ghost p-1"><X className="size-4" /></button>
            </div>

            <div className="mt-3 grid gap-2.5 text-[13px]">
              <div className="rounded-xl border border-line bg-paper p-3 grid gap-2">
                <b className="text-ink">Bảng kiểm 5 Đúng:</b>
                {[
                  { key: 'right_patient', label: '1. Đúng người bệnh (Họ tên, năm sinh, số giường)' },
                  { key: 'right_drug', label: '2. Đúng thuốc (Đối chiếu nhãn & hoạt chất)' },
                  { key: 'right_dose', label: '3. Đúng liều lượng' },
                  { key: 'right_route', label: '4. Đúng đường dùng & tốc độ truyền' },
                  { key: 'right_time', label: '5. Đúng thời điểm' },
                ].map(({ key, label }) => (
                  <label key={key} className="flex items-center gap-2 cursor-pointer min-h-[32px]">
                    <input
                      type="checkbox"
                      checked={fiveRights[key as keyof FiveRights] as boolean}
                      onChange={(e) => setFiveRights((prev) => ({ ...prev, [key]: e.target.checked }))}
                      className="size-4 rounded border-line"
                    />
                    <span className="text-ink">{label}</span>
                  </label>
                ))}
              </div>

              {activeTask.requires_double_check && (
                <div className="rounded-xl border border-warn/40 bg-warn-soft/35 p-3 grid gap-1.5">
                  <b className="flex items-center gap-1.5 text-warn">
                    <ShieldAlert className="size-4" /> Thuốc Nguy Cơ Cao (Lưu ý an toàn 5 Đúng)
                  </b>
                  <p className="note m-0 text-ink-2">
                    {dualSignEnforced
                      ? 'Bệnh viện yêu cầu nhập mã Điều dưỡng thứ hai cùng đối kiểm.'
                      : 'Chế độ tiêu chuẩn: kiểm tra kỹ liều và tốc độ truyền (nhập mã ĐD đối kiểm nếu có).'}
                  </p>
                  {dualSignEnforced && (
                    <input
                      type="text"
                      value={secondNurse}
                      onChange={(e) => setSecondNurse(e.target.value)}
                      placeholder="Nhập mã Điều dưỡng đối kiểm (vd: dd-02)"
                      className="field mt-1"
                      required
                    />
                  )}
                </div>
              )}
            </div>

            {err && <div className="mt-3"><ErrorNote msg={err} onClose={() => setErr(null)} /></div>}

            <div className="mt-4 flex justify-end gap-2">
              <Button variant="outline" onClick={() => setActiveTask(null)}>Hủy</Button>
              <Button
                className="min-h-[44px]"
                disabled={
                  submitting ||
                  !MarFiveRightsValidator.validate(
                    fiveRights,
                    Boolean(activeTask.requires_double_check),
                    dualSignEnforced,
                    secondNurse,
                  ).valid
                }
                onClick={complete}
              >
                {submitting ? 'Đang lưu...' : 'Xác Nhận Đã Thực Hiện'}
              </Button>
            </div>
          </div>
        </div>
      )}
    </section>
  )
}

export function NursingPlan({ cid, role, version, onToast, onChanged }: { cid: string; role: RoleKey; version: number; onToast: (m: string) => void; onChanged: () => void }) {
  const [st, setSt] = useState<CarePlanState | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [picked, setPicked] = useState<Set<string>>(new Set())
  const [items, setItems] = useState<Item[] | null>(null)
  const [custom, setCustom] = useState<Custom[]>([])
  const [reviewed, setReviewed] = useState(false)
  const [comment, setComment] = useState('')

  useEffect(() => {
    let alive = true
    ward.careplan(cid).then((s) => {
      if (!alive) return
      setSt(s)
      setPicked(new Set(s.suggestions?.diagnoses.map((d) => d.id) ?? []))
      setItems(s.plan ? fromPlan(s.plan) : null)
      setCustom(s.plan ? s.plan.custom.map((text) => ({ text, auth: { authority: 'AUTONOMOUS', matched: [] } })) : [])
      setReviewed(false)
    }).catch((e) => alive && setErr((e instanceof Error ? e.message : String(e))))
    return () => { alive = false }
  }, [cid, version])

  if (!st) return <p className="text-muted">{err ?? 'Đang tải kế hoạch…'}</p>
  const nurse = role === 'nurse'
  const edit = (f: (xs: Item[]) => Item[]) => { setItems((xs) => (xs ? f(structuredClone(xs)) : xs)); setReviewed(false) }
  const classify = (t: string) => ward.classify(t).catch((): Authority => ({ authority: 'AUTONOMOUS', matched: [] }))

  const save = async () => {
    if (!items) return
    try {
      const r = await ward.savePlan(cid, toPayload(items, custom, reviewed))
      setSt(r); setItems(r.plan ? fromPlan(r.plan) : null); setCustom(r.plan?.custom.map((text) => ({ text, auth: { authority: 'AUTONOMOUS', matched: [] } })) ?? [])
      setReviewed(false); setErr(null)
      onToast(r.moved?.length ? `Đã lưu kế hoạch. ${r.moved.length} đầu mục cần y lệnh đã chuyển thành đề nghị gửi bác sĩ` : 'Đã lưu kế hoạch điều dưỡng')
      onChanged()
    } catch (e) { setErr(e instanceof Error ? (e instanceof Error ? e.message : String(e)) : 'Không lưu được') }
  }
  const sendRequest = async (text: string) => {
    try { setSt(await ward.request(cid, text)); onToast('Đã gửi đề nghị cho bác sĩ viết y lệnh'); onChanged() } catch (e) { setErr(e instanceof Error ? (e instanceof Error ? e.message : String(e)) : 'Không gửi được') }
  }
  const sendComment = async () => {
    try { setSt(await ward.commentPlan(cid, comment)); setComment(''); pingActivity(cid); onToast('Đã gửi góp ý cho điều dưỡng') } catch (e) { setErr(e instanceof Error ? (e instanceof Error ? e.message : String(e)) : 'Không gửi được') }
  }

  return (
    <div className="grid gap-3" data-mod="2">
      <ErrorNote msg={err} onClose={() => setErr(null)} />
      {st.locked ? (
        <section className="flex items-start gap-2 rounded-2xl border border-line bg-paper px-4 py-3">
          <Lock className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden />
          <div><b>Kế hoạch đang khóa.</b> <span className="text-muted">{st.lockReason}</span></div>
        </section>
      ) : st.stale && (
        <p className="m-0 rounded-2xl bg-warn-soft px-4 py-2 text-[13.5px] text-warn">Y lệnh đã có thay đổi sau lần lưu kế hoạch gần nhất. Điều dưỡng rà lại kế hoạch.</p>
      )}

      {!st.locked && st.suggestions && (
        <section className="answer" data-mod="2">
          <div className="mod"><b>02</b>Đề xuất từ hồ sơ và y lệnh chính thức</div>
          <div className="mb-2 flex flex-wrap gap-1.5">{st.suggestions.facts.map((f) => <span key={f.label} className={`fact${f.risk ? ' risk' : ''}`}>{f.label}</span>)}</div>
          {st.suggestions.fromOrders.length > 0 && <>
            <div className="h-sm">Theo dõi khi thực hiện y lệnh</div>
            <ul className="m-0 grid gap-1 pl-5 text-[14px]">{st.suggestions.fromOrders.map((f, i) => <li key={i}><b>{f.order.length > 60 ? f.order.slice(0, 60) + '…' : f.order}:</b> {f.text}</li>)}</ul>
          </>}
          {nurse && !items && st.suggestions.diagnoses.length === 0 && (
            <p className="m-0 text-[14px]">Không có nhóm can thiệp CP03 nào đủ liên quan tới hồ sơ này, nên không gợi ý chẩn đoán. Điều dưỡng tự lập kế hoạch từ thư viện NANDA-I · NOC · NIC.</p>
          )}
          {nurse && !items && st.suggestions.diagnoses.length > 0 && <>
            <div className="h-sm">Chẩn đoán điều dưỡng gợi ý (bỏ tích nếu không phù hợp)</div>
            <div className="grid gap-2">
              {st.suggestions.diagnoses.map((d, i) => (
                <label key={d.id} className="dxopt">
                  <input type="checkbox" checked={picked.has(d.id)} onChange={() => setPicked((p) => { const n = new Set(p); if (n.has(d.id)) n.delete(d.id); else n.add(d.id); return n })} />
                  <span className="min-w-0 flex-1"><b>{d.name}</b> <span className="code">NANDA-I {d.code}</span>
                    <span className="block text-[13px] text-muted">Căn cứ: {d.evidence}</span>
                    <span className="block text-[12px] text-muted">{d.processTitle}{d.page ? `, tr.${d.page}` : ''}</span></span>
                  <span className="text-[12px] whitespace-nowrap text-muted">Ưu tiên {i + 1}</span>
                </label>
              ))}
            </div>
            <div className="mt-3"><Button disabled={!picked.size} onClick={() => setItems(st.suggestions!.diagnoses.filter((d) => picked.has(d.id)).map(fromDx))}>Tạo kế hoạch từ đầu mục đã chọn</Button></div>
          </>}
          <p className="note mt-3 mb-0">Thư viện NANDA-I · NOC · NIC (CP03) {st.approval}. Gợi ý bằng truy xuất ngữ nghĩa trên CP03; điều dưỡng tự lập kế hoạch, AI chỉ đề xuất.</p>
        </section>
      )}

      {nurse && !st.locked && items && (
        <section className="grid gap-2">
          <h2 className="m-0 font-display text-[17px] font-bold">Kế hoạch điều dưỡng {st.plan ? `(bản ${st.plan.version})` : '(chưa lưu)'}</h2>
          {items.map((it, i) => (
            <section key={it.id} className="dxcard">
              <div className="flex items-start justify-between gap-2">
                <div><div className="code">NANDA-I {it.code} · {it.nameEn}</div><b>{i + 1}. {it.name}</b>{it.evidence && <span className="block text-[13px] text-muted">Căn cứ: {it.evidence}</span>}</div>
                <button type="button" className="ghost inline-flex items-center gap-1" onClick={() => edit((xs) => xs.filter((_, k) => k !== i))}><X className="size-3.5" />Bỏ</button>
              </div>
              {it.noc.map((n, ni) => (
                <div key={n.code} className="mt-2 text-[14px]">
                  <span className="code">NOC {n.code}</span> {n.name}: mục tiêu{' '}
                  <select className="field" aria-label={`Điểm mục tiêu ${n.name}`} value={n.target} onChange={(e) => edit((xs) => { xs[i].noc[ni].target = +e.target.value; return xs })}>
                    {[1, 2, 3, 4, 5].map((v) => <option key={v} value={v}>{v}/5</option>)}
                  </select>{' '}trong{' '}
                  <select className="field" aria-label={`Thời hạn ${n.name}`} value={n.time} onChange={(e) => edit((xs) => { xs[i].noc[ni].time = e.target.value; return xs })}>
                    {[...new Set([n.time, ...TIMEFRAMES])].map((t) => <option key={t}>{t}</option>)}
                  </select>
                </div>
              ))}
              {it.nic.map((n, ki) => (
                <div key={n.code} className="mt-3 text-[14px]">
                  <div className="font-semibold"><span className="code mr-1">NIC {n.code}</span>{n.name}</div>
                  {n.acts.map((a, ai) => (
                    <label key={ai} className={`act${a.on ? '' : ' off'}`}>
                      <input type="checkbox" checked={a.on} onChange={() => edit((xs) => { xs[i].nic[ki].acts[ai].on = !a.on; return xs })} />
                      <span>{a.text}{a.custom && <span className="code ml-1">(tự thêm)</span>}<NeedsOrder auth={a.auth} /></span>
                    </label>
                  ))}
                  <AddInput label={`Thêm hoạt động cho ${n.name}`} onAdd={async (t) => { const auth = await classify(t); edit((xs) => { xs[i].nic[ki].acts.push({ text: t, on: true, custom: true, auth }); return xs }) }} />
                </div>
              ))}
            </section>
          ))}
          <section className="dxcard">
            <b>Đầu mục điều dưỡng tự viết</b>
            <ul className="m-0 grid list-none gap-1 p-0 text-[14px]">
              {custom.map((c, k) => (
                <li key={k} className="flex items-start gap-2"><span className="flex-1">{c.text}<NeedsOrder auth={c.auth} /></span>
                  <button type="button" className="ghost" aria-label={`Bỏ ${c.text}`} onClick={() => { setCustom((xs) => xs.filter((_, j) => j !== k)); setReviewed(false) }}><X className="size-3.5" /></button></li>
              ))}
            </ul>
            <AddInput label="Viết thêm đầu mục (vd. hướng dẫn người nhà…)" onAdd={async (t) => { const auth = await classify(t); setCustom((xs) => [...xs, { text: t, auth }]); setReviewed(false) }} />
          </section>
          <label className="review flex cursor-pointer items-start gap-2 font-semibold">
            <input type="checkbox" checked={reviewed} disabled={!items.length} onChange={(e) => setReviewed(e.target.checked)} />
            Tôi đã rà soát kế hoạch này và chịu trách nhiệm về nội dung
          </label>
          <div className="flex flex-wrap gap-2">
            <Button disabled={!reviewed || !items.length} onClick={save}>Lưu kế hoạch điều dưỡng</Button>
            {!st.plan && <Button variant="outline" onClick={() => setItems(null)}>Chọn lại chẩn đoán</Button>}
          </div>
        </section>
      )}

      {(!nurse || st.locked) && st.plan && (
        <section className={cn('grid gap-2', st.locked && 'opacity-70')}>
          <h2 className="m-0 font-display text-[17px] font-bold">Kế hoạch điều dưỡng đã lưu{st.locked && ' (tạm khóa)'}</h2>
          <PlanView plan={st.plan} />
        </section>
      )}
      {!nurse && !st.plan && !st.locked && <p className="m-0 text-muted">Điều dưỡng chưa lưu kế hoạch. {policyFor(role).isDoctor ? 'Bác sĩ xem và góp ý sau khi có kế hoạch.' : 'Dược sĩ lâm sàng không tham gia kế hoạch điều dưỡng.'}</p>}

      {nurse && (
        <section className="rounded-2xl border border-line bg-card p-3">
          <b className="flex items-center gap-1.5"><Stethoscope className="size-4" aria-hidden />Đề nghị chỉ định gửi bác sĩ</b>
          <p className="note m-0">Thuốc, truyền dịch, chế độ ăn, xét nghiệm, thở oxy… cần y lệnh: gửi đề nghị, bác sĩ thêm vào phiếu y lệnh.</p>
          <AddInput label="Nội dung đề nghị (không ghi họ tên, mã người bệnh)" onAdd={sendRequest} />
        </section>
      )}
      {st.requests.length > 0 && (
        <section className="rounded-2xl border border-line bg-paper p-3 text-[14px]">
          <b>Đề nghị đã gửi</b>
          <ul className="m-0 mt-1 grid list-none gap-1 p-0">{st.requests.map((r) => (
            <li key={r.id} className="flex flex-wrap gap-2"><span className="code">{r.id}</span><span className="flex-1">{r.text}</span>
              <span className={cn('text-[12.5px]', r.status === 'open' ? 'text-warn' : 'text-muted')}>{r.status === 'open' ? 'Chờ bác sĩ' : r.status === 'accepted' ? `Đã thành dòng ${r.lineId}` : 'Bác sĩ không chỉ định'}</span></li>
          ))}</ul>
        </section>
      )}

      {(st.comments.length > 0 || role === 'doctor_order') && (
        <section className="rounded-2xl border border-line bg-card p-3 text-[14px]">
          <b>Góp ý của bác sĩ cho kế hoạch</b>
          <ul className="m-0 mt-1 grid list-none gap-1 p-0">{st.comments.map((c, i) => <li key={i}><span className="text-muted">{roleShort(c.role)} · {fmtTime(c.at)}{c.planVersion ? ` · bản ${c.planVersion}` : ''}:</span> {c.text}</li>)}</ul>
          {role === 'doctor_order' && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              <input className="field min-w-[200px] flex-1" value={comment} maxLength={1000} placeholder="Góp ý cho điều dưỡng (bác sĩ chỉ xem, không sửa kế hoạch)" aria-label="Góp ý kế hoạch"
                onChange={(e) => setComment(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && comment.trim()) { e.preventDefault(); void sendComment() } }} />
              <Button size="sm" disabled={!comment.trim()} onClick={sendComment}><Send />Gửi góp ý</Button>
            </div>
          )}
        </section>
      )}
    </div>
  )
}
