// Tab 1: Hồ sơ Bệnh nhân (Trái: Sự thật HIS) & Nhận xét của AI (Phải: Gọn 3-4 ý + Hành động 1 chạm).
import {
  AlertTriangle,
  ArrowRight,
  Bot,
  CheckCircle2,
  HeartPulse,
  MessageSquare,
  Pencil,
  ShieldAlert,
  Stethoscope,
  TestTube,
} from 'lucide-react'
import { useState } from 'react'
import { Button } from '../components/ui/button'
import { CollapsiblePanel, StatusBadge } from '../components/ui/clinical'
import { cn } from '../lib/utils'
import { policyFor } from '../domain/policies/rolePolicy'
import { getActingRole, ward, type CaseRecord, type DoubleFaultAlert } from '../lib/ward'
import type { WorkTab } from './tabs'
import { CoverageBar, ErrorNote, FalsificationCard, FeedbackThumb, RejectedOptionsCard, Sources } from './bits'
import { ClsWorkspace } from './cls/ClsWorkspace'

const PANEL_SEVERITY_TONE: Record<string, 'ok' | 'info' | 'warn' | 'danger'> = {
  NORMAL: 'ok',
  LOW: 'info',
  WARNING: 'warn',
  MODERATE: 'warn',
  HIGH: 'danger',
  CRITICAL: 'danger',
}

const PANEL_SEVERITY_LABEL: Record<string, string> = {
  NORMAL: 'Bình thường',
  LOW: 'Theo dõi',
  WARNING: 'Cần lưu ý',
  MODERATE: 'Mức vừa',
  HIGH: 'Mức cao',
  CRITICAL: 'Nguy kịch',
}

