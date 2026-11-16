import { Info, Play, Wind } from 'lucide-react'

export function Header({
  onDemo,
  motion,
  onToggleMotion,
  inDemo,
}: {
  onDemo: () => void
  motion: 'on' | 'off'
  onToggleMotion: () => void
  inDemo: boolean
}) {
  return (
    <header className="sticky top-0 z-40 border-b border-line bg-surface/95 backdrop-blur">
      <div className="mx-auto flex max-w-[1280px] items-center justify-between gap-3 px-5 py-2.5">
        <span className="truncate text-[15px] font-semibold">Trợ lý y lệnh &amp; kế hoạch điều dưỡng</span>
        <div className="flex items-center gap-2">
          <span className="hidden items-center gap-1.5 whitespace-nowrap rounded-md border border-line-strong bg-sunken px-2 py-1 text-[13px] font-medium sm:inline-flex">
            <Info size={14} strokeWidth={2} aria-hidden />
            Dữ liệu minh họa
          </span>
          {!inDemo && (
          <button
            type="button"
            onClick={onToggleMotion}
            aria-pressed={motion === 'on'}
            className="inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface px-2.5 py-1.5 text-[14px] font-medium hover:border-ink"
          >
            <Wind size={14} aria-hidden />
            Chuyển động: {motion === 'on' ? 'bật' : 'tắt'}
          </button>
          )}
          {!inDemo && (
            <button
              type="button"
              onClick={onDemo}
              className="inline-flex items-center gap-1.5 rounded-md border border-ink bg-ink px-3 py-1.5 text-[14px] font-medium text-surface hover:bg-ink-2"
            >
              <Play size={14} aria-hidden />
              Xem demo
            </button>
          )}
        </div>
      </div>
    </header>
  )
}
