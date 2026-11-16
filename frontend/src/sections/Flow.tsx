import { Bot, Database, Users } from 'lucide-react'
import type { ComponentType } from 'react'
import { Section } from '../components/Section'
import { flowStages } from '../mock/flow'
import type { FlowStage } from '../types'

const actorMeta: Record<
  FlowStage['actor'],
  { label: string; Icon: ComponentType<{ size?: number; strokeWidth?: number; 'aria-hidden'?: boolean }>; cls: string }
> = {
  data: { label: 'Dữ liệu', Icon: Database, cls: 'bg-note-bg text-note' },
  ai: { label: 'AI làm', Icon: Bot, cls: 'bg-ai-bg text-ai' },
  human: { label: 'Con người làm', Icon: Users, cls: 'bg-ok-bg text-ok' },
}

const phases: { title: string; ids: number[] }[] = [
  { title: 'Giai đoạn 1. Chốt y lệnh', ids: [1, 2, 3, 4] },
  { title: 'Giai đoạn 2. Lập kế hoạch điều dưỡng', ids: [5, 6, 7, 8] },
]

export function Flow() {
  return (
    <Section
      id="luong-hoat-dong"
      title="Luồng hoạt động"
      lead="Hai giai đoạn nối tiếp. Giai đoạn 2 chỉ bắt đầu khi giai đoạn 1 xong."
    >
      <div className="space-y-8">
        {phases.map((phase) => (
          <div key={phase.title}>
            <h3 className="text-base font-semibold">{phase.title}</h3>
            <ol className="mt-3 divide-y divide-line rounded-lg border border-line bg-surface">
              {flowStages
                .filter((s) => phase.ids.includes(s.id))
                .map((s) => {
                  const { label, Icon, cls } = actorMeta[s.actor]
                  return (
                    <li key={s.id} className="grid gap-3 p-4 md:grid-cols-[13rem_1fr] md:gap-6">
                      <div>
                        <p className="font-semibold leading-snug">
                          <span className="tnum mr-1.5 text-ink-3">{s.id}.</span>
                          {s.label}
                        </p>
                        <span
                          className={`mt-1.5 inline-flex items-center gap-1 rounded-md border border-current/25 px-1.5 py-0.5 text-[13px] font-medium ${cls}`}
                        >
                          <Icon size={14} strokeWidth={2} aria-hidden />
                          {label}
                        </span>
                      </div>
                      <dl className="grid gap-x-6 gap-y-2 text-[15px] sm:grid-cols-[7.5rem_1fr]">
                        <dt className="text-ink-3">Đầu vào</dt>
                        <dd>{s.input}</dd>
                        <dt className="text-ink-3">Việc xảy ra</dt>
                        <dd>{s.happens}</dd>
                        <dt className="text-ink-3">Ai quyết định</dt>
                        <dd>{s.decidedBy}</dd>
                        <dt className="text-ink-3">Căn cứ</dt>
                        <dd>{s.basis}</dd>
                      </dl>
                    </li>
                  )
                })}
            </ol>
          </div>
        ))}
      </div>
    </Section>
  )
}
