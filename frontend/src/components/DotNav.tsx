import { useEffect, useState } from 'react'

export const scenes = [
  { id: 'dau', label: 'Đầu trang' },
  { id: 'quy-trinh', label: 'Quy trình' },
  { id: 'bac-si', label: 'Bác sĩ' },
  { id: 'dieu-duong', label: 'Điều dưỡng' },
  { id: 'phoi-hop', label: 'Phối hợp' },
  { id: 'demo', label: 'Demo' },
]

export function DotNav() {
  const [active, setActive] = useState(scenes[0].id)
  useEffect(() => {
    const els = scenes.map((s) => document.getElementById(s.id)).filter((e): e is HTMLElement => !!e)
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) if (e.isIntersecting) setActive(e.target.id)
      },
      { rootMargin: '-45% 0px -45% 0px' },
    )
    els.forEach((e) => io.observe(e))
    return () => io.disconnect()
  }, [])

  return (
    <nav aria-label="Các phần" className="fixed right-4 top-1/2 z-30 hidden -translate-y-1/2 lg:block">
      <ul className="space-y-1">
        {scenes.map((s) => {
          const on = s.id === active
          return (
            <li key={s.id}>
              <a
                href={`#${s.id}`}
                aria-label={s.label}
                aria-current={on ? 'location' : undefined}
                className="group flex items-center justify-end gap-2 py-1.5"
              >
                <span className="rounded bg-ink px-1.5 py-0.5 text-[12px] font-medium text-surface opacity-0 transition-opacity duration-150 group-hover:opacity-100 group-focus-visible:opacity-100">
                  {s.label}
                </span>
                <span
                  className={`block rounded-full border border-ink transition-all duration-150 ${on ? 'size-3 bg-ink' : 'size-2 bg-transparent'}`}
                />
              </a>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}
