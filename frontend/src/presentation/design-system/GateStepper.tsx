import { CheckCircle2, Circle, Lock } from 'lucide-react'
import type { GateStepSummary } from '../../domain/policies/gateLifecycleCalculator'
import { cn } from '../../lib/utils'

/** Thanh hiển thị 4 Cổng Kiểm soát Con người (GATE_3 -> GATE_4 -> GATE_6 -> GATE_5). */
export function GateStepper({ gates }: { gates: GateStepSummary[] }) {
  if (!gates.length) return null
  return (
    <div
      className="flex items-center gap-2 overflow-x-auto border-b border-line bg-soft/60 px-3 py-1.5 sm:px-6"
      aria-label="Tiến trình Cổng Kiểm soát Con người"
    >
      {gates.map((g, i) => {
        const isDone = g.status === 'done'
        const isBlocked = g.status === 'blocked'
        const isActive = g.status === 'active'
        return (
          <div key={g.id} className="flex items-center gap-2 shrink-0">
            <div
              className={cn(
                'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[12px] font-medium',
                isDone && 'border-ok/30 bg-ok-soft text-ok',
                isBlocked && 'border-danger/40 bg-danger-soft text-danger font-semibold',
                isActive && 'border-sky/40 bg-sky-soft text-sky-ink font-semibold',
                g.status === 'pending' && 'border-line bg-card text-muted',
              )}
              title={`${g.label} (${g.owner}): ${g.detail}`}
            >
              {isDone ? (
                <CheckCircle2 className="size-3.5 shrink-0" aria-hidden />
              ) : isBlocked ? (
                <Lock className="size-3.5 shrink-0" aria-hidden />
              ) : (
                <Circle className={cn('size-3 shrink-0', isActive && 'fill-current')} aria-hidden />
              )}
              <span>{g.label}</span>
              <span className="hidden md:inline text-[11px] opacity-80">· {g.detail}</span>
            </div>
            {i < gates.length - 1 && <span className="text-muted text-[11px]" aria-hidden>→</span>}
          </div>
        )
      })}
    </div>
  )
}
