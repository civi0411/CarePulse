import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react'

export function Reveal({
  children,
  delay = 0,
  className = '',
}: {
  children: ReactNode
  delay?: number
  className?: string
}) {
  const ref = useRef<HTMLDivElement>(null)
  const [seen, setSeen] = useState(false)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    const io = new IntersectionObserver(
      ([e]) => {
        if (e.isIntersecting) {
          setSeen(true)
          io.disconnect()
        }
      },
      { rootMargin: '0px 0px -10% 0px' },
    )
    io.observe(el)
    return () => io.disconnect()
  }, [])

  return (
    <div
      ref={ref}
      className={`reveal ${seen ? 'in' : ''} ${className}`}
      style={{ '--delay': `${delay}ms` } as CSSProperties}
    >
      {children}
    </div>
  )
}

/** Lớp parallax: d dương trôi chậm hơn nội dung (xa), d âm trôi nhanh hơn (gần). */
export function Layer({
  d,
  className = '',
  children,
}: {
  d: number
  className?: string
  children?: ReactNode
}) {
  return (
    <div className={`layer ${className}`} data-d={d} style={{ '--d': `${d}px` } as CSSProperties} aria-hidden={children ? undefined : true}>
      {children}
    </div>
  )
}
