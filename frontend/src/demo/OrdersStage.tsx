import {
  AlertOctagon,
  Check,
  CheckCheck,
  ChevronRight,
  History,
  Pencil,
  PlusCircle,
  RotateCcw,
  Send,
  Trash2,
} from 'lucide-react'
import { useState, type Dispatch } from 'react'
import { EvidenceChip, EvidenceList } from '../components/EvidenceChip'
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
            <span className="tnum font-mono">{line.id}</span> · {line.category}
          </p>
          <h4 className="text-base font-semibold leading-snug">{line.title}</h4>
          <p className="mt-0.5 text-ink-2">{state.detail}</p>
        </div>
        <StatusLabel
          kind={state.origin === 'ai' ? 'ai' : 'edited'}
          label={state.origin === 'ai' ? undefined : 'Bác sĩ đã sửa'}
        />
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
              if (!draft.trim() || draft.trim() === state.detail) return
              dispatch({ type: 'edit', lineId: line.id, detail: draft.trim(), reason: reason.trim() })
              setMode('view')
            }}
          >
            <label className="block text-sm font-medium" htmlFor={`d-${line.id}`}>
              Nội dung dòng y lệnh
            </label>
            <textarea
              id={`d-${line.id}`}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              rows={2}
              className="w-full rounded-md border border-line-strong bg-surface px-2.5 py-1.5"
            />
            <label className="block text-sm font-medium" htmlFor={`r-${line.id}`}>
              Lý do sửa
            </label>
            <input
              id={`r-${line.id}`}
              type="text"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              className="w-full rounded-md border border-line-strong bg-surface px-2.5 py-1.5"
            />
            <p className="text-[13px] text-ink-3">
              Lưu sửa sẽ đặt lại xác nhận của điều dưỡng trên dòng này.
            </p>
            <div className="flex gap-2">
              <button
                type="submit"
                className={btnPrimary}
                disabled={!draft.trim() || draft.trim() === state.detail}
              >
                Lưu sửa và xác nhận
              </button>
              <button type="button" className={btn} onClick={() => setMode('view')}>
                Hủy
              </button>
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
            <label className="block text-sm font-medium" htmlFor={`c-${line.id}`}>
              Góp ý của {roleLabel[role].toLowerCase()}
            </label>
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
              <button type="submit" className={btnPrimary}>
                Gửi góp ý và xác nhận
              </button>
              <button type="button" className={btn} onClick={() => setMode('view')}>
                Hủy
              </button>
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

