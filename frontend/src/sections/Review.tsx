import { CheckCheck, History, Pencil, RotateCcw, Send } from 'lucide-react'
import { useState, type Dispatch } from 'react'
import { EvidenceList } from '../components/EvidenceChip'
import { Section } from '../components/Section'
import { StatusLabel, type StatusKind } from '../components/StatusLabel'
import {
  ROLE_ORDER,
  confirmedCount,
  isFinal,
  type LineState,
  type Note,
  type ReviewAction,
  type ReviewState,
} from '../lib/review'
import { orderLines } from '../mock/orders'
import { roleLabel } from '../mock/roles'
import type { OrderLine, RoleId, Severity } from '../types'

const sevKind: Record<Severity, StatusKind> = { danger: 'danger', watch: 'watch', info: 'info' }

const btn =
  'inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface px-3 py-1.5 text-[14px] font-medium text-ink hover:border-ink disabled:opacity-50 disabled:hover:border-line-strong'
const btnPrimary =
  'inline-flex items-center gap-1.5 rounded-md border border-ink bg-ink px-3 py-1.5 text-[14px] font-medium text-surface hover:bg-ink-2 disabled:opacity-50'

function NoteItem({ n }: { n: Note }) {
  const kind =
    n.kind === 'comment' ? `Góp ý, phiên bản ${n.version}` : n.kind === 'edit' ? 'Sửa dòng' : 'Đặt lại xác nhận'
  return (
    <li className="border-l border-line-strong pl-3 text-[14px]">
      <p className="text-ink-3">
        <span className="tnum">{n.time}</span> · {roleLabel[n.role]} · {kind}
      </p>
      <p className="mt-0.5 text-ink">{n.text}</p>
    </li>
  )
}

