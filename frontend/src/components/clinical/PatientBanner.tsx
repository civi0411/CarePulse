import { AlertTriangle, Clock, Copy, HeartPulse, ShieldAlert, User } from 'lucide-react'
import { useState } from 'react'
import type { Encounter, Patient } from '../../types/clinical'

export function PatientBanner({
  patient,
  encounter,
}: {
  patient: Patient
  encounter: Encounter
}) {
  const [copied, setCopied] = useState(false)

  const handleCopyPid = () => {
    navigator.clipboard.writeText(patient.pid)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  const triageStyles = {
    P1_CRITICAL: 'bg-red-500/10 text-red-600 border-red-500/30',
    P2_URGENT: 'bg-amber-500/10 text-amber-600 border-amber-500/30',
    P3_STANDARD: 'bg-blue-500/10 text-blue-600 border-blue-500/30',
    P4_NON_URGENT: 'bg-zinc-500/10 text-zinc-600 border-zinc-500/30',
  }

  const triageLabels = {
    P1_CRITICAL: 'P1 - CẤP CỨU KHẨN',
    P2_URGENT: 'P2 - ƯU TIÊN CAO',
    P3_STANDARD: 'P3 - TIÊU CHUẨN',
    P4_NON_URGENT: 'P4 - KHÔNG KHẨN',
  }

  return (
    <div className="sticky top-0 z-20 border-b border-line bg-surface/95 backdrop-blur-md px-6 py-3 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-4">
        {/* Patient Identity */}
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border border-line-strong bg-sunken text-ink">
            <User className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-[17px] font-semibold text-ink tracking-tight">{patient.fullName}</h2>
              <span className="text-[14px] text-ink-2">
                {patient.age}T • {patient.gender} • NS: {patient.dob}
              </span>
              <button
                type="button"
                onClick={handleCopyPid}
                className="inline-flex items-center gap-1 rounded bg-sunken px-1.5 py-0.5 font-mono text-[11px] font-semibold text-ink-2 hover:bg-line transition-colors"
                title="Bấm để sao chép PID"
              >
                <span>PID: {patient.pid}</span>
                <Copy className="h-3 w-3" />
              </button>
              {copied && <span className="text-[10px] text-emerald-600 font-medium">Đã chép!</span>}
            </div>
            <div className="flex items-center gap-3 text-[12px] text-ink-2 mt-0.5">
              <span>{patient.department}</span>
              <span>•</span>
              <span className="font-medium text-ink">{patient.bed}</span>
              <span>•</span>
              <span>BHYT: {patient.insuranceId}</span>
            </div>
          </div>
        </div>

        {/* Triage & Clinical Warnings */}
        <div className="flex flex-wrap items-center gap-2">
          {/* Triage Badge */}
          <span
            className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-[11px] font-bold ${
              triageStyles[encounter.triage]
            }`}
          >
            <Clock className="h-3 w-3" />
            {triageLabels[encounter.triage]}
          </span>

          {/* Allergies Alert */}
          {patient.allergies.length > 0 ? (
            <div className="inline-flex items-center gap-1.5 rounded-md border border-red-500/30 bg-red-500/10 px-2.5 py-1 text-[12px] font-semibold text-red-600">
              <ShieldAlert className="h-3.5 w-3.5" />
              <span>Dị ứng: {patient.allergies.map((a) => a.allergen).join(', ')}</span>
            </div>
          ) : (
            <span className="inline-flex items-center gap-1 rounded-md border border-line bg-sunken px-2 py-0.5 text-[11px] text-ink-2">
              Chưa ghi nhận dị ứng
            </span>
          )}

          {/* High-Risk Med Alert (Warfarin/Insulin) */}
          {patient.currentMedications.some((m) => m.toLowerCase().includes('warfarin')) && (
            <div className="inline-flex items-center gap-1.5 rounded-md border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-[12px] font-semibold text-amber-700">
              <AlertTriangle className="h-3.5 w-3.5" />
              <span>Đang dùng Kháng đông (Warfarin)</span>
            </div>
          )}

          {/* Latest Vitals Quick Pill */}
          {encounter.intake.vitals && (
            <div className="hidden lg:flex items-center gap-2 rounded-md border border-line bg-sunken px-2.5 py-1 text-[12px] font-mono text-ink">
              <HeartPulse className="h-3.5 w-3.5 text-red-500" />
              <span>
                HA: {encounter.intake.vitals.bloodPressureSystolic}/{encounter.intake.vitals.bloodPressureDiastolic}
              </span>
              <span>•</span>
              <span>M: {encounter.intake.vitals.heartRate}</span>
              <span>•</span>
              <span className={encounter.intake.vitals.temperature >= 38 ? 'text-red-600 font-bold' : ''}>
                T: {encounter.intake.vitals.temperature}°C
              </span>
              <span>•</span>
              <span className={encounter.intake.vitals.spO2 < 95 ? 'text-red-600 font-bold' : ''}>
                SpO₂: {encounter.intake.vitals.spO2}%
              </span>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

