import { ArrowDown, ArrowUp, Check, ExternalLink } from 'lucide-react'
import { StatusLabel } from '../components/StatusLabel'
import { patient } from '../mock/patient'
import type { Measurement, MeasurementFlag } from '../types'

const flagView: Record<MeasurementFlag, { text: string; cls: string; Icon: typeof Check }> = {
  high: { text: 'Cao', cls: 'text-danger', Icon: ArrowUp },
  low: { text: 'Thấp', cls: 'text-danger', Icon: ArrowDown },
  normal: { text: 'Bình thường', cls: 'text-ink-3', Icon: Check },
  'on-target': { text: 'Đạt mục tiêu', cls: 'text-ok', Icon: Check },
}

function Rows({ title, rows }: { title: string; rows: Measurement[] }) {
  return (
    <section className="border-t border-line px-4 py-3">
      <h3 className="text-[12px] font-semibold uppercase tracking-wider text-ink-3">{title}</h3>
      <ul className="mt-2 space-y-2">
        {rows.map((m) => {
          const v = flagView[m.flag]
          return (
            <li key={m.id} className="text-[14px]">
              <div className="flex items-baseline justify-between gap-2">
                <span className="text-ink">{m.label}</span>
                <span className="tnum font-semibold text-ink">
                  {m.value} <span className="font-normal text-ink-3">{m.unit}</span>
                </span>
              </div>
              <div className="flex items-center justify-between gap-2 text-[12px] text-ink-3">
                <span>Khoảng TC: {m.reference}</span>
                <span className={`inline-flex items-center gap-0.5 font-medium ${v.cls}`}>
                  <v.Icon size={12} strokeWidth={2.25} aria-hidden />
                  {v.text}
                </span>
              </div>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

export function PatientPanel({
  visitId,
  pid,
  onOpenVisit,
}: {
  visitId: string
  pid: string
  onOpenVisit?: (id: string) => void
}) {
  return (
    <aside aria-label="Hồ sơ người bệnh" className="rounded-lg border border-line bg-surface">
      <div className="px-4 py-3">
        <p className="text-[12px] font-mono text-ink-3">
          VISIT {visitId} · PID {pid}
        </p>
        <h2 className="mt-1 text-base font-bold text-ink">
          Nguyễn Văn An
        </h2>
        <p className="text-[13px] text-ink-2">
          {patient.sex}, {patient.age} tuổi · {patient.weightKg} kg · Khoa Nội Tổng Hợp
        </p>

        <div className="mt-3 border-t border-line/60 pt-2.5">
          <p className="text-[12px] font-semibold text-ink-3">CHẨN ĐOÁN TIẾP NHẬN</p>
          <p className="mt-0.5 text-[14px] font-medium leading-snug text-ink">{patient.diagnosis}</p>
        </div>

        <dl className="mt-3 space-y-2 text-[13px]">
          <div>
            <dt className="font-semibold text-ink-3">TIỀN SỬ BỆNH</dt>
            <dd className="mt-0.5 text-ink-2">{patient.history.join('; ')}</dd>
          </div>

          <div>
            <dt className="font-semibold text-ink-3">THUỐC ĐANG DÙNG</dt>
            <dd className="mt-0.5 font-medium text-ink">
              {patient.currentMeds.join('; ')}
            </dd>
          </div>

          <div>
            <dt className="font-semibold text-ink-3">DỊ ỨNG THUỐC</dt>
            <dd className="mt-1">
              <StatusLabel
                kind="watch"
                label={patient.allergies.join('; ')}
                className="whitespace-normal text-left"
              />
            </dd>
          </div>
        </dl>

        {/* Link to previous visit V2603-0117 */}
        {onOpenVisit && (
          <div className="mt-3.5 border-t border-line/60 pt-2.5">
            <button
              type="button"
              onClick={() => onOpenVisit('V2603-0117')}
              className="inline-flex w-full items-center justify-between rounded-md border border-line bg-sunken px-2.5 py-1.5 text-left text-[12px] font-medium text-ink hover:border-ink"
            >
              <span>Xem hồ sơ trước (V2603-0117 - Tim mạch)</span>
              <ExternalLink size={12} className="text-ink-3" />
            </button>
          </div>
        )}
      </div>

      <Rows title="Sinh hiệu vào viện" rows={patient.vitals} />
      <Rows title="Xét nghiệm ban đầu" rows={patient.labs} />
    </aside>
  )
}
