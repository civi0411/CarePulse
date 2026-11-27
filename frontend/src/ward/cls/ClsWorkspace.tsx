// Khối Cận lâm sàng 5 Block có Thanh chuyển Chủ đề gọn gàng (Hết nghẽn mắt).
import { FlaskConical } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Button } from '../../components/ui/button'
import { StatusBadge } from '../../components/ui/clinical'
import { cn } from '../../lib/utils'
import type { CaseRecord, Lab } from '../../lib/ward'

type ClsTopic = 'all' | 'lis_core' | 'microbiology' | 'imaging' | 'functional_endoscopy' | 'bedside'

function LisLabTable({ labs }: { labs: Lab[] }) {
  if (labs.length === 0) {
    return <p className="m-0 mt-3 text-[13px] text-muted">Chưa có kết quả xét nghiệm máu trả về từ LIS.</p>
  }
  return (
    <div className="mt-2.5 overflow-x-auto">
      <table className="w-full border-collapse text-left text-[13px]">
        <thead>
          <tr className="border-b border-line text-[11.5px] font-semibold uppercase text-muted">
            <th className="py-1.5 pr-3">Xét nghiệm / CLS</th>
            <th className="py-1.5 px-3">Kết quả trả về</th>
            <th className="py-1.5 px-3">Tham chiếu</th>
            <th className="py-1.5 pl-3">AI Phán đoán & Kiểm tra</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {labs.map((l) => {
            const isHigh = l.flag === 'high'
            const isLow = l.flag === 'low'
            const isStale = l.freshness?.status === 'STALE_BY_INTERVENTION'
            return (
              <tr key={l.loinc} className={isStale ? 'bg-warn-soft/25' : isHigh ? 'bg-danger-soft/20' : undefined}>
                <td className="py-2 pr-3 font-medium text-ink">
                  {l.name}
                  <span className="ml-1.5 font-mono text-[11px] text-muted">{l.loinc}</span>
                </td>
                <td className={cn('py-2 px-3 font-bold tabular-nums whitespace-nowrap', isHigh ? 'text-danger' : isLow ? 'text-warn' : 'text-ink')}>
                  {l.value} <span className="text-[11.5px] font-normal text-muted">{l.unit}</span>
                  {l.previous != null && <span className="ml-1.5 text-[11px] font-normal text-muted">(trước: {l.previous})</span>}
                </td>
                <td className="py-2 px-3 text-[12px] text-muted tabular-nums whitespace-nowrap">
                  {l.min ?? '—'} – {l.max ?? '—'}
                </td>
                <td className="py-2 pl-3 text-[12px] text-ink-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    {l.flag === 'normal' && !isStale && !(l.drug_interferences?.length) && (
                      <StatusBadge tone="ok">Bình thường</StatusBadge>
                    )}
                    {isHigh && <StatusBadge tone="danger">Tăng cao</StatusBadge>}
                    {isLow && <StatusBadge tone="warn">Giảm thấp</StatusBadge>}
                    {isStale && <StatusBadge tone="warn">Cũ sau dùng thuốc</StatusBadge>}
                    {l.drug_interferences?.map((di, idx) => (
                      <span key={idx} className="text-warn font-medium">
                        Nhiễu {di.drug}: {di.clinical_action}
                      </span>
                    ))}
                    {l.note && <span className="text-muted">{l.note}</span>}
                  </div>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

export function ClsWorkspace({ rec }: { rec: CaseRecord }) {
  const [onlyAbnormal, setOnlyAbnormal] = useState(false)
  const [topic, setTopic] = useState<ClsTopic>('all')

  const abnormalLabs = useMemo(
    () =>
      rec.labs.filter(
        (l) => l.flag !== 'normal' || l.freshness?.status === 'STALE_BY_INTERVENTION' || (l.drug_interferences?.length ?? 0) > 0,
      ),
    [rec.labs],
  )

  const blocks = rec.cls_blocks
  const activeTopics = useMemo(
    () => (blocks?.blocks ?? []).filter((b) => b.has_data),
    [blocks],
  )

  const showBlock = (id: Exclude<ClsTopic, 'all'>) => topic === 'all' || topic === id
  const displayedLabs = onlyAbnormal ? abnormalLabs : (blocks?.lis_core ?? rec.labs)

  return (
    <section className="rounded-xl border border-line bg-card p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-line">
        <div className="flex items-center gap-2">
          <FlaskConical className="size-4 text-sky" />
          <h2 className="m-0 text-[15px] font-bold text-ink">Cận lâm sàng & Phán đoán AI</h2>
          <StatusBadge tone={abnormalLabs.length > 0 ? 'warn' : 'ok'}>
            {rec.labs.length} XN · {abnormalLabs.length} bất thường
          </StatusBadge>
        </div>
        {rec.labs.length > 0 && abnormalLabs.length > 0 && showBlock('lis_core') && (
          <Button size="sm" variant="ghost" onClick={() => setOnlyAbnormal((v) => !v)}>
            {onlyAbnormal ? `Hiện đủ ${rec.labs.length} XN` : `Chỉ lọc ${abnormalLabs.length} bất thường`}
          </Button>
        )}
      </div>

      {/* Thanh chuyển Chủ đề CLS (chỉ hiện các phân hệ có dữ liệu) */}
      {activeTopics.length > 1 && (
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => setTopic('all')}
            className={cn(
              'rounded-full border px-2.5 py-1 text-[12px] font-medium cursor-pointer transition-colors',
              topic === 'all' ? 'border-ink bg-ink text-bg' : 'border-line bg-paper text-ink-2 hover:bg-soft',
            )}
          >
            Tất cả đang có ({activeTopics.length})
          </button>
          {activeTopics.map((b) => (
            <button
              key={b.block_id}
              type="button"
              onClick={() => setTopic(b.block_id)}
              className={cn(
                'rounded-full border px-2.5 py-1 text-[12px] font-medium cursor-pointer tabular-nums transition-colors',
                topic === b.block_id ? 'border-sky bg-sky-soft text-sky-ink font-semibold' : 'border-line bg-paper text-ink-2 hover:bg-soft',
              )}
            >
              {b.title_vi}
              {b.abnormal_count > 0 && <span className="ml-1 text-danger font-bold">({b.abnormal_count})</span>}
            </button>
          ))}
        </div>
      )}

      {showBlock('lis_core') && <LisLabTable labs={displayedLabs} />}

      {blocks && (
        <div className="mt-3 grid gap-2.5">
          {showBlock('microbiology') && blocks.microbiology.length > 0 && (
            <div className="rounded-lg border border-line bg-paper p-3">
              <div className="flex items-center justify-between gap-2 pb-1.5 border-b border-line">
                <b className="text-[13px] text-ink">2. Vi sinh & Kháng sinh đồ (AST)</b>
                <StatusBadge tone={blocks.microbiology.some((m) => m.mismatch || m.interpretation === 'R') ? 'danger' : 'ok'}>
                  {blocks.microbiology.length} kết quả
                </StatusBadge>
              </div>
              <div className="mt-2 grid gap-1.5 text-[12.5px]">
                {blocks.microbiology.map((m, idx) => (
                  <div key={idx} className={cn('flex flex-wrap items-center justify-between gap-2 rounded-md px-2.5 py-1.5', m.mismatch ? 'bg-danger-soft/40 border border-danger/35' : 'bg-card border border-line/60')}>
                    <div>
                      <b className="text-ink">{m.organism_name}</b> <span className="text-muted">({m.specimen})</span>
                      {m.antibiotic_name && (
                        <span className="ml-2 font-mono text-[12px]">
                          {m.antibiotic_name} · <b>{m.interpretation}</b>{m.mic_value != null ? ` (MIC ${m.mic_value} ${m.mic_unit ?? ''})` : ''}
                        </span>
                      )}
                    </div>
                    <span className={cn('text-[12px]', m.mismatch ? 'text-danger font-semibold' : 'text-ink-2')}>{m.ai_judgment}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {showBlock('imaging') && blocks.imaging.length > 0 && (
            <div className="rounded-lg border border-line bg-paper p-3">
              <div className="flex items-center justify-between gap-2 pb-1.5 border-b border-line">
                <b className="text-[13px] text-ink">3. Chẩn đoán Hình ảnh (X-quang · Siêu âm · CT · MRI)</b>
                <StatusBadge tone="info">{blocks.imaging.length} phiếu</StatusBadge>
              </div>
              <div className="mt-2 grid gap-2 text-[12.5px]">
                {blocks.imaging.map((im) => (
                  <div key={im.report_id} className="rounded-md border border-line/60 bg-card p-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-1.5">
                      <div className="font-semibold text-ink">{im.report_title}</div>
                      {im.authority_label_vi && (
                        <StatusBadge tone={im.authority_tier?.includes('TIER_C') ? 'warn' : 'ok'}>
                          {im.authority_label_vi}
                        </StatusBadge>
                      )}
                    </div>
                    <div className="mt-0.5 text-ink-2">{im.findings}</div>
                    <div className="mt-1 font-medium text-sky-ink">Kết luận: {im.impression}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {showBlock('functional_endoscopy') && blocks.functional_endoscopy.length > 0 && (
            <div className="rounded-lg border border-line bg-paper p-3">
              <div className="flex items-center justify-between gap-2 pb-1.5 border-b border-line">
                <b className="text-[13px] text-ink">4. Thăm dò Chức năng & Nội soi (ECG · Hô hấp ký · EGD)</b>
                <StatusBadge tone="info">{blocks.functional_endoscopy.length} phiếu</StatusBadge>
              </div>
              <div className="mt-2 grid gap-2 text-[12.5px]">
                {blocks.functional_endoscopy.map((fn) => (
                  <div key={fn.report_id} className="rounded-md border border-line/60 bg-card p-2.5">
                    <div className="font-semibold text-ink">{fn.report_title}</div>
                    <div className="mt-0.5 text-ink-2">{fn.findings}</div>
                    <div className="mt-1 font-medium text-sky-ink">Kết luận: {fn.impression}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {showBlock('bedside') && blocks.bedside.length > 0 && (
            <div className="rounded-lg border border-line bg-paper p-3">
              <div className="flex items-center justify-between gap-2 pb-1.5 border-b border-line">
                <b className="text-[13px] text-ink">5. Theo dõi Tại giường (Foley · Thiết bị)</b>
                <StatusBadge tone={blocks.bedside.some((b) => b.status !== 'normal') ? 'warn' : 'ok'}>
                  {blocks.bedside.length} mục
                </StatusBadge>
              </div>
              <div className="mt-2 grid gap-1.5 text-[12.5px]">
                {blocks.bedside.map((b, idx) => (
                  <div key={idx} className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-line/60 bg-card px-2.5 py-1.5">
                    <span><b className="text-ink">{b.label}:</b> {b.value}</span>
                    <span className={b.status === 'critical' ? 'text-danger font-semibold' : b.status === 'warning' ? 'text-warn font-medium' : 'text-ink-2'}>{b.ai_judgment}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {topic === 'all' && blocks.blocks.some((b) => !b.has_data) && (
            <div className="text-[12px] text-muted">
              Chưa có kết quả ở phân hệ:{' '}
              {blocks.blocks.filter((b) => !b.has_data).map((b) => b.title_vi).join(' · ')}
            </div>
          )}
        </div>
      )}
    </section>
  )
}