function LineCard({
  line,
  state,
  notes,
  role,
  dispatch,
}: {
  line: OrderLine
  state: LineState
  notes: Note[]
  role: RoleId
  dispatch: Dispatch<ReviewAction>
}) {
  const [mode, setMode] = useState<'view' | 'edit' | 'comment'>('view')
  const [draft, setDraft] = useState('')
  const [reason, setReason] = useState('')
  const [showHistory, setShowHistory] = useState(false)

  const mine = state.conf[role]
  const sorted = notes
  const nDoc = role === 'doctor'

  const startEdit = () => {
    setDraft(state.detail)
    setReason('')
    setMode('edit')
  }

  return (
    <li className="rounded-lg border border-line bg-surface">
      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-line px-4 py-3">
        <div className="min-w-0">
          <p className="text-[13px] text-ink-3">
            <span className="tnum">{line.id}</span> · {line.category}
          </p>
          <h4 className="text-base font-semibold leading-snug">{line.title}</h4>
          <p className="mt-0.5 text-ink-2">{state.detail}</p>
        </div>
        <StatusLabel kind={state.origin === 'ai' ? 'ai' : 'edited'} label={state.origin === 'ai' ? undefined : 'Bác sĩ đã sửa'} />
      </div>

      <div className="space-y-3 px-4 py-3 text-[15px]">
        <p>
          <span className="text-ink-3">Lý do: </span>
          {line.reason}
        </p>
        <p className="text-ink-2">
          <span className="text-ink-3">AI đã đọc: </span>
          {line.inputs.join(', ')}
        </p>
        {role === 'nurse' && (
          <p>
            <span className="text-ink-3">AI soát về thực hiện: </span>
            {line.nurseNote}
          </p>
        )}
        {line.warnings.map((w) => (
          <div key={w.id} className="rounded-md border border-line bg-sunken p-3">
            <StatusLabel kind={sevKind[w.severity]} />
            <p className="mt-1.5">{w.text}</p>
            <p className="mt-0.5 text-ink-2">Gợi ý: {w.suggestion}</p>
            <div className="mt-2">
              <EvidenceList ids={w.sourceIds} />
            </div>
          </div>
        ))}
        <div>
          <p className="mb-1.5 text-[13px] text-ink-3">Nguồn căn cứ</p>
          <EvidenceList ids={line.sourceIds} />
        </div>

        <ul className="flex flex-wrap gap-1.5" aria-label="Trạng thái xác nhận">
          {ROLE_ORDER.map((r) => (
            <li key={r}>
              <StatusLabel
                kind={state.conf[r] === 'confirmed' ? 'confirmed' : 'pending'}
                label={`${roleLabel[r]}: ${state.conf[r] === 'confirmed' ? 'đã xác nhận' : 'chờ'}`}
              />
            </li>
          ))}
        </ul>

        {mode === 'edit' && (
          <form
            className="fade-in space-y-2 rounded-md border border-line-strong p-3"
            onSubmit={(e) => {
              e.preventDefault()
              if (!draft.trim()) return
              dispatch({ type: 'edit', lineId: line.id, detail: draft.trim(), reason: reason.trim() })
              setMode('view')
            }}
          >
            <label className="block text-sm font-medium" htmlFor={`d-${line.id}`}>Nội dung dòng y lệnh</label>
            <textarea
              id={`d-${line.id}`}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              rows={2}
              className="w-full rounded-md border border-line-strong bg-surface px-2.5 py-1.5"
            />
            <label className="block text-sm font-medium" htmlFor={`r-${line.id}`}>Lý do sửa</label>
            <input
              id={`r-${line.id}`}
              type="text"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              className="w-full rounded-md border border-line-strong bg-surface px-2.5 py-1.5"
            />
            <p className="text-[13px] text-ink-3">
              Lưu sửa sẽ đặt lại xác nhận của dược sĩ và điều dưỡng trên dòng này.
            </p>
            <div className="flex gap-2">
              <button type="submit" className={btnPrimary}>Lưu sửa và xác nhận</button>
              <button type="button" className={btn} onClick={() => setMode('view')}>Hủy</button>
            </div>
          </form>
        )}

        {mode === 'comment' && (
          <form
            className="fade-in space-y-2 rounded-md border border-line-strong p-3"
            onSubmit={(e) => {
              e.preventDefault()
              if (!draft.trim() || role === 'doctor') return
              dispatch({ type: 'comment', lineId: line.id, role, text: draft.trim() })
              setMode('view')
            }}
          >
            <label className="block text-sm font-medium" htmlFor={`c-${line.id}`}>Góp ý của {roleLabel[role].toLowerCase()}</label>
            <textarea
              id={`c-${line.id}`}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              rows={2}
              className="w-full rounded-md border border-line-strong bg-surface px-2.5 py-1.5"
            />
            <p className="text-[13px] text-ink-3">
              Gửi góp ý sẽ lưu một phiên bản mới và xác nhận dòng này. Bạn điều chỉnh được nhiều lần.
            </p>
            <div className="flex gap-2">
              <button type="submit" className={btnPrimary}>Gửi góp ý và xác nhận</button>
              <button type="button" className={btn} onClick={() => setMode('view')}>Hủy</button>
            </div>
          </form>
        )}

        {mode === 'view' && (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              className={btnPrimary}
              disabled={mine === 'confirmed'}
              onClick={() => dispatch({ type: 'confirm', lineId: line.id, role })}
            >
              <CheckCheck size={16} aria-hidden />
              {mine === 'confirmed' ? 'Bạn đã xác nhận' : 'Xác nhận dòng này'}
            </button>
            {nDoc ? (
              <button type="button" className={btn} onClick={startEdit}>
                <Pencil size={15} aria-hidden />
                Sửa dòng
              </button>
            ) : (
              <button
                type="button"
                className={btn}
                onClick={() => {
                  setDraft('')
                  setMode('comment')
                }}
              >
                <Send size={15} aria-hidden />
                Góp ý
              </button>
            )}
          </div>
        )}

        {sorted.length > 0 && (
          <div>
            <button
              type="button"
              className="inline-flex items-center gap-1.5 text-[14px] font-medium text-ink underline underline-offset-2"
              aria-expanded={showHistory}
              onClick={() => setShowHistory((v) => !v)}
            >
              <History size={15} aria-hidden />
              Lịch sử góp ý ({sorted.length})
            </button>
            {showHistory && (
              <ul className="fade-in mt-2 space-y-2">
                {sorted.map((n) => (
                  <NoteItem key={n.id} n={n} />
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </li>
  )
}

export function Review({ state, dispatch }: { state: ReviewState; dispatch: Dispatch<ReviewAction> }) {
  const [role, setRole] = useState<RoleId>('doctor')
  const total = orderLines.length
  const final = isFinal(state)

  return (
    <Section
      id="duyet-y-lenh"
      title="Duyệt y lệnh"
      lead="Thử vai từng người trên bản nháp của ca minh họa. Mọi thao tác chỉ nằm trong trang này."
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="radiogroup" aria-label="Bạn đang xem với vai" className="inline-flex rounded-lg border border-line-strong bg-surface p-0.5">
          {ROLE_ORDER.map((r) => (
            <button
              key={r}
              type="button"
              role="radio"
              aria-checked={role === r}
              onClick={() => setRole(r)}
              className={`rounded-md px-4 py-1.5 text-[15px] font-medium ${role === r ? 'bg-ink text-surface' : 'text-ink-2 hover:bg-sunken'}`}
            >
              {roleLabel[r]}
            </button>
          ))}
        </div>
        <div className="flex gap-2">
          <button type="button" className={btn} onClick={() => dispatch({ type: 'confirmAll', role })}>
            <CheckCheck size={15} aria-hidden />
            Xác nhận tất cả với vai này
          </button>
          <button type="button" className={btn} onClick={() => dispatch({ type: 'reset' })}>
            <RotateCcw size={15} aria-hidden />
            Làm lại
          </button>
        </div>
      </div>

      <div className="mt-4 rounded-lg border border-line bg-surface px-4 py-3" aria-live="polite">
        <ul className="flex flex-wrap items-center gap-x-6 gap-y-1 text-[15px]">
          {ROLE_ORDER.map((r) => (
            <li key={r}>
              {roleLabel[r]}: <span className="tnum font-semibold">{confirmedCount(state, r)}/{total}</span> dòng
            </li>
          ))}
          <li className="ml-auto">
            {final ? (
              <StatusLabel kind="confirmed" label="Y lệnh đã chính thức" />
            ) : (
              <StatusLabel kind="pending" label="Y lệnh chưa chốt" />
            )}
          </li>
        </ul>
      </div>

      <ol className="mt-4 space-y-4">
        {orderLines.map((l) => (
          <LineCard
            key={l.id}
            line={l}
            state={state.lines[l.id]}
            notes={state.notes.filter((n) => n.lineId === l.id)}
            role={role}
            dispatch={dispatch}
          />
        ))}
      </ol>
    </Section>
  )
}
