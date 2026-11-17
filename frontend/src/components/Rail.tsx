import { useEffect, useState } from 'react'
import { navItems } from '../lib/nav'

export function Rail() {
  const [active, setActive] = useState(navItems[0].id)

  useEffect(() => {
    const els = navItems
      .map((n) => document.getElementById(n.id))
      .filter((e): e is HTMLElement => e !== null)
    const onScroll = () => {
      const offset = 140
      let current = navItems[0].id
      for (const el of els) {
        if (el.getBoundingClientRect().top - offset <= 0) current = el.id
      }
      setActive(current)
    }
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  return (
    <nav
      aria-label="Mục lục"
      className="sticky top-[49px] z-30 -mx-5 overflow-x-auto border-b border-line bg-ground px-5 lg:top-24 lg:z-auto lg:mx-0 lg:self-start lg:overflow-visible lg:border-b-0 lg:bg-transparent lg:px-0"
    >
      <p className="hidden pb-2 text-[13px] font-semibold text-ink-3 lg:block">Trên trang này</p>
      <ul className="flex gap-1 py-2 lg:flex-col lg:gap-0.5 lg:py-0">
        {navItems.map((n) => {
          const isActive = active === n.id
          return (
            <li key={n.id} className="shrink-0">
              <a
                href={`#${n.id}`}
                aria-current={isActive ? 'location' : undefined}
                className={`block whitespace-nowrap rounded-md px-2.5 py-1.5 text-[14px] lg:whitespace-normal ${
                  isActive
                    ? 'bg-surface font-semibold text-ink ring-1 ring-line-strong'
                    : 'text-ink-2 hover:bg-sunken hover:text-ink'
                }`}
              >
                {n.label}
              </a>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}
