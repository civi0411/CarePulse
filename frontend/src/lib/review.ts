import { orderLines } from '../mock/orders'
import type { RoleId } from '../types'

export type Conf = 'pending' | 'confirmed'
export type NoteKind = 'comment' | 'edit' | 'reset'

export interface Note {
  id: number
  lineId: string
  role: RoleId
  kind: NoteKind
  text: string
  time: string
  /** Phiên bản của góp ý (chỉ với kind = comment) */
  version: number
}

export interface LineState {
  origin: 'ai' | 'edited'
  detail: string
  conf: Record<RoleId, Conf>
}

export interface ReviewState {
  lines: Record<string, LineState>
  notes: Note[]
  clock: number
  nextId: number
}

export type ReviewAction =
  | { type: 'confirm'; lineId: string; role: RoleId }
  | { type: 'comment'; lineId: string; role: 'nurse'; text: string }
  | { type: 'edit'; lineId: string; detail: string; reason: string }
  | { type: 'confirmAll'; role: RoleId }
  | { type: 'finalizeDemo' }
  | { type: 'reset' }

export const ROLE_ORDER: RoleId[] = ['doctor', 'nurse']

const pendingConf = (): Record<RoleId, Conf> => ({
  doctor: 'pending',
  nurse: 'pending',
})

export function initialReview(): ReviewState {
  const lines: Record<string, LineState> = {}
  for (const l of orderLines) {
    lines[l.id] = { origin: 'ai', detail: l.detail, conf: pendingConf() }
  }
  return { lines, notes: [], clock: 10, nextId: 1 }
}

export function formatClock(minutes: number): string {
  const h = 8 + Math.floor(minutes / 60)
  const m = minutes % 60
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`
}

function pushNote(state: ReviewState, note: Omit<Note, 'id' | 'time'>): ReviewState {
  const clock = state.clock + 2
  return {
    ...state,
    clock,
    nextId: state.nextId + 1,
    notes: [...state.notes, { ...note, id: state.nextId, time: formatClock(clock) }],
  }
}

export function reviewReducer(state: ReviewState, action: ReviewAction): ReviewState {
  switch (action.type) {
    case 'confirm': {
      const line = state.lines[action.lineId]
      if (!line) return state
      return {
        ...state,
        lines: {
          ...state.lines,
          [action.lineId]: { ...line, conf: { ...line.conf, [action.role]: 'confirmed' } },
        },
      }
    }
    case 'comment': {
      const line = state.lines[action.lineId]
      if (!line) return state
      const version =
        state.notes.filter(
          (n) => n.lineId === action.lineId && n.role === action.role && n.kind === 'comment',
        ).length + 1
      const next: ReviewState = {
        ...state,
        lines: {
          ...state.lines,
          [action.lineId]: { ...line, conf: { ...line.conf, [action.role]: 'confirmed' } },
        },
      }
      return pushNote(next, {
        lineId: action.lineId,
        role: action.role,
        kind: 'comment',
        text: action.text,
        version,
      })
    }
    case 'edit': {
      const line = state.lines[action.lineId]
      if (!line) return state
      const next: ReviewState = {
        ...state,
        lines: {
          ...state.lines,
          [action.lineId]: {
            origin: 'edited',
            detail: action.detail,
            conf: { doctor: 'confirmed', nurse: 'pending' },
          },
        },
      }
      const withEdit = pushNote(next, {
        lineId: action.lineId,
        role: 'doctor',
        kind: 'edit',
        text: `Sửa từ "${line.detail}" sang "${action.detail}". Lý do: ${action.reason || 'không ghi'}.`,
        version: 0,
      })
      return pushNote(withEdit, {
        lineId: action.lineId,
        role: 'doctor',
        kind: 'reset',
        text: 'Xác nhận của điều dưỡng trên dòng này được đặt lại do bác sĩ đã chỉnh sửa.',
        version: 0,
      })
    }
    case 'confirmAll': {
      const lines: Record<string, LineState> = {}
      for (const [id, line] of Object.entries(state.lines)) {
        lines[id] = { ...line, conf: { ...line.conf, [action.role]: 'confirmed' } }
      }
      return { ...state, lines }
    }
    case 'finalizeDemo': {
      const lines: Record<string, LineState> = {}
      for (const [id, line] of Object.entries(state.lines)) {
        lines[id] = {
          ...line,
          conf: { doctor: 'confirmed', nurse: 'confirmed' },
        }
      }
      return { ...state, lines }
    }
    case 'reset':
      return initialReview()
  }
}

export function confirmedCount(state: ReviewState, role: RoleId): number {
  return Object.values(state.lines).filter((l) => l.conf[role] === 'confirmed').length
}

export function isFinal(state: ReviewState): boolean {
  const lines = Object.values(state.lines)
  return (
    lines.length > 0 &&
    lines.every((l) => ROLE_ORDER.every((r) => l.conf[r] === 'confirmed'))
  )
}
