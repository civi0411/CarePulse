import {
  CheckCircle2,
  FileSignature,
  Pill,
  TrendingDown,
} from 'lucide-react'
import { useState } from 'react'
import { clinicalApi } from '../../api/client'
import { SignGateDialog } from '../../components/clinical/SignGateDialog'
import { useClinicalStore } from '../../store/clinicalStore'
import type { Encounter, Patient } from '../../types/clinical'

export function DischargeStep({
  patient,
  encounter,
}: {
  patient: Patient
  encounter: Encounter
}) {
  const { approveIvToOralSwitchGate6, signDischargeSummaryGate5 } = useClinicalStore()
  const [gate6Open, setGate6Open] = useState(false)
  const [gate5Open, setGate5Open] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const { ivToOralSwitch, summaryForm01 } = encounter.discharge
  const isGate6Signed = !!ivToOralSwitch.approvedBy
  const isGate5Signed = !!summaryForm01.signedDoctor

  const handleSignGate6 = async (doctorName: string) => {
    try {
      await clinicalApi.approveGate(
        'GATE_6',
        {
          actor_role: 'attending_physician',
          actor_id: doctorName,
          payload: { encounter_id: encounter.id, delta_crp: '-78.8%' },
        },
        encounter.id
      )
      approveIvToOralSwitchGate6(encounter.id, doctorName)
      setErrorMessage(null)
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err)
      setErrorMessage(`Lỗi phê duyệt GATE_6: ${msg}`)
    }
  }

  const handleSignGate5 = async (doctorName: string) => {
    try {
      await clinicalApi.approveGate(
        'GATE_5',
        {
          actor_role: 'attending_physician',
          actor_id: doctorName,
          payload: { encounter_id: encounter.id, discharge_status: 'hoan_tat' },
        },
        encounter.id
      )
      signDischargeSummaryGate5(encounter.id, doctorName)
      setErrorMessage(null)
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err)
      setErrorMessage(`Lỗi phê duyệt GATE_5: ${msg}`)
    }
  }

  return (
    <div className="space-y-6">
      {/* Error Banner */}
      {errorMessage && (
        <div className="rounded-lg border border-red-300 bg-red-50 p-3 text-[13px] text-red-700 font-medium">
          {errorMessage}
        </div>
      )}

      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="rounded bg-line px-2 py-0.5 font-mono text-[11px] font-bold uppercase tracking-wider text-ink">
              GATE 6 & GATE 5
            </span>
            <h2 className="text-[18px] font-bold text-ink">Giai đoạn 7: Diễn tiến Ngày 3 & Ra Viện (Form 01/BV-BYT)</h2>
          </div>
          <p className="text-[12px] text-ink-2 mt-0.5">
            Đánh giá Delta Lab đáp ứng điều trị, phê duyệt chuyển kháng sinh uống (GATE_6) và ký tóm tắt bệnh án ra viện (GATE_5)
          </p>
        </div>

        <div className="flex items-center gap-2">
          {isGate5Signed ? (
            <span className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-[12px] font-bold text-emerald-700">
              <CheckCircle2 className="h-4 w-4" />
              <span>Người bệnh ĐÃ HOÀN TẤT THỦ TỤC RA VIỆN</span>
            </span>
          ) : (
            <span className="text-[12px] text-ink-2 font-mono">
              Quy chuẩn QĐ 4815/QĐ-BYT
            </span>
          )}
        </div>
      </div>

      {/* Delta Lab & Clinical Improvement Highlights */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* CRP Delta Card */}
        <div className="rounded-xl border border-line bg-surface p-4 shadow-2xs">
          <div className="flex items-center justify-between text-ink-2 text-[12px]">
            <span>Chỉ số Viêm CRP (Delta Lab)</span>
            <span className="flex items-center text-emerald-600 font-bold text-[11px]">
              <TrendingDown className="h-3.5 w-3.5 mr-0.5" /> -78.8%
            </span>
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-[24px] font-bold text-emerald-600 font-mono">25.0</span>
            <span className="text-[13px] text-ink-2">mg/L</span>
            <span className="text-[11px] text-ink-2 line-through ml-2">118.0 mg/L</span>
          </div>
          <div className="mt-1 text-[11px] text-ink-2">Đáp ứng kháng sinh vượt ngưỡng mục tiêu (&gt; 50%)</div>
        </div>

        {/* WBC Delta Card */}
        <div className="rounded-xl border border-line bg-surface p-4 shadow-2xs">
          <div className="flex items-center justify-between text-ink-2 text-[12px]">
            <span>Số lượng Bạch cầu (WBC)</span>
            <span className="flex items-center text-emerald-600 font-bold text-[11px]">
              <TrendingDown className="h-3.5 w-3.5 mr-0.5" /> Bình thường hóa
            </span>
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-[24px] font-bold text-ink font-mono">7.8</span>
            <span className="text-[13px] text-ink-2">G/L</span>
            <span className="text-[11px] text-ink-2 line-through ml-2">14.8 G/L</span>
          </div>
          <div className="mt-1 text-[11px] text-ink-2">Hết hội chứng nhiễm khuẩn huyết học</div>
        </div>

        {/* SpO2 Recovery Card */}
        <div className="rounded-xl border border-line bg-surface p-4 shadow-2xs">
          <div className="flex items-center justify-between text-ink-2 text-[12px]">
            <span>Độ bão hòa Oxy (SpO₂) Khí trời</span>
            <span className="text-emerald-600 font-bold text-[11px]">Ổn định</span>
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-[24px] font-bold text-ink font-mono">97%</span>
            <span className="text-[11px] text-ink-2 line-through ml-2">93%</span>
          </div>
          <div className="mt-1 text-[11px] text-ink-2">Hết khó thở, phổi hết ran nổ ẩm</div>
        </div>
      </div>

      {/* GATE_6: IV-to-Oral Transition Card */}
      <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
          <div className="flex items-center gap-2">
            <span className="rounded bg-line px-2 py-0.5 font-mono text-[11px] font-bold uppercase text-ink">
              GATE 6
            </span>
            <h3 className="text-[14px] font-semibold text-ink">
              Chuyển Kháng sinh Tiêm sang Uống (IV-to-Oral Switch)
            </h3>
          </div>

          <div>
            {!isGate6Signed ? (
              <button
                type="button"
                onClick={() => setGate6Open(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-ink bg-ink px-3.5 py-1.5 text-[12px] font-semibold text-surface hover:bg-ink-2 transition-colors shadow-2xs"
              >
                <FileSignature className="h-3.5 w-3.5" />
                <span>Ký Duyệt Chuyển Kháng sinh Uống (GATE_6)</span>
              </button>
            ) : (
              <span className="inline-flex items-center gap-1 rounded bg-emerald-500/10 px-2.5 py-1 text-[11px] font-bold text-emerald-700">
                <CheckCircle2 className="h-3.5 w-3.5" />
                <span>Đã duyệt bởi: {ivToOralSwitch.approvedBy} ({ivToOralSwitch.approvedAt})</span>
              </span>
            )}
          </div>
        </div>

        {/* 5 Clinical Criteria Checklist */}
        <div className="space-y-2 text-[12px]">
          <span className="font-semibold text-ink block">
            5 Tiêu chuẩn Lâm sàng bắt buộc theo Quyết định 4815/QĐ-BYT:
          </span>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2 pt-1">
            <div className="flex items-center gap-2 rounded bg-emerald-500/10 p-2 text-emerald-800">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
              <span>1. Hết sốt liên tục &gt; 24 giờ (Nhiệt độ 36.8°C)</span>
            </div>
            <div className="flex items-center gap-2 rounded bg-emerald-500/10 p-2 text-emerald-800">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
              <span>2. Mạch &lt; 100 lần/phút & Huyết áp ổn định (M 76, HA 120/75)</span>
            </div>
            <div className="flex items-center gap-2 rounded bg-emerald-500/10 p-2 text-emerald-800">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
              <span>3. Nhịp thở &lt; 24 lần/phút & SpO₂ ≥ 95% khí trời (SpO₂ 97%)</span>
            </div>
            <div className="flex items-center gap-2 rounded bg-emerald-500/10 p-2 text-emerald-800">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
              <span>4. Dung nạp đường tiêu hóa tốt, không nôn trớ</span>
            </div>
            <div className="flex items-center gap-2 rounded bg-emerald-500/10 p-2 text-emerald-800 md:col-span-2">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
              <span>5. Chỉ số viêm CRP giảm &gt; 50% (Thực tế: Giảm 78.8% từ 118 xuống 25 mg/L)</span>
            </div>
          </div>

          <div className="mt-3 rounded border border-line bg-sunken p-3 text-[13px] flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Pill className="h-4 w-4 text-ink-2" />
              <span className="font-semibold text-ink">Thuốc kháng sinh uống đề xuất: </span>
              <span className="font-mono text-ink">{ivToOralSwitch.proposedOralDrug}</span>
            </div>
            <span className="text-[11px] font-mono text-ink-2">Dùng trong 4 ngày tiếp theo</span>
          </div>
        </div>
      </div>

      {/* GATE_5: Discharge Summary Form 01/BV-BYT */}
      <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
          <div className="flex items-center gap-2">
            <span className="rounded bg-line px-2 py-0.5 font-mono text-[11px] font-bold uppercase text-ink">
              GATE 5
            </span>
            <h3 className="text-[14px] font-semibold text-ink">
              Hồ sơ Bệnh án Ra viện — Mẫu 01/BV-BYT
            </h3>
          </div>

          <div>
            {!isGate5Signed ? (
              <button
                type="button"
                onClick={() => setGate5Open(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-ink bg-ink px-4 py-1.5 text-[12px] font-semibold text-surface hover:bg-ink-2 transition-colors shadow-2xs"
              >
                <FileSignature className="h-3.5 w-3.5" />
                <span>Ký Giấy Ra Viện & Xuất viện (GATE_5)</span>
              </button>
            ) : (
              <span className="inline-flex items-center gap-1 rounded bg-emerald-500/10 px-2.5 py-1 text-[11px] font-bold text-emerald-700">
                <CheckCircle2 className="h-3.5 w-3.5" />
                <span>Đã ký xuất viện bởi: {summaryForm01.signedDoctor} ({summaryForm01.signedAt})</span>
              </span>
            )}
          </div>
        </div>

        {/* Discharge Summary Sheet */}
        <div className="rounded-lg border border-line-strong bg-sunken/40 p-4 space-y-3 text-[13px]">
          <div>
            <span className="font-bold text-ink block text-[11px] uppercase tracking-wider text-ink-2">
              Chẩn đoán lúc ra viện:
            </span>
            <p className="mt-0.5 font-semibold text-ink">{summaryForm01.dischargeDiagnosis}</p>
          </div>

          <div>
            <span className="font-bold text-ink block text-[11px] uppercase tracking-wider text-ink-2">
              Tóm tắt quá trình điều trị nội trú:
            </span>
            <p className="mt-0.5 text-ink leading-relaxed">{summaryForm01.treatmentCourse}</p>
          </div>

          <div>
            <span className="font-bold text-ink block text-[11px] uppercase tracking-wider text-ink-2">
              Đơn thuốc mang về nhà:
            </span>
            <ul className="mt-1 list-disc list-inside space-y-0.5 text-ink">
              {summaryForm01.dischargeMeds.map((med, idx) => (
                <li key={idx} className="font-mono text-[12px]">{med}</li>
              ))}
            </ul>
          </div>

          <div>
            <span className="font-bold text-ink block text-[11px] uppercase tracking-wider text-ink-2">
              Kế hoạch theo dõi & Hẹn tái khám:
            </span>
            <p className="mt-0.5 text-ink">{summaryForm01.followUpPlan}</p>
          </div>
        </div>
      </div>

      {/* Dialog for GATE_6 */}
      <SignGateDialog
        isOpen={gate6Open}
        gateCode="GATE_6"
        gateTitle="Phê duyệt Chuyển đổi Kháng sinh Đường uống (IV-to-Oral)"
        signerRole="DOCTOR"
        summary={[
          { label: 'Thuốc chuyển đổi', value: ivToOralSwitch.proposedOralDrug || 'Cefpodoxime 200mg PO' },
          { label: 'Đáp ứng Delta Lab', value: 'CRP giảm 78.8% (Đạt tiêu chuẩn BYT)' },
          { label: 'Người bệnh', value: `${patient.fullName} (PID: ${patient.pid})` },
        ]}
        onClose={() => setGate6Open(false)}
        onSign={handleSignGate6}
      />

      {/* Dialog for GATE_5 */}
      <SignGateDialog
        isOpen={gate5Open}
        gateCode="GATE_5"
        gateTitle="Ký Xác nhận Tóm tắt Bệnh án Ra viện (Mẫu 01/BV-BYT)"
        signerRole="DOCTOR"
        summary={[
          { label: 'Văn bản y tế', value: 'Mẫu 01/BV-BYT Giấy ra viện' },
          { label: 'Chẩn đoán kết thúc', value: summaryForm01.dischargeDiagnosis },
          { label: 'Người bệnh', value: `${patient.fullName} (PID: ${patient.pid})` },
        ]}
        onClose={() => setGate5Open(false)}
        onSign={handleSignGate5}
      />
    </div>
  )
}