export function OrdersStage({
  state,
  dispatch,
  role,
  onNavigateToPlan,
}: {
  state: ReviewState
  dispatch: Dispatch<ReviewAction>
  role: RoleId
  onNavigateToPlan?: () => void
}) {
  const total = orderLines.length
  const final = isFinal(state)
  const [showLevofloxacinSim, setShowLevofloxacinSim] = useState(false)

  return (
    <div className="space-y-4">
      {/* Role Banner & Global Actions */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-[15px] text-ink-2">
          Bạn đang thao tác với vai <span className="font-semibold text-ink">{roleLabel[role]}</span>.
          {role === 'doctor'
            ? ' Bác sĩ có thẩm quyền sửa nội dung, liều dùng và xác nhận.'
            : ' Điều dưỡng rà soát khả năng thực hiện, góp ý và xác nhận.'}
        </p>
        <div className="flex flex-wrap gap-2">
          <button type="button" className={btn} onClick={() => dispatch({ type: 'confirmAll', role })}>
            <CheckCheck size={15} aria-hidden />
            Xác nhận tất cả với vai {roleLabel[role]}
          </button>
          <button type="button" className={btn} onClick={() => dispatch({ type: 'reset' })}>
            <RotateCcw size={15} aria-hidden />
            Làm lại
          </button>
        </div>
      </div>

      {/* GATE_4 Co-Sign Status Header */}
      <div className="rounded-lg border border-line bg-surface px-4 py-3" aria-live="polite">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-x-6 gap-y-1 text-[15px]">
            {ROLE_ORDER.map((r) => (
              <span key={r}>
                {roleLabel[r]}:{' '}
                <span className="tnum font-semibold text-ink">
                  {confirmedCount(state, r)}/{total}
                </span>{' '}
                dòng
              </span>
            ))}
          </div>
          <div>
            {final ? (
              <div className="flex items-center gap-2">
                <StatusLabel kind="confirmed" label="GATE 4 ĐÃ ĐẠT: Y lệnh đã chính thức" />
                {onNavigateToPlan && (
                  <button type="button" onClick={onNavigateToPlan} className={btnPrimary}>
                    Sang Kế hoạch điều dưỡng
                    <ChevronRight size={15} aria-hidden />
                  </button>
                )}
              </div>
            ) : (
              <StatusLabel kind="pending" label="GATE 4: Chờ đủ xác nhận Bác sĩ & Điều dưỡng" />
            )}
          </div>
        </div>
      </div>

      {/* Safety Shield Simulator Trigger */}
      <div className="rounded-lg border border-line bg-surface p-3.5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="text-[12px] font-semibold tracking-wide text-ink-3">
              MÔ PHỎNG PHANH AN TOÀN DƯỢC (SAFETY SHIELD SIMULATOR)
            </span>
            <p className="text-[14px] text-ink-2">
              Thử nghiệm tình huống kê đơn có tương tác thuốc chết người trên nền bệnh nhân này.
            </p>
          </div>
          {!showLevofloxacinSim ? (
            <button
              type="button"
              onClick={() => setShowLevofloxacinSim(true)}
              className="inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-sunken px-3 py-1.5 text-[14px] font-medium text-ink hover:border-ink hover:bg-surface"
            >
              <PlusCircle size={15} aria-hidden />
              + Thử kê thêm Levofloxacin 500mg IV (Fluoroquinolon)
            </button>
          ) : (
            <button
              type="button"
              onClick={() => setShowLevofloxacinSim(false)}
              className="inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface px-3 py-1.5 text-[14px] font-medium text-danger hover:border-danger"
            >
              <Trash2 size={15} aria-hidden />
              Gỡ dòng thử nghiệm Levofloxacin
            </button>
          )}
        </div>
      </div>

      {/* HARD BLOCK Simulator Item (When toggled on) */}
      {showLevofloxacinSim && (
        <div className="fade-in rounded-lg border-2 border-danger bg-danger-bg/20 p-4">
          <div className="flex flex-wrap items-start justify-between gap-2 border-b border-danger/30 pb-3">
            <div>
              <div className="flex items-center gap-2">
                <AlertOctagon size={18} className="text-danger" aria-hidden />
                <span className="font-mono text-xs font-bold text-danger">L-SIM · THUỐC KHÁNG SINH</span>
              </div>
              <h4 className="mt-1 text-base font-bold text-ink">
                Levofloxacin 500mg/100ml x 1 chai TTM 60 phút / 24h
              </h4>
              <p className="text-[13px] text-ink-2">Mục đích thử nghiệm: Đơn trị liệu fluoroquinolon hô hấp thay thế.</p>
            </div>
            <StatusLabel kind="danger" label="CHẶN CỨNG (HARD BLOCK)" />
          </div>

          <div className="mt-3 space-y-3 text-[14px]">
            <div className="rounded-md border border-danger/40 bg-surface p-3.5 text-ink">
              <p className="font-semibold text-danger">
                Quy tắc an toàn bất biến bị vi phạm (Safety Invariant #1):
              </p>
              <ul className="mt-2 list-disc space-y-1 pl-4 text-ink-2">
                <li>
                  <strong className="text-ink">Tương tác thuốc nghiêm trọng (Warfarin + Levofloxacin):</strong>{' '}
                  Fluoroquinolon ức chế enzym gan <span className="font-semibold text-ink">CYP2C9</span>, làm giảm chuyển hóa Warfarin $\rightarrow$ Nồng độ Warfarin tự do tăng vọt $\rightarrow$ Nguy cơ xuất huyết ồ ạt, chảy máu nội tạng hoặc đột quỵ xuất huyết cấp tính.
                </li>
                <li>
                  <strong className="text-ink">Suy giảm chức năng thận (eGFR 48 mL/min):</strong> Liều 500mg/24h thải trừ chủ yếu qua thận, tích lũy độc tính nếu không hiệu chỉnh khoảng cách liều.
                </li>
              </ul>

              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-line pt-2 text-[13px]">
                <span className="text-ink-3">Căn cứ Knowledge Graph &amp; Dược thư quốc gia:</span>
                <div className="flex gap-1.5">
                  <EvidenceChip id="S-UTD-INT" />
                  <EvidenceChip id="S-OH-ALLERGY" />
                  <EvidenceChip id="S-IDSA" />
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <span className="text-[13px] text-danger font-medium">
                Khóa phanh an toàn: AI cấm phê duyệt hoặc ghi đè cảnh báo này (Bất biến 1).
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled
                  className="inline-flex cursor-not-allowed items-center gap-1.5 rounded-md border border-line bg-sunken px-3 py-1.5 text-[14px] font-medium text-ink-3 opacity-60"
                  title="Bị khóa bởi Safety Shield — Không thể phê duyệt"
                >
                  <Check size={15} aria-hidden />
                  Xác nhận dòng này (Bị khóa)
                </button>
                <button
                  type="button"
                  onClick={() => setShowLevofloxacinSim(false)}
                  className="inline-flex items-center gap-1.5 rounded-md border border-ink bg-ink px-3 py-1.5 text-[14px] font-medium text-surface hover:bg-ink-2"
                >
                  Gỡ bỏ &amp; Giữ phác đồ an toàn (Ceftriaxone + Azithromycin)
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Official 5 Order Lines */}
      <ol className="space-y-4">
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
    </div>
  )
}
