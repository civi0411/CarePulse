import { Info, Stethoscope, Wind } from 'lucide-react'
import { Link } from 'react-router-dom'

export function Header({
  motion,
  onToggleMotion,
}: {
  motion: 'on' | 'off'
  onToggleMotion: () => void
}) {
  return (
    <header className="sticky top-0 z-40 border-b border-line bg-surface/95 backdrop-blur">
      <div className="mx-auto flex max-w-[1280px] items-center justify-between gap-3 px-5 py-2.5">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-md bg-ink text-surface font-mono font-bold text-[12px]">
            CP
          </div>
          <span className="truncate text-[15px] font-semibold">CarePulse — Hệ điều hành Bệnh viện & Trợ lý Lâm sàng</span>
        </div>
        <div className="flex items-center gap-2">
          <span className="hidden items-center gap-1.5 whitespace-nowrap rounded-md border border-line-strong bg-sunken px-2 py-1 text-[13px] font-medium sm:inline-flex">
            <Info size={14} strokeWidth={2} aria-hidden />
            Quy chuẩn BYT 2026
          </span>
          <button
            type="button"
            onClick={onToggleMotion}
            aria-pressed={motion === 'on'}
            className="inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface px-2.5 py-1.5 text-[14px] font-medium hover:border-ink"
          >
            <Wind size={14} aria-hidden />
            Chuyển động: {motion === 'on' ? 'bật' : 'tắt'}
          </button>
          <Link
            to="/app/worklist"
            className="inline-flex items-center gap-1.5 rounded-md border border-ink bg-ink px-3 py-1.5 text-[14px] font-semibold text-surface hover:bg-ink-2 shadow-xs transition-colors"
          >
            <Stethoscope size={15} aria-hidden />
            <span>Vào ứng dụng Hospital OS</span>
          </Link>
        </div>
      </div>
    </header>
  )
}
