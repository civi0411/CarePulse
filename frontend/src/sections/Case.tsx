import { ArrowDown, ArrowUp, Check } from 'lucide-react'
import { Section } from '../components/Section'
import { patient } from '../mock/patient'
import type { Measurement, MeasurementFlag } from '../types'

const flagView: Record<MeasurementFlag, { text: string; cls: string; Icon: typeof Check }> = {
  high: { text: 'Cao', cls: 'text-danger', Icon: ArrowUp },
  low: { text: 'Thấp', cls: 'text-danger', Icon: ArrowDown },
  normal: { text: 'Trong khoảng', cls: 'text-ink-3', Icon: Check },
  'on-target': { text: 'Đạt mục tiêu', cls: 'text-ok', Icon: Check },
}

function MeasureTable({ caption, rows }: { caption: string; rows: Measurement[] }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-line bg-surface">
      <table className="w-full min-w-[30rem] border-collapse text-left text-[15px]">
        <caption className="border-b border-line px-4 py-2.5 text-left text-sm font-semibold">{caption}</caption>
        <thead>
          <tr className="border-b border-line text-[13px] text-ink-3">
            <th scope="col" className="px-4 py-2 font-medium">Chỉ số</th>
            <th scope="col" className="px-2 py-2 text-right font-medium">Kết quả</th>
            <th scope="col" className="px-2 py-2 font-medium">Đơn vị</th>
            <th scope="col" className="px-2 py-2 font-medium">Tham chiếu</th>
            <th scope="col" className="px-4 py-2 font-medium">Đánh giá</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((m) => {
            const v = flagView[m.flag]
            return (
              <tr key={m.id}>
                <th scope="row" className="px-4 py-2 font-medium">{m.label}</th>
                <td className="px-2 py-2 text-right font-semibold">{m.value}</td>
                <td className="px-2 py-2 text-ink-2">{m.unit}</td>
                <td className="px-2 py-2 text-ink-2">{m.reference}</td>
                <td className="px-4 py-2">
                  <span className={`inline-flex items-center gap-1 font-medium ${v.cls}`}>
                    <v.Icon size={14} strokeWidth={2} aria-hidden />
                    {v.text}
                  </span>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

export function Case() {
  return (
    <Section
      id="ca-minh-hoa"
      title="Ca minh họa"
      lead="Ca giả định dùng xuyên suốt trang này. Đây là phần AI đọc làm đầu vào."
    >
      <div className="rounded-lg border border-line bg-surface p-4">
        <p className="text-sm text-ink-3">
          Mã ca <span className="font-mono">{patient.caseCode}</span> · {patient.sex}, {patient.age} tuổi, {patient.weightKg} kg · {patient.ward}
        </p>
        <p className="mt-2 text-lg font-semibold">{patient.diagnosis}</p>
        <p className="mt-1 text-ink-2">{patient.presentation}</p>
        <dl className="mt-4 grid gap-x-6 gap-y-3 text-[15px] sm:grid-cols-3">
          <div>
            <dt className="text-ink-3">Tiền sử</dt>
            <dd>{patient.history.join('; ')}</dd>
          </div>
          <div>
            <dt className="text-ink-3">Dị ứng</dt>
            <dd>{patient.allergies.join('; ')}</dd>
          </div>
          <div>
            <dt className="text-ink-3">Thuốc đang dùng</dt>
            <dd>{patient.currentMeds.join('; ')}</dd>
          </div>
        </dl>
      </div>
      <div className="mt-4 grid gap-4">
        <MeasureTable caption="Sinh hiệu" rows={patient.vitals} />
        <MeasureTable caption="Xét nghiệm" rows={patient.labs} />
      </div>
    </Section>
  )
}
