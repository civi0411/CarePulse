import {
  Bot,
  Check,
  Clock,
  Info,
  OctagonAlert,
  Pencil,
  TriangleAlert,
  UserPlus,
} from 'lucide-react'
import type { ComponentType } from 'react'

export type StatusKind =
  | 'ai'
  | 'edited'
  | 'added'
  | 'confirmed'
  | 'pending'
  | 'watch'
  | 'danger'
  | 'info'

interface Def {
  label: string
  Icon: ComponentType<{ size?: number; strokeWidth?: number; 'aria-hidden'?: boolean }>
  cls: string
}

const defs: Record<StatusKind, Def> = {
  ai: { label: 'AI đề xuất', Icon: Bot, cls: 'bg-ai-bg text-ai' },
  edited: { label: 'Người đã sửa', Icon: Pencil, cls: 'bg-edited-bg text-edited' },
  added: { label: 'Điều dưỡng thêm', Icon: UserPlus, cls: 'bg-edited-bg text-edited' },
  confirmed: { label: 'Đã xác nhận', Icon: Check, cls: 'bg-ok-bg text-ok' },
  pending: { label: 'Chờ xác nhận', Icon: Clock, cls: 'bg-wait-bg text-wait' },
  watch: { label: 'Cần theo dõi', Icon: TriangleAlert, cls: 'bg-wait-bg text-wait' },
  danger: { label: 'Nguy hiểm', Icon: OctagonAlert, cls: 'bg-danger-bg text-danger' },
  info: { label: 'Thông tin', Icon: Info, cls: 'bg-note-bg text-note' },
}

interface Props {
  kind: StatusKind
  /** Ghi đè chữ mặc định, ví dụ "Bác sĩ: đã xác nhận" */
  label?: string
  className?: string
}

export function StatusLabel({ kind, label, className = '' }: Props) {
  const { label: defaultLabel, Icon, cls } = defs[kind]
  return (
    <span
      className={`inline-flex items-center gap-1 whitespace-nowrap rounded-md border border-current/25 px-1.5 py-0.5 text-[13px] font-medium leading-5 ${cls} ${className}`}
    >
      <Icon size={14} strokeWidth={2} aria-hidden />
      {label ?? defaultLabel}
    </span>
  )
}
