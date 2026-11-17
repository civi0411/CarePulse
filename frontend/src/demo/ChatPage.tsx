import { ArrowRight, Bot, SendHorizontal } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { EvidenceList } from '../components/EvidenceChip'
import { chatQAs, type ChatQA, type VisitTab } from '../mock/chat'
import { MAIN_VISIT, patientByPid, visits } from '../mock/visits'

interface Msg {
  id: number
  from: 'user' | 'ai'
  text: string[]
  sourceIds?: string[]
  action?: { label: string; tab: VisitTab; visitId: string }
}

const FALLBACK = [
  'Bản demo chỉ có câu trả lời mẫu cho các câu hỏi gợi ý bên dưới.',
  'Bản thật sẽ tra hồ sơ của visit và kho tri thức, rồi trả lời kèm nguồn như các câu mẫu.',
]

export function ChatPage({
  visitId,
  onVisitChange,
  final,
  onOpenVisit,
}: {
  visitId: string
  onVisitChange: (id: string) => void
  final: boolean
  onOpenVisit: (id: string, tab: VisitTab) => void
}) {
  const [msgs, setMsgs] = useState<Msg[]>([])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const nextId = useRef(1)
  const logRef = useRef<HTMLDivElement>(null)
  const timer = useRef<number | undefined>(undefined)

  useEffect(() => () => window.clearTimeout(timer.current), [])
  useEffect(() => {
    const el = logRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [msgs, busy])

  const isMain = visitId === MAIN_VISIT
  const suggestions = chatQAs.filter((q) => q.scope !== 'visit' || isMain)

  const answerFor = (qa: ChatQA | undefined): Omit<Msg, 'id' | 'from'> => {
    if (!qa) return { text: FALLBACK }
    // Dữ liệu hồ sơ và trạng thái y lệnh chỉ dùng khi đang gắn visit minh họa
    const base = isMain && qa.answerWithVisit ? qa.answerWithVisit : qa.answer
    const text = isMain && qa.answerBeforeFinal && !final ? qa.answerBeforeFinal : base
    return {
      text,
      sourceIds: qa.sourceIds,
      action: qa.action && isMain ? { ...qa.action, visitId } : undefined,
    }
  }

  const ask = (question: string, qa?: ChatQA) => {
    const q = question.trim()
    if (!q || busy) return
    const lower = q.toLowerCase()
    const match = qa ?? suggestions.find((s) => s.keywords.some((k) => lower.includes(k)))
    setMsgs((m) => [...m, { id: nextId.current++, from: 'user', text: qa?.userText ?? q.split('\n').filter(Boolean) }])
    setText('')
    setBusy(true)
    timer.current = window.setTimeout(() => {
      setMsgs((m) => [...m, { id: nextId.current++, from: 'ai', ...answerFor(match) }])
      setBusy(false)
    }, 500)
  }

  return (
    <div className="mx-auto flex h-[calc(100svh-49px)] max-w-[860px] flex-col px-5 py-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Trợ lý hỏi đáp</h1>
          <p className="text-[14px] text-ink-2">Mỗi câu trả lời đều gắn nguồn. Bấm vào nguồn để xem căn cứ.</p>
          <p className="mt-1 text-[13px] text-ink-3">
            Hội thoại không được lưu. Không nhập tên, mã người bệnh, mã visit, tuổi hay thông tin có thể suy ra người bệnh.
          </p>
        </div>
        <label className="text-[14px]">
          <span className="mr-2 text-ink-3">Đang hỏi về</span>
          <select
            value={visitId}
            onChange={(e) => onVisitChange(e.target.value)}
            className="rounded-md border border-line-strong bg-surface px-2.5 py-1.5 font-medium"
          >
            <option value="">Kiến thức chung (không gắn visit)</option>
            {visits.map((v) => (
              <option key={v.id} value={v.id}>
                {v.id} · {patientByPid(v.pid)?.name}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div
        ref={logRef}
        role="log"
        aria-live="polite"
        aria-label="Hội thoại"
        className="mt-4 min-h-0 flex-1 space-y-4 overflow-y-auto rounded-lg border border-line bg-surface p-4"
      >
        {msgs.length === 0 && (
          <div className="text-ink-2">
            <p className="font-medium text-ink">Bạn muốn hỏi gì?</p>
            <p className="mt-1 text-[15px]">
              {isMain
                ? 'Đang gắn visit V2611-0042. Chọn một câu gợi ý bên dưới hoặc tự gõ câu hỏi.'
                : visitId
                  ? 'Bản demo chỉ có câu trả lời mẫu theo visit cho V2611-0042. Với visit này bạn hỏi được kiến thức chung.'
                  : 'Chọn một visit ở trên để hỏi về người bệnh, hoặc hỏi kiến thức chung.'}
            </p>
          </div>
        )}
        {msgs.map((m) =>
          m.from === 'user' ? (
            <div key={m.id} className="fade-in flex justify-end">
              <div className="max-w-[80%] space-y-1 rounded-lg bg-ink px-3.5 py-2 text-surface">
                {m.text.map((t, i) => (
                  <p key={i}>{t}</p>
                ))}
              </div>
            </div>
          ) : (
            <div key={m.id} className="fade-in flex gap-3">
              <span className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-md bg-ai-bg text-ai">
                <Bot size={17} aria-label="Trợ lý AI" />
              </span>
              <div className="min-w-0 max-w-[85%] space-y-2">
                {m.text.map((t) => (
                  <p key={t}>{t}</p>
                ))}
                {m.sourceIds && (
                  <div>
                    <p className="mb-1 text-[13px] text-ink-3">Nguồn</p>
                    <EvidenceList ids={m.sourceIds} />
                  </div>
                )}
                {m.action && (
                  <button
                    type="button"
                    onClick={() => onOpenVisit(m.action!.visitId, m.action!.tab)}
                    className="inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface px-3 py-1.5 text-[14px] font-medium hover:border-ink"
                  >
                    {m.action.label}
                    <ArrowRight size={15} aria-hidden />
                  </button>
                )}
              </div>
            </div>
          ),
        )}
        {busy && <p className="pl-11 text-[14px] text-ink-3">Đang tra nguồn…</p>}
      </div>

      <ul className="mt-3 flex flex-wrap gap-1.5" aria-label="Câu hỏi gợi ý">
        {suggestions.map((s) => (
          <li key={s.id}>
            <button
              type="button"
              disabled={busy}
              onClick={() => ask(s.q, s)}
              className="rounded-full border border-line-strong bg-surface px-3 py-1 text-[14px] hover:border-ink disabled:opacity-50"
            >
              {s.q}
            </button>
          </li>
        ))}
      </ul>

      <form
        className="mt-3 flex flex-wrap items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          ask(text)
        }}
      >
        <label htmlFor="chat-input" className="sr-only">
          Câu hỏi
        </label>
        <textarea
          id="chat-input"
          rows={text.includes('\n') ? 6 : 1}
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            // Enter gửi, Shift+Enter xuống dòng; bỏ qua khi đang gõ dấu tiếng Việt (IME)
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault()
              ask(text)
            }
          }}
          placeholder="Gõ câu hỏi, hoặc dán y lệnh rồi hỏi…"
          className="min-w-0 flex-1 basis-60 resize-none rounded-md border border-line-strong bg-surface px-3 py-2"
        />
        <button
          type="submit"
          disabled={busy || !text.trim()}
          className="inline-flex items-center gap-1.5 rounded-md border border-ink bg-ink px-4 py-2 font-medium text-surface hover:bg-ink-2 disabled:opacity-50"
        >
          <SendHorizontal size={16} aria-hidden />
          Gửi
        </button>
      </form>
    </div>
  )
}
