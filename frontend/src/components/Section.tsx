import type { ReactNode } from 'react'

interface Props {
  id: string
  title: string
  lead?: string
  children: ReactNode
}

export function Section({ id, title, lead, children }: Props) {
  return (
    <section id={id} aria-labelledby={`${id}-h`} className="border-t border-line pt-10 mt-14 first:mt-0 first:border-t-0 first:pt-0">
      <h2 id={`${id}-h`} className="text-[1.5rem] font-semibold leading-tight tracking-[-0.01em] text-balance">
        {title}
      </h2>
      {lead && <p className="mt-2 max-w-[68ch] text-ink-2">{lead}</p>}
      <div className="mt-6">{children}</div>
    </section>
  )
}
