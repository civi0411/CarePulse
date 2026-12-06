import { Activity } from 'lucide-react'

/** Biểu tượng CarePulse chuẩn y khoa tối giản (thay logo vịt pixel cũ). */
export function Duck({ className = 'w-5 h-5' }: { className?: string }) {
  return (
    <span
      className={`inline-flex items-center justify-center rounded-lg bg-sky-soft text-sky-ink border border-sky/25 ${className}`}
      aria-hidden
    >
      <Activity className="size-4 stroke-[2.25]" />
    </span>
  )
}

export function Pulse({ active = false, className = '' }: { active?: boolean; className?: string }) {
  return <Activity className={`size-4 text-sky ${active ? 'animate-pulse' : 'opacity-60'} ${className}`} aria-hidden />
}
