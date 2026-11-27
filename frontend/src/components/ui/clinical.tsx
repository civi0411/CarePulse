import { ChevronDown, X } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { cn } from '../../lib/utils'

export type StatusTone = 'ok' | 'warn' | 'danger' | 'info' | 'neutral'

const TONE_CLASS: Record<StatusTone, string> = {
  ok: 'border-ok/30 bg-ok-soft text-ok',
  warn: 'border-warn/35 bg-warn-soft text-warn',
  danger: 'border-danger/35 bg-danger-soft text-danger',
  info: 'border-sky/30 bg-sky-soft text-sky-ink',
  neutral: 'border-line bg-soft text-ink-2',
}

/** Huy hiệu trạng thái thống nhất (luôn giữ tương phản AA & tabular-nums). */
export function StatusBadge({
  tone = 'neutral',
  children,
  className,
}: {
  tone?: StatusTone
  children: ReactNode
  className?: string
}) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11.5px] font-semibold tabular-nums whitespace-nowrap',
        TONE_CLASS[tone],
        className,
      )}
    >
      {children}
    </span>
  )
}

/** Ngăn trượt trái/phải có điều khiển Escape & backdrop click (dùng cho Trợ lý AI và Đổi ca nhanh). */
export function SlideDrawer({
  open,
  onClose,
  side = 'right',
  title,
  headerExtra,
  widthClass = 'w-full sm:w-[420px]',
  children,
}: {
  open: boolean
  onClose: () => void
  side?: 'left' | 'right'
  title: ReactNode
  headerExtra?: ReactNode
  widthClass?: string
  children: ReactNode
}) {
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [open, onClose])

  if (!open) return null

  return (
    <div className="fixed inset-0 z-40 flex" role="dialog" aria-modal="true" aria-label={typeof title === 'string' ? title : 'Ngăn mở rộng'}>
      <div className="fixed inset-0 bg-ink/25 backdrop-blur-[1px]" onClick={onClose} aria-hidden />
      <aside
        className={cn(
          'relative z-10 flex h-full flex-col bg-card shadow-2xl border-line',
          side === 'right' ? 'ml-auto border-l' : 'mr-auto border-r',
          widthClass,
        )}
      >
        <div className="flex items-center justify-between gap-2 border-b border-line bg-paper px-4 py-2.5 shrink-0">
          <div className="flex items-center gap-2 min-w-0 font-semibold text-[13.5px] text-ink">{title}</div>
          <div className="flex items-center gap-1.5 shrink-0">
            {headerExtra}
            <button
              type="button"
              onClick={onClose}
              className="ghost !p-1.5 text-muted hover:text-ink"
              aria-label="Đóng"
            >
              <X className="size-4" />
            </button>
          </div>
        </div>
        <div className="min-h-0 flex-1 flex flex-col overflow-hidden">{children}</div>
      </aside>
    </div>
  )
}

/** Khối đóng/mở gọn (Progressive Disclosure: mặc định thu gọn phần thứ yếu). */
export function CollapsiblePanel({
  title,
  subtitle,
  badge,
  defaultOpen = false,
  className,
  children,
}: {
  title: ReactNode
  subtitle?: ReactNode
  badge?: ReactNode
  defaultOpen?: boolean
  className?: string
  children: ReactNode
}) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <section className={cn('rounded-xl border border-line bg-card overflow-hidden', className)}>
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between gap-2 px-4 py-3 text-left cursor-pointer hover:bg-soft/60 transition-colors"
      >
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[14px] font-semibold text-ink">{title}</span>
            {badge}
          </div>
          {subtitle && <p className="m-0 mt-0.5 text-[12px] text-muted">{subtitle}</p>}
        </div>
        <ChevronDown className={cn('size-4 text-muted shrink-0 transition-transform duration-150', open && 'rotate-180')} aria-hidden />
      </button>
      {open && <div className="border-t border-line p-4">{children}</div>}
    </section>
  )
}

