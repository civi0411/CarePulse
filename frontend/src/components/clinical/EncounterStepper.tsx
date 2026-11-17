import {
  Activity,
  CheckCircle2,
  FileCheck2,
  FlaskConical,
  HeartHandshake,
  LogOut,
  Pill,
  Stethoscope,
} from 'lucide-react'
import type { ClinicalStageId, Encounter } from '../../types/clinical'

interface StepConfig {
  id: ClinicalStageId
  label: string
  sublabel: string
  icon: any
  badge?: string
}

const STEPS: StepConfig[] = [
  { id: 'intake', label: '1. Đón tiếp & Khám', sublabel: 'Triệu chứng & Sinh hiệu', icon: Stethoscope },
  { id: 'workup', label: '2. Chỉ định Cận lâm sàng', sublabel: 'AI gợi ý Lab', icon: FlaskConical },
  { id: 'results', label: '3. Kết quả Xét nghiệm', sublabel: 'Bảng trị số & Delta Lab', icon: Activity },
  { id: 'diagnosis', label: '4. Chẩn đoán lâm sàng', sublabel: 'CURB-65 & ICD-10', icon: FileCheck2, badge: 'GATE 3' },
  { id: 'orders', label: '5. Y lệnh & Phanh an toàn', sublabel: 'CPOE & DDI Check', icon: Pill, badge: 'GATE 4' },
  { id: 'care', label: '6. Kế hoạch CS & eMAR', sublabel: 'NANDA & Lịch tiêm truyền', icon: HeartHandshake, badge: 'NANDA' },
  { id: 'discharge', label: '7. Diễn tiến & Xuất viện', sublabel: 'Kháng sinh IV-PO & BV-BYT', icon: LogOut, badge: 'GATE 6/5' },
]

export function EncounterStepper({
  encounter,
  currentStage,
  onSelectStage,
}: {
  encounter: Encounter
  currentStage: ClinicalStageId
  onSelectStage: (stage: ClinicalStageId) => void
}) {
  const isStepCompleted = (stageId: ClinicalStageId): boolean => {
    switch (stageId) {
      case 'intake':
        return !!encounter.intake.completedAt
      case 'workup':
        return encounter.workup.labOrders.some((o) => o.status === 'completed' || o.status === 'ordered')
      case 'results':
        return encounter.labResults.length > 0
      case 'diagnosis':
        return encounter.diagnosis.status === 'approved_gate3'
      case 'orders':
        return encounter.medicationOrders.some((m) => m.status === 'approved_gate4')
      case 'care':
        return encounter.nursingCare.emar.some((e) => e.status === 'administered')
      case 'discharge':
        return encounter.discharge.status === 'discharged'
      default:
        return false
    }
  }

  return (
    <div className="border-b border-line bg-sunken/40 px-6 py-2.5 overflow-x-auto">
      <nav className="flex items-center gap-1 min-w-[960px]">
        {STEPS.map((step, idx) => {
          const Icon = step.icon
          const isActive = currentStage === step.id
          const completed = isStepCompleted(step.id)

          return (
            <div key={step.id} className="flex items-center">
              <button
                type="button"
                onClick={() => onSelectStage(step.id)}
                className={`group flex items-center gap-2.5 rounded-lg px-3 py-1.5 text-left transition-all ${
                  isActive
                    ? 'bg-surface border border-line-strong shadow-xs text-ink'
                    : 'text-ink-2 hover:bg-surface/70 hover:text-ink'
                }`}
              >
                <div
                  className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-[13px] font-semibold transition-colors ${
                    isActive
                      ? 'bg-ink text-surface'
                      : completed
                      ? 'bg-emerald-500/15 text-emerald-600'
                      : 'bg-line text-ink-2'
                  }`}
                >
                  {completed ? <CheckCircle2 className="h-4 w-4" /> : <Icon className="h-3.5 w-3.5" />}
                </div>

                <div className="flex flex-col">
                  <div className="flex items-center gap-1.5">
                    <span className="text-[13px] font-medium leading-none">{step.label}</span>
                    {step.badge && (
                      <span
                        className={`rounded px-1 py-0.2 font-mono text-[9px] font-bold uppercase tracking-wider ${
                          completed
                            ? 'bg-emerald-500/15 text-emerald-700'
                            : 'bg-line text-ink-2'
                        }`}
                      >
                        {step.badge}
                      </span>
                    )}
                  </div>
                  <span className="text-[11px] text-ink-2 leading-tight mt-0.5">{step.sublabel}</span>
                </div>
              </button>

              {idx < STEPS.length - 1 && (
                <div className="mx-1 h-4 w-px bg-line shrink-0" aria-hidden="true" />
              )}
            </div>
          )
        })}
      </nav>
    </div>
  )
}

