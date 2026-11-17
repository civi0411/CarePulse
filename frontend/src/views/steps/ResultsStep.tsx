import {
  AlertOctagon,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileCheck2,
} from 'lucide-react'
import { useClinicalStore } from '../../store/clinicalStore'
import type { Encounter, Patient } from '../../types/clinical'

export function ResultsStep({
  patient: _patient,
  encounter,
  onProceed,
}: {
  patient: Patient
  encounter: Encounter
  onProceed: () => void
}) {
  const { advanceStage } = useClinicalStore()
  const results = encounter.labResults

  const handleProceedToDiagnosis = () => {
    advanceStage(encounter.id, 'diagnosis')
    onProceed()
  }

  const flagBadge = (flag: string) => {
    switch (flag) {
      case 'CRITICAL':
        return (
          <span className="inline-flex items-center gap-1 rounded bg-red-600 px-2 py-0.5 font-mono text-[11px] font-bold text-white shadow-2xs">
            <AlertOctagon className="h-3 w-3" />
            <span>NGHIÊM TRỌNG</span>
          </span>
        )
      case 'HIGH':
        return (
          <span className="inline-flex items-center gap-1 rounded bg-amber-500/20 border border-amber-500/40 px-2 py-0.5 font-mono text-[11px] font-bold text-amber-800">
            <AlertTriangle className="h-3 w-3" />
            <span>TĂNG CAO</span>
          </span>
        )
      case 'LOW':
        return (
          <span className="inline-flex items-center gap-1 rounded bg-blue-500/20 border border-blue-500/40 px-2 py-0.5 font-mono text-[11px] font-bold text-blue-800">
            <span>GIẢM THẤP</span>
          </span>
        )
      default:
        return (
          <span className="inline-flex items-center gap-1 rounded bg-emerald-500/10 px-2 py-0.5 font-mono text-[11px] font-bold text-emerald-700">
            <CheckCircle2 className="h-3 w-3" />
            <span>BÌNH THƯỜNG</span>
          </span>
        )
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
        <div>
          <h2 className="text-[18px] font-bold text-ink">Giai đoạn 3: Bảng Kết quả Xét nghiệm & Đánh giá Cận lâm sàng</h2>
          <p className="text-[12px] text-ink-2">
            Tổng hợp dữ liệu kết quả phân tích từ hệ thống LIS bệnh viện và so sánh với khoảng tham chiếu sinh lý
          </p>
        </div>

        <button
          type="button"
          onClick={handleProceedToDiagnosis}
          className="inline-flex items-center gap-2 rounded-lg border border-ink bg-ink px-4 py-2 text-[13px] font-semibold text-surface hover:bg-ink-2 transition-colors shadow-xs"
        >
          <span>Tiến hành Chẩn đoán & Tính CURB-65</span>
          <ArrowRight className="h-4 w-4" />
        </button>
      </div>

      {/* Lab Results Table */}
      <div className="rounded-xl border border-line bg-surface overflow-hidden shadow-2xs">
        <table className="w-full text-left text-[13px] border-collapse">
          <thead>
            <tr className="border-b border-line bg-sunken/60 text-[11px] font-semibold uppercase tracking-wider text-ink-2">
              <th className="py-3 px-4">Tên xét nghiệm</th>
              <th className="py-3 px-3">Mã chỉ tiêu</th>
              <th className="py-3 px-3 font-mono">Kết quả đo được</th>
              <th className="py-3 px-3">Đơn vị</th>
              <th className="py-3 px-3">Khoảng tham chiếu</th>
              <th className="py-3 px-4 text-right">Đánh giá cờ</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {results.map((res, idx) => (
              <tr
                key={idx}
                className={res.flag === 'CRITICAL' ? 'bg-red-500/5' : res.flag === 'HIGH' ? 'bg-amber-500/5' : ''}
              >
                <td className="py-3 px-4 font-semibold text-ink">{res.name}</td>
                <td className="py-3 px-3 font-mono text-[12px] text-ink-2">{res.code}</td>
                <td className="py-3 px-3 font-mono font-bold text-[14px] text-ink">{res.value}</td>
                <td className="py-3 px-3 text-ink-2">{res.unit}</td>
                <td className="py-3 px-3 text-ink-2 font-mono text-[12px]">{res.referenceRange}</td>
                <td className="py-3 px-4 text-right">{flagBadge(res.flag)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Clinical Interpretation Card */}
      <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-3">
        <div className="flex items-center gap-2 border-b border-line pb-2">
          <FileCheck2 className="h-4 w-4 text-ink-2" />
          <h3 className="text-[14px] font-semibold text-ink">Tổng hợp Biện luận Lâm sàng</h3>
        </div>

        <div className="text-[13px] leading-relaxed text-ink space-y-2">
          <p>
            • <strong>Hội chứng đáp ứng viêm & Nhiễm khuẩn: </strong>
            Bạch cầu tăng 14.8 G/L với ưu thế đa nhân trung tính (84.5%). CRP tăng vọt 118 mg/L và Procalcitonin 2.15 ng/mL khẳng định chẩn đoán nhiễm khuẩn hô hấp cấp tính do vi khuẩn, không đơn thuần là nhiễm virus thông thường.
          </p>
          <p>
            • <strong>Kiểm soát thuốc chống đông (Warfarin): </strong>
            Chỉ số đông máu INR đạt 2.45 (nằm hoàn hảo trong ngưỡng điều trị mục tiêu 2.0 - 3.0 cho rung nhĩ). Tuyệt đối thận trọng khi phối hợp thuốc kháng sinh để tránh đẩy INR lên cao gây xuất huyết.
          </p>
          <p>
            • <strong>Chức năng thận: </strong>
            Mức lọc cầu thận eGFR ước tính 68.2 mL/min/1.73m² (giai đoạn bình thường/giảm nhẹ sinh lý theo tuổi 67). An toàn cho liều kháng sinh chuẩn Ceftriaxone 2g/ngày.
          </p>
        </div>
      </div>
    </div>
  )
}