export function Overview({
  rec,
  onReload,
  onToast,
  onOpenTab,
  onOpenAssistant,
}: {
  rec: CaseRecord
  onReload?: () => void
  onToast?: (m: string) => void
  onOpenTab?: (t: WorkTab) => void
  onOpenAssistant?: () => void
}) {
  const policy = policyFor(getActingRole())
  const dx = rec.diagnoses.find((d) => d.primary) ?? rec.diagnoses[0]
  const sdx = rec.structured_diagnosis
  const radar = rec.clinical_radar
  const panels = rec.panel_interpretations ?? []
  const curb65 = rec.assessment?.curb65
  const stepDown = rec.assessment?.stepDown
  const regimens = rec.clinicalBrief?.regimen_options ?? []
  const pkWatch = rec.clinicalBrief?.pk_tail_watch

  const [editDxOpen, setEditDxOpen] = useState(false)
  const [dxIcd, setDxIcd] = useState(dx?.icd10 ?? '')
  const [dxTitle, setDxTitle] = useState(dx?.title ?? '')
  const [dxReason, setDxReason] = useState('')
  const [savingDx, setSavingDx] = useState(false)
  const [dxErr, setDxErr] = useState<string | null>(null)
  const [applyingId, setApplyingId] = useState<string | null>(null)
  const [orderingEviKey, setOrderingEviKey] = useState<string | null>(null)
  const [transferOpen, setTransferOpen] = useState(false)
  const [transferDept, setTransferDept] = useState('')
  const [transferReason, setTransferReason] = useState('')
  const [transferring, setTransferring] = useState(false)

  const abnormalPanels = panels.filter((p) => p.severity !== 'NORMAL')

  const firstDf = radar?.double_fault_alerts?.[0]
  const firstEvi = firstDf?.orthogonal_evi_tests?.[0]
  const topRegimen = regimens[0]
  const rdEnabled = Boolean(rec.ward_feature_config?.experimental_rd_enabled)

  const hasUrgentAiAlerts = Boolean(
    radar?.aki_oliguria_alert?.triggered
    || Boolean(radar?.transfer_recommendation)
    || radar?.cross_specialty_consult?.mdt_triggered
    || (radar?.double_fault_alerts?.length ?? 0) > 0
    || (radar?.unmasking_alerts?.length ?? 0) > 0
    || (radar?.stale_by_intervention?.length ?? 0) > 0
    || (rdEnabled && (
      (radar?.prescribing_cascades?.length ?? 0) > 0
      || Boolean(radar?.early_warning)
      || Boolean(radar?.conformal_gate?.abstain_diagnosis)
    )),
  )

  const submitDiagnosis = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!dxIcd.trim() || !dxTitle.trim()) return
    setSavingDx(true)
    setDxErr(null)
    try {
      await ward.updateDiagnosis(rec.id, dxIcd.trim(), dxTitle.trim(), dxReason.trim() || 'Cập nhật chẩn đoán lâm sàng')
      setEditDxOpen(false)
      onToast?.('Đã cập nhật chẩn đoán chính và đồng bộ y lệnh.')
      onReload?.()
    } catch (e2) {
      setDxErr(e2 instanceof Error ? e2.message : 'Không cập nhật được chẩn đoán')
    } finally {
      setSavingDx(false)
    }
  }

  const applyRegimen = async (optionId: string) => {
    setApplyingId(optionId)
    try {
      const res = await ward.applyRegimen(rec.id, optionId)
      onToast?.(`Đã áp dụng phác đồ (${res.lines.length} dòng) vào Phiếu y lệnh nháp.`)
      onReload?.()
      onOpenTab?.('orders')
    } catch (e) {
      onToast?.(e instanceof Error ? e.message : 'Không áp dụng được phác đồ')
    } finally {
      setApplyingId(null)
    }
  }

  const orderOrthogonalEvi = async (df: DoubleFaultAlert) => {
    const first = df.orthogonal_evi_tests?.[0]
    if (!first) return
    const key = `${df.drug_name}-${first.loinc}`
    setOrderingEviKey(key)
    try {
      await ward.addLine(rec.id, {
        kind: 'lab',
        drug: '',
        dose: '',
        route: '',
        frequency: '',
        duration: '',
        text: `Xét nghiệm kiểm chứng: ${first.test_name} (${first.loinc}) — ${first.reason}`,
        reason: first.reason,
      })
      onToast?.(`Đã thêm chỉ định ${first.test_name} vào Phiếu y lệnh nháp.`)
      onReload?.()
    } catch (e) {
      onToast?.(e instanceof Error ? e.message : 'Không thêm được chỉ định CLS')
    } finally {
      setOrderingEviKey(null)
    }
  }

  return (
    <div className="grid gap-4">
      {/* BỐ CỤC 2 CỘT CHÍNH: TRÁI = HỒ SƠ BỆNH NHÂN (HIS) | PHẢI = AI NHẬN XÉT & ĐỀ XUẤT */}
      <div className="grid gap-4 lg:grid-cols-12 items-start">
        {/* CỘT TRÁI (7/12): SỰ THẬT BỆNH ÁN TỪ HIS */}
        <div className="lg:col-span-7 grid gap-4">
          {/* 1. Chẩn đoán, Bệnh sử & Thuốc ngoại viện */}
          <section className="rounded-xl border border-line bg-card p-4">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-line">
              <h2 className="m-0 flex items-center gap-2 text-[15px] font-bold text-ink">
                <Stethoscope className="size-4 text-sky" /> Chẩn đoán & Bệnh sử
              </h2>
              {policy.canEditDiagnosis() && (
                <Button size="sm" variant="outline" onClick={() => setEditDxOpen(true)}>
                  <Pencil className="size-3.5" /> Sửa chẩn đoán
                </Button>
              )}
            </div>

            <div className="mt-3 grid gap-2 text-[13.5px]">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded bg-soft px-2 py-0.5 font-mono text-[12px] font-semibold text-ink">
                  {sdx?.primary_condition.icd10 ?? dx?.icd10}
                </span>
                <b className="text-[15px] text-ink">{sdx?.primary_condition.title ?? dx?.title}</b>
                {sdx?.primary_condition.status_label_vi && (
                  <StatusBadge tone={sdx.primary_condition.status === 'CONFIRMED' ? 'ok' : 'warn'}>
                    {sdx.primary_condition.status_label_vi}
                  </StatusBadge>
                )}
              </div>

              <div className="grid gap-1 text-[13px] text-ink-2">
                {rec.chiefComplaint && (
                  <div>
                    <span className="font-medium text-muted">Lý do vào viện:</span> {rec.chiefComplaint}
                  </div>
                )}
                {rec.history && (
                  <div>
                    <span className="font-medium text-muted">Bệnh sử:</span> {rec.history}
                  </div>
                )}
                {sdx && sdx.comorbidities_and_vn_epidemiology.comorbidities.length > 0 && (
                  <div>
                    <span className="font-medium text-muted">Bệnh nền (khai báo / đa khoa):</span>{' '}
                    {sdx.comorbidities_and_vn_epidemiology.comorbidities.join(', ')}
                  </div>
                )}
                {rec.homeMeds.length > 0 && (
                  <div className="rounded-md border border-line/70 bg-paper px-2.5 py-1.5">
                    <span className="font-medium text-ink">Thuốc khai báo cá nhân / BV ngoài:</span>{' '}
                    <span>{rec.homeMeds.join(', ')}</span>
                    <span className="ml-1.5 text-[11.5px] text-sky-ink">(Tự động soát DDI với đơn nội viện)</span>
                  </div>
                )}
                {rec.department && (
                  <div className="flex flex-wrap items-center gap-2 pt-0.5">
                    <span className="text-[12px] text-muted">Khoa điều trị nội viện: <b className="text-ink">{rec.department}</b></span>
                    {policy.canTransferDepartment() && (
                      <button
                        type="button"
                        onClick={() => {
                          setTransferDept(radar?.transfer_recommendation?.target_department || 'Nội Tổng hợp')
                          setTransferReason(radar?.transfer_recommendation?.rationale || '')
                          setTransferOpen(true)
                        }}
                        className="text-[12px] font-medium text-sky-ink hover:underline cursor-pointer"
                      >
                        Chuyển khoa SBAR →
                      </button>
                    )}
                  </div>
                )}
              </div>

              {(curb65 || stepDown || rec.bodySystem || (sdx && sdx.acute_complications.length > 0)) && (
                <div className="flex flex-wrap items-center gap-1.5 pt-1">
                  {rec.bodySystem?.primary && (
                    <StatusBadge tone="info">Hệ chính: {rec.bodySystem.primary.short_vi}</StatusBadge>
                  )}
                  {rec.bodySystem?.secondary?.map((sec) => (
                    <StatusBadge key={sec.id} tone="neutral">Phối hợp: {sec.short_vi}</StatusBadge>
                  ))}
                  {curb65 && (
                    <StatusBadge tone={curb65.score >= 2 ? 'warn' : 'ok'}>
                      CURB-65: {curb65.score}/5
                    </StatusBadge>
                  )}
                  {stepDown && (
                    <StatusBadge tone={stepDown.met ? 'ok' : 'neutral'}>
                      <CheckCircle2 className="size-3" />
                      Xuống thang KS uống: {stepDown.met ? 'Đạt' : 'Chưa đạt'}
                    </StatusBadge>
                  )}
                  {sdx?.acute_complications.map((c) => (
                    <StatusBadge key={c} tone="danger">{c}</StatusBadge>
                  ))}
                </div>
              )}
            </div>
          </section>

          {/* 2. Sinh hiệu hiện tại */}
          <section className="rounded-xl border border-line bg-card p-4">
            <div className="flex items-center justify-between gap-2 pb-2.5 border-b border-line">
              <h2 className="m-0 flex items-center gap-2 text-[15px] font-bold text-ink">
                <HeartPulse className="size-4 text-sky" /> Sinh hiệu Hiện tại
              </h2>
              <Button size="sm" variant="ghost" onClick={() => onOpenTab?.('nursing')}>
                Nhập tại giường <ArrowRight className="size-3.5" />
              </Button>
            </div>
            <div className="mt-3 grid grid-cols-2 sm:grid-cols-3 gap-2">
              {rec.vitals.map((v) => (
                <div
                  key={v.key}
                  className={cn(
                    'rounded-lg border px-2.5 py-2',
                    v.flag === 'abnormal' ? 'border-danger/45 bg-danger-soft/45' : 'border-line bg-paper',
                  )}
                >
                  <div className="text-[11px] font-medium text-muted">{v.label}</div>
                  <div className={cn('text-[16px] font-bold tabular-nums', v.flag === 'abnormal' ? 'text-danger' : 'text-ink')}>
                    {v.value} <span className="text-[11px] font-normal text-muted">{v.unit}</span>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* 3. Cận lâm sàng 5 Block theo Chủ đề */}
          <ClsWorkspace rec={rec} />
        </div>

        {/* CỘT PHẢI (5/12): AI NHẬN XÉT & ĐỀ XUẤT (Progressive Disclosure 3 tầng, không gây ngộp cảnh báo) */}
        <aside className="lg:col-span-5 rounded-xl border border-clinical-ai/30 bg-card p-4 grid gap-3" aria-label="Nhận xét và đề xuất của AI">
          <div className="flex items-center justify-between gap-2 pb-2.5 border-b border-line">
            <div className="flex items-center gap-2">
              <span className="grid size-7 place-items-center rounded-lg bg-clinical-ai-soft border border-clinical-ai/30 text-clinical-ai">
                <Bot className="size-4" aria-hidden />
              </span>
              <div>
                <h2 className="m-0 text-[15px] font-bold text-ink">AI Nhận xét Ca này</h2>
                <p className="m-0 text-[11.5px] text-muted">Tổng hợp Làn 2 · Chuyên gia y tế chốt cuối</p>
              </div>
            </div>
            {topRegimen && (
              <FeedbackThumb cid={rec.id} targetType="regimen" targetId={topRegimen.option_id} onToast={onToast ?? (() => {})} />
            )}
          </div>

          {/* 1. Cảnh báo ưu tiên (nếu có) */}
          {hasUrgentAiAlerts && (
            <div className="grid gap-2">
              {radar?.aki_oliguria_alert?.triggered && (
                <div className="rounded-lg border border-danger/45 bg-card p-2.5 text-[12.5px]">
                  <div className="flex items-center gap-1.5 font-bold text-danger">
                    <ShieldAlert className="size-4 shrink-0" />
                    <span>{radar.aki_oliguria_alert.stage}: Thiểu niệu {radar.aki_oliguria_alert.ml_per_kg_hr} mL/kg/h</span>
                  </div>
                  <p className="m-0 mt-1 text-ink-2">{radar.aki_oliguria_alert.message}</p>
                </div>
              )}

              {radar?.double_fault_alerts?.map((df, i) => (
                <div key={`${df.drug_name}-${i}`} className="rounded-lg border border-warn/45 bg-card p-2.5 text-[12.5px]">
                  <b className="text-warn">Cảnh báo thuốc ↔ CLS: {df.drug_name}</b>
                  <p className="m-0 mt-0.5 text-ink-2">{df.guard_reason}</p>
                </div>
              ))}

              {radar?.unmasking_alerts?.map((u, i) => (
                <div key={i} className="rounded-lg border border-danger/35 bg-card p-2.5 text-[12.5px]">
                  <b className="text-danger">Nguy cơ che lấp triệu chứng: {u.masked_condition}</b>
                  <p className="m-0 mt-0.5 text-ink-2">{u.recommended_action}</p>
                </div>
              ))}

              {rdEnabled && radar?.prescribing_cascades?.slice(0, 1).map((ca) => (
                <div key={ca.cascade_id} className="rounded-lg border border-danger/40 bg-card p-2.5 text-[12.5px]">
                  <b className="text-danger">Chặn xoắn ốc kê đơn ({ca.culprit_drug}):</b>{' '}
                  <span className="text-ink-2">{ca.iatrogenic_manifestation}. {ca.root_cause_recommendation}</span>
                </div>
              ))}

              {(radar?.stale_by_intervention?.length ||
                radar?.cross_specialty_consult?.mdt_triggered ||
                (rdEnabled && radar?.early_warning) ||
                (rdEnabled && radar?.conformal_gate?.abstain_diagnosis) ||
                radar?.transfer_recommendation) && (
                <CollapsiblePanel
                  title="Tín hiệu theo dõi thêm (Làn 2)"
                  defaultOpen={false}
                >
                  <div className="grid gap-2">
                    {radar?.stale_by_intervention && radar.stale_by_intervention.length > 0 && (
                      <div className="rounded-lg border border-warn/35 bg-card p-2.5 text-[12.5px] text-ink-2">
                        <b className="text-warn">Cần làm lại CLS:</b>{' '}
                        {radar.stale_by_intervention.map((s) => s.name).join(', ')} (đã thay đổi sau dùng thuốc)
                      </div>
                    )}
                    {radar?.cross_specialty_consult?.mdt_triggered && (
                      <div className="rounded-lg border border-sky/35 bg-card p-2.5 text-[12.5px] text-ink-2">
                        <b className="text-sky-ink">Gợi ý hội chẩn:</b>{' '}
                        {radar.cross_specialty_consult.trade_offs[0]?.reconciled_strategy || radar.cross_specialty_consult.trigger_reasons.join(', ')}
                      </div>
                    )}
                    {rdEnabled && radar?.early_warning && (
                      <div className="rounded-lg border border-warn/45 bg-card p-2.5 text-[12.5px]">
                        <b className="text-warn">Cảnh báo sớm diễn tiến [Tier C] ({Math.round(radar.early_warning.probability * 100)}%):</b>{' '}
                        <span className="text-ink-2">
                          {radar.early_warning.shap_top_features.join(' · ')} — {radar.early_warning.suggested_action}
                        </span>
                      </div>
                    )}
                    {rdEnabled && radar?.conformal_gate?.abstain_diagnosis && (
                      <div className="rounded-lg border border-line bg-card p-2 text-[12px] text-ink-2">
                        <b className="text-ink">Độ bất định chẩn đoán cao:</b> {radar.conformal_gate.clinician_notice}
                      </div>
                    )}
                    {radar?.transfer_recommendation && (
                      <div className="rounded-lg border border-sky/45 bg-card p-2.5 text-[12.5px]">
                        <b className="text-sky-ink">Đề xuất chuyển khoa ({radar.transfer_recommendation.target_department}):</b>{' '}
                        <span className="text-ink-2">{radar.transfer_recommendation.rationale}</span>
                      </div>
                    )}
                  </div>
                </CollapsiblePanel>
              )}
            </div>
          )}

          {/* 2. Diễn giải Panel CLS bất thường */}
          {abnormalPanels.length > 0 ? (
            <div className="grid gap-1.5">
              <div className="text-[12px] font-semibold uppercase tracking-wide text-muted">Điểm nổi bật CLS</div>
              {abnormalPanels.slice(0, 3).map((p) => (
                <div key={p.panel_id} className="rounded-lg border border-line bg-card p-2.5 text-[12.5px]">
                  <div className="flex items-center justify-between gap-2">
                    <b className="text-ink">{p.panel_name_vi}</b>
                    <StatusBadge tone={PANEL_SEVERITY_TONE[p.severity] ?? 'warn'}>
                      {PANEL_SEVERITY_LABEL[p.severity] ?? p.severity}
                    </StatusBadge>
                  </div>
                  {p.clinical_findings.length > 0 && (
                    <p className="m-0 mt-1 text-ink-2">{p.clinical_findings[0]}</p>
                  )}
                  {p.recommended_next_checks.length > 0 && (
                    <p className="m-0 mt-1 text-[12px] font-medium text-sky-ink">→ {p.recommended_next_checks[0]}</p>
                  )}
                </div>
              ))}
            </div>
          ) : !hasUrgentAiAlerts ? (
            <div className="rounded-lg border border-ok/30 bg-card p-3 text-[13px] text-ok font-medium">
              Chưa phát hiện bất thường nguy cấp từ sinh hiệu và cận lâm sàng hiện có.
            </div>
          ) : null}

          {/* 3. Đề xuất Phác đồ đầu tay */}
          {topRegimen && (
            <div className="rounded-lg border border-line bg-card p-3 text-[12.5px]">
              <div className="text-[11.5px] font-semibold uppercase tracking-wide text-muted">Phác đồ AI đề xuất</div>
              <b className="mt-0.5 block text-[13.5px] text-ink">{topRegimen.strategy_label}</b>
              <p className="m-0 mt-1 text-ink-2">{topRegimen.clinical_rationale}</p>
            </div>
          )}

          {/* 4. Nút hành động 1 chạm */}
          <div className="flex flex-wrap gap-2 pt-1">
            {policy.canSignOrders() && topRegimen && (
              <Button
                size="sm"
                disabled={applyingId === topRegimen.option_id}
                onClick={() => void applyRegimen(topRegimen.option_id)}
              >
                {applyingId === topRegimen.option_id ? 'Đang áp dụng…' : 'Áp dụng vào Y lệnh'}
              </Button>
            )}
            {policy.canOrderCls() && firstDf && firstEvi && (
              <Button
                size="sm"
                variant="outline"
                disabled={orderingEviKey === `${firstDf.drug_name}-${firstEvi.loinc}`}
                onClick={() => void orderOrthogonalEvi(firstDf)}
              >
                <TestTube className="size-3.5" />
                Đặt {firstEvi.test_name}
              </Button>
            )}
            {onOpenAssistant && (
              <Button size="sm" variant="outline" onClick={onOpenAssistant} className="bg-card">
                <MessageSquare className="size-3.5" /> Hỏi tiếp AI
              </Button>
            )}
          </div>
        </aside>
      </div>

      {/* TẦNG CHI TIẾT ĐÓNG GỌN MẶC ĐỊNH (Không làm rối màn hình chính) */}
      {(regimens.length > 1 || sdx) && (
        <CollapsiblePanel
          title="Phác đồ thay thế & Chẩn đoán phân biệt"
          subtitle="Xem thêm các phương án phác đồ và 3 nhóm chẩn đoán phân biệt"
        >
          <div className="grid gap-4">
            {regimens.length > 0 && (
              <div className="grid gap-2">
                {regimens.map((reg) => (
                  <div key={reg.option_id} className="rounded-lg border border-line bg-paper p-3 text-[13px]">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <b className="text-ink">{reg.strategy_label}</b>
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={applyingId === reg.option_id}
                        onClick={() => void applyRegimen(reg.option_id)}
                      >
                        {applyingId === reg.option_id ? 'Đang áp dụng…' : 'Áp dụng phương án này'}
                      </Button>
                    </div>
                    <p className="m-0 mt-1 text-ink-2">{reg.clinical_rationale}</p>
                  </div>
                ))}
              </div>
            )}

            {sdx && (
              <div className="grid gap-3 md:grid-cols-3 text-[12.5px]">
                <div className="rounded-lg border border-line bg-paper p-3">
                  <b className="text-ok">Đã hiệu chỉnh</b>
                  <ul className="m-0 mt-1.5 pl-4 space-y-1 text-ink-2">
                    {sdx.differential_board.active_confirmed.map((d) => (
                      <li key={d.icd10}><b>{d.icd10}</b> {d.title} — {d.basis}</li>
                    ))}
                  </ul>
                </div>
                <div className="rounded-lg border border-line bg-paper p-3">
                  <b className="text-warn">Cần cân nhắc thêm</b>
                  <ul className="m-0 mt-1.5 pl-4 space-y-1 text-ink-2">
                    {sdx.differential_board.consider_further.map((d) => (
                      <li key={d.icd10}><b>{d.icd10}</b> {d.title} — {d.reason}</li>
                    ))}
                  </ul>
                </div>
                <div className="rounded-lg border border-danger/30 bg-danger-soft/20 p-3">
                  <b className="text-danger">Không được bỏ sót</b>
                  <ul className="m-0 mt-1.5 pl-4 space-y-1 text-ink-2">
                    {sdx.differential_board.must_not_miss.map((d) => (
                      <li key={d.icd10}><b>{d.icd10}</b> {d.title} — Loại trừ: {d.rule_out}</li>
                    ))}
                  </ul>
                </div>
              </div>
            )}
          </div>
        </CollapsiblePanel>
      )}

      <CollapsiblePanel
        title="Nguồn căn cứ & Kiểm chứng AI"
        subtitle="Theo dõi dược động học (PK), độ phủ chứng cứ và tài liệu tham khảo"
      >
        <div className="grid gap-3 text-[13px]">
          {(rec.nursing?.braden != null || rec.nursing?.morse != null) && (
            <div>
              <b>Thang điểm điều dưỡng:</b>{' '}
              {rec.nursing.braden != null ? `Braden ${rec.nursing.braden}` : ''}
              {rec.nursing.braden != null && rec.nursing.morse != null ? ' · ' : ''}
              {rec.nursing.morse != null ? `Morse ${rec.nursing.morse}` : ''}
            </div>
          )}
          {pkWatch && !Array.isArray(pkWatch) && (
            <div className="rounded-lg border border-line bg-paper p-2.5">
              <b>Theo dõi nồng độ thuốc tồn dư:</b>{' '}
              {pkWatch.drug} · Đích: {pkWatch.target_trough} · Trạng thái: {pkWatch.status}
            </div>
          )}
          <CoverageBar bundle={rec.evidenceBundle} />
          <RejectedOptionsCard options={rec.evidenceBundle?.rejected_options} />
          <FalsificationCard falsifications={rec.evidenceBundle?.falsifications} />
          <Sources ids={Object.keys(rec.sources)} all={rec.sources} />
        </div>
      </CollapsiblePanel>

      {/* Modal Sửa Chẩn đoán Chính */}
      {editDxOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Cập nhật Chẩn đoán Chính"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          onKeyDown={(e) => { if (e.key === 'Escape' && !savingDx) setEditDxOpen(false) }}
          onClick={(e) => { if (e.target === e.currentTarget && !savingDx) setEditDxOpen(false) }}
        >
          <form onSubmit={(e) => void submitDiagnosis(e)} className="w-full max-w-md rounded-xl border border-line bg-card p-5 shadow-2xl grid gap-3">
            <div className="flex items-center justify-between">
              <h3 className="m-0 text-[16px] font-bold text-ink">Cập nhật Chẩn đoán Chính</h3>
              {dxErr && <AlertTriangle className="size-4 text-danger" />}
            </div>
            {dxErr && <ErrorNote msg={dxErr} onClose={() => setDxErr(null)} />}
            <label className="grid gap-1 text-[13px]">
              <span className="font-medium text-ink">Mã ICD-10</span>
              <input className="field font-mono" value={dxIcd} onChange={(e) => setDxIcd(e.target.value)} required />
            </label>
            <label className="grid gap-1 text-[13px]">
              <span className="font-medium text-ink">Tên chẩn đoán</span>
              <input className="field" value={dxTitle} onChange={(e) => setDxTitle(e.target.value)} required />
            </label>
            <label className="grid gap-1 text-[13px]">
              <span className="font-medium text-ink">Lý do cập nhật</span>
              <input className="field" value={dxReason} onChange={(e) => setDxReason(e.target.value)} placeholder="VD: Kết quả X-quang / Vi sinh xác định..." />
            </label>
            <div className="flex justify-end gap-2 pt-1">
              <Button type="button" variant="outline" size="sm" disabled={savingDx} onClick={() => setEditDxOpen(false)}>Hủy</Button>
              <Button type="submit" size="sm" disabled={savingDx}>{savingDx ? 'Đang lưu…' : 'Lưu chẩn đoán'}</Button>
            </div>
          </form>
        </div>
      )}

      {/* Modal Chuyển khoa Nội bộ SBAR */}
      {transferOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Chuyển khoa Nội bộ SBAR"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          onKeyDown={(e) => { if (e.key === 'Escape' && !transferring) setTransferOpen(false) }}
          onClick={(e) => { if (e.target === e.currentTarget && !transferring) setTransferOpen(false) }}
        >
          <form
            onSubmit={async (e) => {
              e.preventDefault()
              if (!transferDept.trim() || !transferReason.trim()) return
              setTransferring(true)
              try {
                const res = await ward.transfer(rec.id, transferDept.trim(), transferReason.trim())
                setTransferOpen(false)
                onToast?.(`Đã chuyển từ ${res.from_department} sang ${res.to_department} kèm phiếu SBAR.`)
                onReload?.()
              } catch (err) {
                onToast?.(err instanceof Error ? err.message : 'Không chuyển khoa được')
              } finally {
                setTransferring(false)
              }
            }}
            className="w-full max-w-md rounded-xl border border-line bg-card p-5 shadow-2xl grid gap-3"
          >
            <h3 className="m-0 text-[16px] font-bold text-ink">Chuyển khoa Nội bộ (Kèm SBAR & MAR)</h3>
            <label className="grid gap-1 text-[13px]">
              <span className="font-medium text-ink">Khoa tiếp nhận trong bệnh viện</span>
              <input className="field" value={transferDept} onChange={(e) => setTransferDept(e.target.value)} required />
            </label>
            <label className="grid gap-1 text-[13px]">
              <span className="font-medium text-ink">Lý do & tóm tắt bàn giao</span>
              <input className="field" value={transferReason} onChange={(e) => setTransferReason(e.target.value)} required placeholder="VD: Đa bệnh nền lão khoa qua giai đoạn cấp..." />
            </label>
            <div className="flex justify-end gap-2 pt-1">
              <Button type="button" variant="outline" size="sm" disabled={transferring} onClick={() => setTransferOpen(false)}>Hủy</Button>
              <Button type="submit" size="sm" disabled={transferring}>{transferring ? 'Đang chuyển…' : 'Xác nhận chuyển khoa'}</Button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
