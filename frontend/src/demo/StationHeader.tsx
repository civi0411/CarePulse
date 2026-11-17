import {
  FolderOpen,
  LogOut,
  MessageSquare,
  Stethoscope,
  Tablet,
} from 'lucide-react'

interface StationHeaderProps {
  currentStation: 'doctor' | 'nurse'
  onSwitchStation: (st: 'doctor' | 'nurse') => void
  pendingNurseRequestsCount: number
  patientName: string
  visitId: string
  pid: string
  ward: string
  onOpenChat: () => void
  onOpenRecords: () => void
  onExit?: () => void
}

export function StationHeader({
  currentStation,
  onSwitchStation,
  pendingNurseRequestsCount,
  patientName,
  visitId,
  pid,
  ward,
  onOpenChat,
  onOpenRecords,
  onExit,
}: StationHeaderProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-line bg-surface/95 backdrop-blur px-4 py-2.5 sm:px-6">
      <div className="mx-auto flex max-w-[1400px] flex-wrap items-center justify-between gap-3">
        {/* Left: Product & Patient Quick Context */}
        <div className="flex items-center gap-2.5">
          <div className="flex size-7 items-center justify-center rounded bg-ink text-surface font-mono font-bold text-sm">
            CP
          </div>
          <div>
            <div className="flex items-center gap-1.5 text-xs text-ink-3">
              <span className="font-semibold text-ink">CarePulse Clinical OS</span>
              <span>·</span>
              <span>{ward}</span>
            </div>
            <div className="flex items-center gap-1.5 text-[14px]">
              <span className="font-bold text-ink">{patientName}</span>
              <span className="font-mono text-xs text-ink-3">({visitId} · PID {pid})</span>
            </div>
          </div>
        </div>

        {/* Center: SPECIALIZED WORKSTATION SWITCHER */}
        <div
          role="radiogroup"
          aria-label="Chọn trạm làm việc chuyên biệt"
          className="inline-flex rounded-lg border border-line-strong bg-sunken/70 p-1"
        >
          <button
            type="button"
            role="radio"
            aria-checked={currentStation === 'doctor'}
            onClick={() => onSwitchStation('doctor')}
            className={`relative inline-flex items-center gap-2 rounded-md px-4 py-1.5 text-[14px] font-semibold transition-all ${
              currentStation === 'doctor'
                ? 'bg-ink text-surface shadow-sm'
                : 'text-ink-2 hover:bg-surface hover:text-ink'
            }`}
          >
            <Stethoscope size={16} />
            <span>Trạm Bác Sĩ Điều Trị</span>
            {pendingNurseRequestsCount > 0 && (
              <span className="inline-flex items-center justify-center rounded-full bg-danger px-1.5 py-0.2 font-mono text-[10px] font-bold text-surface animate-bounce">
                {pendingNurseRequestsCount}
              </span>
            )}
          </button>

          <button
            type="button"
            role="radio"
            aria-checked={currentStation === 'nurse'}
            onClick={() => onSwitchStation('nurse')}
            className={`relative inline-flex items-center gap-2 rounded-md px-4 py-1.5 text-[14px] font-semibold transition-all ${
              currentStation === 'nurse'
                ? 'bg-ink text-surface shadow-sm'
                : 'text-ink-2 hover:bg-surface hover:text-ink'
            }`}
          >
            <Tablet size={16} />
            <span>Máy Tính Bảng Điều Dưỡng</span>
          </button>
        </div>

        {/* Right: Quick Tools */}
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onOpenChat}
            className="inline-flex items-center gap-1.5 rounded-md border border-line bg-surface px-3 py-1.5 text-[13px] font-medium text-ink hover:border-ink"
          >
            <MessageSquare size={14} />
            <span className="hidden sm:inline">Trợ lý AI Hỏi Đáp</span>
          </button>

          <button
            type="button"
            onClick={onOpenRecords}
            className="inline-flex items-center gap-1.5 rounded-md border border-line bg-surface px-3 py-1.5 text-[13px] font-medium text-ink hover:border-ink"
          >
            <FolderOpen size={14} />
            <span className="hidden sm:inline">Hồ sơ bệnh án</span>
          </button>

          {onExit && (
            <button
              type="button"
              onClick={onExit}
              className="inline-flex items-center gap-1 rounded-md border border-line bg-sunken px-2.5 py-1.5 text-[13px] text-ink-3 hover:text-ink hover:border-ink"
              title="Quay lại trang giới thiệu"
            >
              <LogOut size={13} />
              <span className="hidden md:inline">Giới thiệu</span>
            </button>
          )}
        </div>
      </div>
    </header>
  )
}
