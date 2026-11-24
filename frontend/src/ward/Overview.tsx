// Tab Tổng quan: Bố cục tinh gọn "3 giây nắm ca bệnh" + AI Hỗ trợ xuất ra trực tiếp (không cần chat).
import { Activity, ArrowDown, ArrowUp, Check, ChevronDown, Cpu, Pencil, Radio, ShieldAlert, Sparkles, X } from 'lucide-react'
import { useState } from 'react'
import { Button } from '../components/ui/button'
import { getActingRole, ward, type CaseRecord } from '../lib/ward'
import { cn } from '../lib/utils'
import { CoverageBar, ErrorNote, FalsificationCard, RejectedOptionsCard, Sources } from './bits'

const num = (v: number) => v.toLocaleString('vi-VN', { maximumFractionDigits: 2 })

function Card({ title, children, className }: { title: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={cn('rounded-2xl border border-line bg-card p-4 shadow-[var(--shadow-1)]', className)}>
      <h2 className="m-0 mb-2 font-display text-[15.5px] font-bold">{title}</h2>
      {children}
    </section>
  )
}

function CollapsibleSection({
  title,
  badge,
  defaultOpen = false,
  children,
}: {
  title: string
  badge?: string
  defaultOpen?: boolean
  children: React.ReactNode
}) {
  return (
    <details
      open={defaultOpen}
      className="group lg:col-span-2 rounded-2xl border border-line bg-card shadow-[var(--shadow-1)] open:pb-4"
    >
      <summary className="flex cursor-pointer list-none items-center justify-between gap-2 px-4 py-3 select-none hover:bg-soft/40 rounded-2xl">
        <span className="font-display text-[15px] font-bold text-ink">{title}</span>
        <span className="flex items-center gap-2">
          {badge && (
            <span className="rounded-full border border-line bg-soft px-2.5 py-0.5 text-[11.5px] font-medium text-ink-2">
              {badge}
            </span>
          )}
          <ChevronDown className="size-4 text-muted transition-transform group-open:rotate-180" />
        </span>
      </summary>
      <div className="px-4 pt-1">{children}</div>
    </details>
  )
}

