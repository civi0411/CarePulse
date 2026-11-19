// Tab Tổng quan: sinh hiệu, xét nghiệm (đơn vị + khoảng tham chiếu), đánh giá CURB-65 / tiêu chuẩn chuyển đường uống.
import { ArrowDown, ArrowUp, Check, X } from 'lucide-react'
import type { CaseRecord } from '../lib/ward'
import { cn } from '../lib/utils'
import { Sources } from './bits'

const num = (v: number) => v.toLocaleString('vi-VN', { maximumFractionDigits: 2 })

function Card({ title, children, className }: { title: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={cn('rounded-2xl border border-line bg-card p-4 shadow-[var(--shadow-1)]', className)}>
      <h2 className="m-0 mb-2 font-display text-[16px] font-bold">{title}</h2>
      {children}
    </section>
  )
}

export function Overview({ rec, single }: { rec: CaseRecord; single?: boolean }) {
  const { curb65, stepDown } = rec.assessment
  const sources = rec.sources
  return (
    <div className={cn("grid gap-3", single ? "grid-cols-1 [&>*]:!col-span-1" : "lg:grid-cols-2")}>
      <Card title="Lý do vào viện">
        <p className="m-0">{rec.chiefComplaint}</p>
        <p className="note mt-1 mb-0">{rec.history}</p>
        <div className="h-sm">Thuốc đang dùng</div>
        <ul className="m-0 pl-5">{rec.homeMeds.length ? rec.homeMeds.map((m) => <li key={m}>{m}</li>) : <li className="text-muted">Không ghi nhận</li>}</ul>
        <div className="h-sm">Thang điểm điều dưỡng</div>
        <p className="m-0 text-[14px]">Braden {rec.nursing.braden ?? '—'} · Morse {rec.nursing.morse ?? '—'}</p>
      </Card>

      <Card title="Sinh hiệu">
        <table className="w-full text-[14px]">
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
        <p className="note mt-2 mb-0">Ngưỡng theo tiêu chuẩn ổn định lâm sàng của hướng dẫn viêm phổi cộng đồng.</p>
        <Sources ids={[rec.vitalsSource]} all={sources} />
      </Card>

      <Card title="Xét nghiệm" className="lg:col-span-2">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[520px] text-[14px]">
            <thead><tr className="text-left text-[12px] text-muted"><th className="pb-1 font-medium">Xét nghiệm</th><th className="pb-1 font-medium">Kết quả</th><th className="pb-1 font-medium">Khoảng tham chiếu</th><th className="pb-1 font-medium">Lần trước</th></tr></thead>
            <tbody>
              {rec.labs.map((l) => (
                <tr key={l.loinc} className="border-t border-line align-top">
                  <td className="py-1.5">{l.name}<span className="code block">LOINC {l.loinc}</span></td>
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
        <p className="note mt-2 mb-0">Khoảng tham chiếu từ danh mục chuẩn LOINC trong kho tri thức (knowledge/shared_standards).</p>
      </Card>

      {curb65 && (
        <Card title={`CURB-65 lúc vào viện: ${curb65.score} điểm`}>
          <ul className="m-0 grid list-none gap-1 p-0 text-[14px]">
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
          <ul className="m-0 grid list-none gap-1 p-0 text-[14px]">
            {stepDown.items.map((i) => (
              <li key={i.label} className="flex items-start gap-2">
                {i.ok ? <Check className="mt-0.5 size-4 shrink-0 text-ok" aria-label="đạt" /> : <X className="mt-0.5 size-4 shrink-0 text-danger" aria-label="chưa đạt" />}{i.label}
              </li>
            ))}
          </ul>
          <Sources ids={stepDown.sources} all={sources} />
        </Card>
      )}
    </div>
  )
}