export function Overview({ rec, single, onReload, onToast }: { rec: CaseRecord; single?: boolean; onReload?: () => void; onToast?: (m: string) => void }) {
  const { curb65, stepDown } = rec.assessment
  const sources = rec.sources
  const roleKey = getActingRole()
  const isDoctor = roleKey === 'doctor' || roleKey === 'doctor_order'
  const canonicalRole = isDoctor ? 'doctor_order' : roleKey === 'pharmacist' || roleKey === 'doctor_drug' ? 'doctor_drug' : 'nurse'
  const directive = rec.clinicalBrief?.role_directives?.[canonicalRole]

  const primaryDx = rec.diagnoses.find((d) => d.primary) ?? rec.diagnoses[0]
  const comorbidities = rec.diagnoses.filter((d) => d !== primaryDx)

  const [editingDx, setEditingDx] = useState(false)
  const [dxIcd10, setDxIcd10] = useState(primaryDx?.icd10 || '')
  const [dxTitle, setDxTitle] = useState(primaryDx?.title || '')
  const [dxReason, setDxReason] = useState('')
  const [dxComorbs, setDxComorbs] = useState(comorbidities.map((c) => `${c.icd10} ${c.title}`).join(', '))
  const [savingDx, setSavingDx] = useState(false)
  const [dxErr, setDxErr] = useState<string | null>(null)

  const handleSaveDiagnosis = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!dxIcd10.trim() || !dxTitle.trim() || !dxReason.trim()) return
    setSavingDx(true)
    setDxErr(null)
    try {
      const comorbList = dxComorbs.split(',').map((s) => s.trim()).filter(Boolean)
      await ward.updateDiagnosis(rec.id, dxIcd10.trim(), dxTitle.trim(), dxReason.trim(), comorbList)
      onToast?.('Đã cập nhật chẩn đoán. AI đã tự động tái lập phác đồ y lệnh và kế hoạch điều dưỡng.')
      setEditingDx(false)
      onReload?.()
    } catch (err: unknown) {
      setDxErr((err instanceof Error ? err.message : String(err)) || 'Lỗi khi cập nhật chẩn đoán')
    } finally {
      setSavingDx(false)
    }
  }

  const isDegraded = rec.evidenceBundle?.retrieval_mode === 'DEGRADED' || rec.evidenceBundle?.coverage_status?.safety_fail_closed
  const rejectedCount = rec.evidenceBundle?.rejected_options?.length ?? 0
  const hasSafetyAlert = rejectedCount > 0 || Boolean(rec.evidenceBundle?.coverage_status?.safety_fail_closed)
  const regimenCount = rec.clinicalBrief?.regimen_options?.length ?? 0

  return (
    <div className={cn('grid gap-3', single ? 'grid-cols-1 [&>*]:!col-span-1' : 'lg:grid-cols-2')}>
      {isDegraded && (
        <div role="alert" className="lg:col-span-2 flex items-center gap-2.5 rounded-xl border border-amber-500/40 bg-amber-500/10 px-3.5 py-2.5 text-[13px] text-amber-950">
          <ShieldAlert className="size-4 shrink-0 text-amber-600" />
          <span>
            <b>Chế độ an toàn chuẩn:</b> Một số dữ liệu xét nghiệm/dị ứng chưa đầy đủ hoặc tri thức nâng cao gián đoạn — cần Bác sĩ & Dược sĩ đối kiểm trước khi ký.
          </span>
        </div>
      )}

      {/* 1. AI HỖ TRỢ CA BỆNH (Tóm tắt việc ưu tiên & cảnh báo theo đúng vai trò, không cần mở chat) */}
      {directive && (
        <section className="lg:col-span-2 rounded-2xl border border-primary/25 bg-primary/[0.03] p-4 shadow-[var(--shadow-1)]">
          <div className="mb-2 flex flex-wrap items-center gap-2 text-[12px]">
            <span className="inline-flex items-center gap-1.5 font-display text-[15px] font-bold text-ink">
              <Sparkles className="size-4 text-primary" />
              AI Hỗ trợ Ca bệnh · {directive.role_title_vi}
            </span>
            {rec.clinicalBrief && (
              <span className={cn('rounded-full px-2.5 py-0.5 font-semibold', rec.clinicalBrief.is_inpatient ? 'bg-[var(--sky-soft)] text-[var(--sky-ink)]' : 'bg-[var(--mint-soft)] text-[var(--mint-ink)]')}>
                {rec.clinicalBrief.care_mode_label}
              </span>
            )}
            <span className="code ml-auto">{directive.primary_gate}</span>
          </div>
          <p className="m-0 mb-2.5 text-[13.5px] font-medium text-ink">{directive.headline_vi}</p>
          <div className="grid gap-2.5 sm:grid-cols-2 text-[13px]">
            <div className="rounded-xl border border-line bg-card p-3">
              <b className="text-ink">Việc ưu tiên trên ca này:</b>
              <ul className="m-0 mt-1 pl-4 text-ink-2 space-y-0.5">
                {directive.priority_tasks.map((t) => <li key={t}>{t}</li>)}
              </ul>
            </div>
            <div className="rounded-xl border border-warn/30 bg-warn-soft/35 p-3">
              <b className="text-ink">Cảnh báo an toàn:</b>
              <ul className="m-0 mt-1 pl-4 text-ink-2 space-y-0.5">
                {directive.safety_watch_items.map((w) => <li key={w}>{w}</li>)}
              </ul>
            </div>
          </div>
        </section>
      )}

      {/* 2. CHẨN ĐOÁN LÂM SÀNG */}
      <Card title="Chẩn đoán & Bệnh kèm theo" className="lg:col-span-2">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-line pb-2.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs px-2 py-0.5 rounded bg-primary/10 text-primary font-bold">
              {primaryDx?.icd10 || 'Chưa mã hóa'}
            </span>
            <span className="text-[15px] font-bold text-ink">{primaryDx?.title || 'Chưa ghi nhận'}</span>
          </div>
          {isDoctor && (
            <Button size="sm" variant="outline" className="border-primary/40 text-primary hover:bg-primary/5" onClick={() => {
              setDxIcd10(primaryDx?.icd10 || '')
              setDxTitle(primaryDx?.title || '')
              setDxReason('')
              setDxComorbs(comorbidities.map((c) => `${c.icd10} ${c.title}`).join(', '))
              setDxErr(null)
              setEditingDx(true)
            }}>
              <Pencil className="size-3.5 mr-1" /> Chỉnh sửa Chẩn đoán
            </Button>
          )}
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[12.5px]">
          <span className="text-muted mr-1">Bệnh kèm theo:</span>
          {comorbidities.length > 0 ? comorbidities.map((c, idx) => (
            <span key={idx} className="rounded-lg bg-soft px-2 py-0.5 text-ink border border-line">
              <b className="font-mono text-muted mr-1">{c.icd10}</b>{c.title}
            </span>
          )) : (
            <span className="text-muted italic">Không ghi nhận</span>
          )}
        </div>
      </Card>

      {/* 3. LÝ DO VÀO VIỆN & SINH HIỆU */}
      <Card title="Lý do vào viện & Thuốc đang dùng">
        <p className="m-0 text-[14px] font-medium">{rec.chiefComplaint}</p>
        <p className="note mt-1 mb-0">{rec.history}</p>
        <div className="h-sm">Thuốc đang dùng</div>
        <ul className="m-0 pl-5 text-[13.5px]">{rec.homeMeds.length ? rec.homeMeds.map((m) => <li key={m}>{m}</li>) : <li className="text-muted">Không ghi nhận</li>}</ul>
        <div className="h-sm">Thang điểm điều dưỡng</div>
        <p className="m-0 text-[13.5px]">Braden {rec.nursing.braden ?? '—'} · Morse {rec.nursing.morse ?? '—'}</p>
      </Card>

      <Card title="Sinh hiệu">
        <table className="w-full text-[13.5px]">
          <thead><tr className="text-left text-[12px] text-muted"><th className="pb-1 font-medium">Chỉ số</th><th className="pb-1 font-medium">Kết quả</th><th className="pb-1 font-medium">Ngưỡng ổn định</th></tr></thead>
          <tbody>
            {rec.vitals.map((v) => (
              <tr key={v.key} className="border-t border-line">
                <td className="py-1.5">{v.label}</td>
                <td className={cn('py-1.5 font-semibold', v.flag === 'abnormal' && 'text-danger')}>
                  {num(v.value)} <span className="font-normal text-muted">{v.unit}</span>
                  {v.flag === 'abnormal' && <span className="ml-1.5 rounded bg-danger-soft px-1 text-[11px] font-bold">Ngoài ngưỡng</span>}
                </td>
                <td className="py-1.5 text-muted">{v.ref} {v.unit}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <Sources ids={[rec.vitalsSource]} all={sources} />
      </Card>

      {/* 4. XÉT NGHIỆM */}
      <Card title="Xét nghiệm" className="lg:col-span-2">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[520px] text-[13.5px]">
            <thead><tr className="text-left text-[12px] text-muted"><th className="pb-1 font-medium">Xét nghiệm</th><th className="pb-1 font-medium">Kết quả</th><th className="pb-1 font-medium">Tham chiếu</th><th className="pb-1 font-medium">Lần trước</th></tr></thead>
            <tbody>
              {rec.labs.map((l) => (
                <tr key={l.loinc} className="border-t border-line align-top">
                  <td className="py-1.5">{l.name} <span className="code ml-1">{l.loinc}</span></td>
                  <td className={cn('py-1.5 font-semibold', l.flag !== 'normal' && 'text-danger')}>
                    <span className="inline-flex items-center gap-1">{num(l.value)}
                      {l.flag === 'high' && <ArrowUp className="size-3.5" aria-label="cao" />}{l.flag === 'low' && <ArrowDown className="size-3.5" aria-label="thấp" />}
                    </span> <span className="font-normal text-muted">{l.unit}</span>
                  </td>
                  <td className="py-1.5 text-muted">{l.min !== null && l.max !== null ? `${num(l.min)}–${num(l.max)}` : '—'} {l.unit}</td>
                  <td className="py-1.5 text-muted">{l.previous !== null ? `${num(l.previous)} ${l.unit}` : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* 5. THANG ĐIỂM CHUYÊN MÔN */}
      {curb65 && (
        <Card title={`CURB-65 lúc vào viện: ${curb65.score} điểm`}>
          <ul className="m-0 grid list-none gap-1 p-0 text-[13.5px]">
            {curb65.items.map((i) => (
              <li key={i.code} className="flex items-center gap-2">
                <span className={cn('grid size-5 place-items-center rounded text-[11px] font-bold', i.hit ? 'bg-warn-soft text-warn' : 'bg-soft text-muted')}>{i.code}</span>
                {i.label}<span className="ml-auto text-[12.5px] text-muted">{i.hit ? '+1' : '0'}</span>
              </li>
            ))}
          </ul>
          <Sources ids={curb65.sources} all={sources} />
        </Card>
      )}
      {stepDown && (
        <Card title={`Chuyển kháng sinh sang đường uống: ${stepDown.met ? 'đủ tiêu chuẩn' : 'chưa đủ'}`}>
          <ul className="m-0 grid list-none gap-1 p-0 text-[13.5px]">
            {stepDown.items.map((i) => (
              <li key={i.label} className="flex items-start gap-2">
                {i.ok ? <Check className="mt-0.5 size-4 shrink-0 text-ok" aria-label="đạt" /> : <X className="mt-0.5 size-4 shrink-0 text-danger" aria-label="chưa đạt" />}{i.label}
              </li>
            ))}
          </ul>
          <Sources ids={stepDown.sources} all={sources} />
        </Card>
      )}

      {/* 6. AI SOẠN SẴN CHUYÊN SÂU (Thu gọn gọn gàng, bấm 1 chạm để xem chi tiết) */}
      {regimenCount > 0 && (
        <CollapsibleSection
          title="✨ Đề xuất Phác đồ Đa Phương Án (AI)"
          badge={`${regimenCount} phương án`}
          defaultOpen={isDoctor}
        >
          <div className="grid gap-2.5 lg:grid-cols-3 pt-1">
            {rec.clinicalBrief!.regimen_options!.map((opt) => (
              <div key={opt.option_id} className="flex flex-col rounded-xl border border-line bg-paper p-3 text-[13px]">
                <div className="mb-1 flex items-center justify-between gap-1">
                  <span className="code">{opt.option_id}</span>
                  <span className="rounded bg-ok-soft px-1.5 py-0.5 text-[11.5px] font-semibold text-ok">
                    WISCA {Math.round((opt.wisca_coverage_range[0] ?? 0.78) * 100)}–{Math.round((opt.wisca_coverage_range[1] ?? 0.9) * 100)}%
                  </span>
                </div>
                <b className="text-[14px] text-ink">{opt.strategy_label}</b>
                <p className="m-0 mt-1 text-muted">{opt.clinical_rationale}</p>
                {opt.why_choose_this.length > 0 && (
                  <ul className="m-0 mt-1.5 pl-4 text-ink-2">
                    {opt.why_choose_this.map((w) => <li key={w}>{w}</li>)}
                  </ul>
                )}
              </div>
            ))}
          </div>
        </CollapsibleSection>
      )}

      <CollapsibleSection
        title="🛡️ Kiểm định An toàn & Phản biện Chẩn đoán (AI)"
        badge={rejectedCount > 0 ? `${rejectedCount} thuốc bị loại` : 'Độ phủ & bằng chứng'}
        defaultOpen={hasSafetyAlert}
      >
        <div className="space-y-3 pt-1">
          <CoverageBar bundle={rec.evidenceBundle} />
          <RejectedOptionsCard options={rec.evidenceBundle?.rejected_options} />
          <FalsificationCard falsifications={rec.evidenceBundle?.falsifications} />
        </div>
      </CollapsibleSection>

      {rec.clinicalBrief && (
        <CollapsibleSection
          title="🩺 Chuyên khoa, Dược động học (PKTail) & Giám sát Đầu giường"
          badge={rec.clinicalBrief.department_hub?.display_name_vi || 'Chi tiết'}
        >
          <div className="grid gap-3 pt-1">
            {rec.clinicalBrief.department_hub && (
              <div className="rounded-xl border border-line bg-paper p-3 text-[13px]">
                <b className="text-ink">{rec.clinicalBrief.department_hub.display_name_vi}:</b>{' '}
                <span className="text-ink-2">{rec.clinicalBrief.department_hub.lead_focus}</span>
                {rec.clinicalBrief.disease_clusters && rec.clinicalBrief.disease_clusters.length > 0 && (
                  <div className="mt-2 grid gap-2 sm:grid-cols-2">
                    {rec.clinicalBrief.disease_clusters.map((cl) => (
                      <div key={cl.cluster_id} className="rounded-lg border border-warn/30 bg-warn-soft/40 p-2.5">
                        <b className="text-ink">{cl.display_name_vi}</b>
                        <ul className="m-0 mt-1 pl-4 text-ink-2">
                          {cl.key_safety_traps.map((t) => <li key={t}>{t}</li>)}
                        </ul>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {rec.clinicalBrief.pk_tail_watch && (
              <div className="rounded-xl border border-line bg-paper p-3 text-[13px]">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-1.5">
                  <span className="flex items-center gap-1.5 font-bold text-ink">
                    <Activity className="size-4 text-sky-600" aria-hidden />
                    PKTail · {rec.clinicalBrief.pk_tail_watch.drug}
                  </span>
                  <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[11.5px] font-semibold text-emerald-700">
                    {rec.clinicalBrief.pk_tail_watch.status}
                  </span>
                </div>
                <div className="mt-2 grid gap-2 sm:grid-cols-3">
                  <div><span className="text-muted block text-[11.5px]">Ngưỡng đáy mục tiêu</span><b>{rec.clinicalBrief.pk_tail_watch.target_trough}</b></div>
                  <div><span className="text-muted block text-[11.5px]">AUC24/MIC</span><b>{rec.clinicalBrief.pk_tail_watch.auc_mic_target || '—'}</b></div>
                  <div><span className="text-muted block text-[11.5px]">Lấy mẫu tiếp theo</span><b>{rec.clinicalBrief.pk_tail_watch.next_sample_time || '—'}</b></div>
                </div>
                {rec.clinicalBrief.pk_tail_watch.renal_warning && (
                  <p className="m-0 mt-2 text-[12px] text-amber-700 bg-amber-500/10 rounded-lg px-2.5 py-1 flex items-center gap-1">
                    <ShieldAlert className="size-3.5 shrink-0" aria-hidden />
                    {rec.clinicalBrief.pk_tail_watch.renal_warning}
                  </p>
                )}
              </div>
            )}

            {rec.clinicalBrief.bedside_devices && rec.clinicalBrief.bedside_devices.length > 0 && (
              <div className="grid gap-2 sm:grid-cols-3 text-[12.5px]">
                {rec.clinicalBrief.bedside_devices.map((dev) => (
                  <div key={dev.device_id} className={cn('rounded-xl border p-2.5', dev.connection_status === 'ALERT' ? 'border-rose-500/40 bg-rose-500/10' : 'border-line bg-paper')}>
                    <div className="flex items-center justify-between gap-1">
                      <span className="flex items-center gap-1 font-semibold text-ink">
                        {dev.device_type === 'INFUSION_PUMP' ? <Cpu className="size-3.5 text-indigo-600" /> : <Radio className="size-3.5 text-sky-600" />}
                        {dev.label}
                      </span>
                      <span className={cn('rounded-full px-1.5 text-[10.5px] font-bold', dev.connection_status === 'ALERT' ? 'bg-rose-600 text-white' : 'bg-emerald-500/15 text-emerald-700')}>
                        {dev.connection_status}
                      </span>
                    </div>
                    <div className={cn('text-[15px] font-bold mt-1', dev.connection_status === 'ALERT' ? 'text-rose-700' : 'text-ink')}>
                      {dev.current_reading}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </CollapsibleSection>
      )}

      {rec.clinicalBrief && (
        <CollapsibleSection
          title="📋 Bàn giao SBAR, Ca trực Điều dưỡng & Dặn dò 4 buổi (AI soạn)"
          badge="SBAR · MAR · Ra viện"
        >
          <div className="grid gap-3 pt-1 lg:grid-cols-2 text-[13px]">
            {rec.clinicalBrief.sbar_handover && (
              <div className="rounded-xl border border-line bg-paper p-3">
                <b className="text-ink block mb-1.5">Bàn giao Chuyên khoa SBAR</b>
                <dl className="m-0 grid gap-1">
                  <div><dt className="font-semibold inline">S: </dt><dd className="inline m-0 text-ink-2">{rec.clinicalBrief.sbar_handover.situation}</dd></div>
                  <div><dt className="font-semibold inline">B: </dt><dd className="inline m-0 text-ink-2">{rec.clinicalBrief.sbar_handover.background}</dd></div>
                  <div><dt className="font-semibold inline">A: </dt><dd className="inline m-0 text-ink-2">{rec.clinicalBrief.sbar_handover.assessment}</dd></div>
                  <div><dt className="font-semibold inline">R: </dt><dd className="inline m-0 text-ink-2">{rec.clinicalBrief.sbar_handover.recommendation}</dd></div>
                </dl>
              </div>
            )}

            {rec.clinicalBrief.nursing_handover_mar && (
              <div className="rounded-xl border border-line bg-paper p-3">
                <b className="text-ink block mb-1.5">Bàn giao Ca trực Điều dưỡng</b>
                <p className="m-0 mb-1"><span className="code">{rec.clinicalBrief.nursing_handover_mar.care_level}</span> · {rec.clinicalBrief.nursing_handover_mar.vital_signs_summary}</p>
                <ul className="m-0 pl-4 text-ink-2">
                  {rec.clinicalBrief.nursing_handover_mar.invasive_lines.map((ln, idx) => (
                    <li key={idx}>{ln.type} ({ln.site}) — {ln.status}</li>
                  ))}
                  {rec.clinicalBrief.nursing_handover_mar.special_care_alerts.map((a) => <li key={a}>{a}</li>)}
                </ul>
              </div>
            )}

            {rec.clinicalBrief.caregiver_instructions && (
              <div className="lg:col-span-2 grid gap-2.5 sm:grid-cols-2 rounded-xl border border-line bg-paper p-3">
                <div>
                  <b className="text-ink block mb-1">Dặn dò dùng thuốc 4 buổi</b>
                  <ul className="m-0 grid list-none gap-1 p-0">
                    {rec.clinicalBrief.caregiver_instructions.daily_medication_schedule.map((s) => (
                      <li key={s.time_of_day} className="rounded border border-line bg-card px-2 py-1">
                        <b>{s.time_of_day}:</b> {s.instructions}
                      </li>
                    ))}
                  </ul>
                </div>
                <div className="rounded-xl border border-danger/30 bg-danger-soft/40 p-2.5">
                  <b className="text-danger">5 Dấu hiệu Cờ Đỏ — Báo ngay nhân viên y tế:</b>
                  <ul className="m-0 mt-1 pl-4 text-ink">
                    {rec.clinicalBrief.caregiver_instructions.five_red_flags_go_to_hospital_immediately.map((rf) => (
                      <li key={rf}>{rf}</li>
                    ))}
                  </ul>
                </div>
              </div>
            )}
          </div>
        </CollapsibleSection>
      )}

      {editingDx && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4">
          <div className="w-full max-w-lg rounded-2xl border border-line bg-card p-5 shadow-2xl animate-in fade-in-50">
            <div className="flex items-start justify-between gap-2 border-b border-line pb-3">
              <div>
                <h3 className="m-0 font-display text-[16px] font-bold text-ink flex items-center gap-1.5">
                  <Pencil className="size-4 text-primary" /> Chỉnh Sửa Chẩn Đoán Lâm Sàng
                </h3>
                <p className="note m-0 mt-0.5">Bác sĩ chủ động điều chỉnh chẩn đoán ICD-10 và bệnh nền.</p>
              </div>
              <button type="button" onClick={() => setEditingDx(false)} className="ghost p-1">
                <X className="size-4" />
              </button>
            </div>

            <form onSubmit={handleSaveDiagnosis} className="mt-3 grid gap-3 text-[13px]">
              <div className="grid gap-2 sm:grid-cols-3">
                <div>
                  <label className="text-[12px] font-medium text-muted block mb-1">Mã ICD-10 chính:</label>
                  <input
                    className="field font-mono uppercase text-ink"
                    value={dxIcd10}
                    onChange={(e) => setDxIcd10(e.target.value.toUpperCase())}
                    placeholder="vd: J18.9"
                    required
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="text-[12px] font-medium text-muted block mb-1">Tên chẩn đoán chính:</label>
                  <input
                    className="field text-ink"
                    value={dxTitle}
                    onChange={(e) => setDxTitle(e.target.value)}
                    placeholder="vd: Viêm phổi mắc phải cộng đồng"
                    required
                  />
                </div>
              </div>

              <div>
                <label className="text-[12px] font-medium text-muted block mb-1">Bệnh kèm theo (phân cách bằng dấu phẩy):</label>
                <input
                  className="field text-ink"
                  value={dxComorbs}
                  onChange={(e) => setDxComorbs(e.target.value)}
                  placeholder="vd: I10 Tăng huyết áp vô căn, E11 Đái tháo đường"
                />
              </div>

              <div>
                <label className="text-[12px] font-medium text-muted block mb-1">
                  Lý do điều chỉnh lâm sàng (bắt buộc, lưu vào nhật ký ca):
                </label>
                <textarea
                  className="field min-h-16 text-[13.5px]"
                  value={dxReason}
                  onChange={(e) => setDxReason(e.target.value)}
                  placeholder="vd: Điều chỉnh theo hình ảnh thâm nhiễm thùy dưới trên X-quang và lâm sàng sốt ho có đờm..."
                  required
                />
              </div>

              {dxErr && <ErrorNote msg={dxErr} onClose={() => setDxErr(null)} />}

              <div className="mt-2 flex justify-end gap-2 border-t border-line pt-3">
                <Button variant="outline" type="button" onClick={() => setEditingDx(false)}>Hủy</Button>
                <Button type="submit" disabled={savingDx || !dxIcd10.trim() || !dxTitle.trim() || !dxReason.trim()}>
                  {savingDx ? 'Đang cập nhật & tái lập...' : 'Lưu & Tái Lập Phác Đồ'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
