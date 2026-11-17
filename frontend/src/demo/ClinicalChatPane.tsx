import { Bot, HelpCircle, Send, Sparkles, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { EvidenceList } from '../components/EvidenceChip'
import { chatQAs, type ChatQA } from '../mock/chat'

interface ChatMessage {
  id: number
  from: 'user' | 'ai'
  text: string[]
  sourceIds?: string[]
}

const quickQueries = [
  { label: 'Tương tác Azithromycin & Warfarin?', q: 'Azithromycin có tương tác với warfarin không?' },
  { label: 'eGFR 48 có cần chỉnh liều?', q: 'eGFR 48 có cần chỉnh liều thuốc nào không?' },
  { label: 'Vì sao chọn Ceftriaxone + Azithromycin?', q: 'Vì sao AI đề xuất ceftriaxone và azithromycin?' },
  { label: 'Tóm tắt nhanh ca bệnh này', q: 'Tóm tắt visit này' },
]

export function ClinicalChatPane({
  visitId,
  final,
  onClose,
}: {
  visitId: string
  final: boolean
  onClose?: () => void
}) {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 1,
      from: 'ai',
      text: [
        `Chào Bác sĩ. Tôi là AI Co-Pilot hỗ trợ ca bệnh ${visitId}.`,
        'Mọi câu trả lời được đối chiếu trực tiếp từ Hướng dẫn IDSA/ATS, Dược thư Quốc gia và dữ liệu EMR của bệnh nhân.',
      ],
      sourceIds: ['S-IDSA', 'S-UTD-CAP'],
    },
  ])
  const [input, setInput] = useState('')
  const [isTyping, setIsTyping] = useState(false)
  const chatBottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    chatBottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isTyping])

  const handleAsk = (queryText: string) => {
    const q = queryText.trim()
    if (!q || isTyping) return

    const userMsg: ChatMessage = {
      id: Date.now(),
      from: 'user',
      text: [q],
    }
    setMessages((prev) => [...prev, userMsg])
    setInput('')
    setIsTyping(true)

    setTimeout(() => {
      const lower = q.toLowerCase()
      const match: ChatQA | undefined = chatQAs.find(
        (qa) =>
          qa.keywords.some((k) => lower.includes(k)) ||
          qa.q.toLowerCase().includes(lower)
      )

      let answerText: string[]
      let sourceIds: string[] = []

      if (match) {
        if (match.answerBeforeFinal && !final) {
          answerText = match.answerBeforeFinal
        } else if (match.answerWithVisit) {
          answerText = match.answerWithVisit
        } else {
          answerText = match.answer
        }
        sourceIds = match.sourceIds || []
      } else {
        answerText = [
          'Đã tra cứu kho tri thức cho ca bệnh V2611-0042 (Viêm phổi CAP, Warfarin 3mg, eGFR 48, dị ứng Penicillin nhẹ).',
          'Khuyến cáo điều trị: Duy trì theo dõi sát INR sau 48 giờ, ưu tiên phác đồ Ceftriaxone 1g IV + Azithromycin 500mg, tránh dùng Fluoroquinolon do tương tác nghiêm trọng với Warfarin.',
        ]
        sourceIds = ['S-IDSA', 'S-UTD-INT']
      }

      const aiMsg: ChatMessage = {
        id: Date.now() + 1,
        from: 'ai',
        text: answerText,
        sourceIds,
      }
      setMessages((prev) => [...prev, aiMsg])
      setIsTyping(false)
    }, 400)
  }

  return (
    <aside
      aria-label="Trợ lý AI Co-Pilot"
      className="flex flex-col h-[calc(100vh-80px)] rounded-lg border border-line bg-surface shadow-sm overflow-hidden"
    >
      {/* Pane Header */}
      <div className="flex items-center justify-between border-b border-line px-3.5 py-2.5 bg-sunken/40">
        <div className="flex items-center gap-2">
          <div className="flex size-6 items-center justify-center rounded bg-ink text-surface">
            <Sparkles size={13} />
          </div>
          <div>
            <h3 className="text-[13px] font-bold text-ink leading-tight">AI Co-Pilot Lâm Sàng</h3>
            <p className="text-[11px] text-ink-3">Đối chiếu tri thức · 100% có nguồn</p>
          </div>
        </div>

        {onClose && (
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-ink-3 hover:bg-surface hover:text-ink"
            title="Thu gọn khung chat"
          >
            <X size={15} />
          </button>
        )}
      </div>

      {/* Suggested Quick Questions */}
      <div className="border-b border-line/70 px-3 py-2 bg-surface">
        <p className="text-[11px] font-semibold text-ink-3 uppercase tracking-wider mb-1.5 flex items-center gap-1">
          <HelpCircle size={11} /> Câu hỏi gợi ý theo ca bệnh:
        </p>
        <div className="flex flex-wrap gap-1">
          {quickQueries.map((item, idx) => (
            <button
              key={idx}
              type="button"
              onClick={() => handleAsk(item.q)}
              className="rounded border border-line bg-sunken px-2 py-1 text-left text-[11px] font-medium text-ink-2 hover:border-ink hover:text-ink hover:bg-surface transition-colors"
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {/* Chat Messages Stream */}
      <div className="flex-1 overflow-y-auto p-3 space-y-3 text-[13px]">
        {messages.map((m) => (
          <div
            key={m.id}
            className={`flex flex-col ${m.from === 'user' ? 'items-end' : 'items-start'}`}
          >
            <div
              className={`max-w-[92%] rounded-lg p-2.5 ${
                m.from === 'user'
                  ? 'bg-ink text-surface font-medium'
                  : 'border border-line bg-sunken/50 text-ink'
              }`}
            >
              {m.text.map((paragraph, pIdx) => (
                <p key={pIdx} className={pIdx > 0 ? 'mt-1.5' : ''}>
                  {paragraph}
                </p>
              ))}

              {m.sourceIds && m.sourceIds.length > 0 && (
                <div className="mt-2 border-t border-line/60 pt-1.5">
                  <span className="block text-[10px] text-ink-3 mb-1">Căn cứ trích dẫn:</span>
                  <EvidenceList ids={m.sourceIds} />
                </div>
              )}
            </div>
          </div>
        ))}

        {isTyping && (
          <div className="flex items-center gap-1 text-[12px] text-ink-3 italic pl-1">
            <Bot size={13} className="animate-spin" />
            AI đang đối chiếu dược thư và EMR...
          </div>
        )}
        <div ref={chatBottomRef} />
      </div>

      {/* Chat Input Bar */}
      <form
        onSubmit={(e) => {
          e.preventDefault()
          handleAsk(input)
        }}
        className="border-t border-line p-2 bg-surface"
      >
        <div className="flex items-center gap-1.5">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Hỏi AI về tương tác, chỉnh liều..."
            className="flex-1 rounded border border-line bg-surface px-2.5 py-1.5 text-[13px] text-ink placeholder:text-ink-3 focus:outline-none focus:border-ink"
          />
          <button
            type="submit"
            disabled={!input.trim() || isTyping}
            className="flex size-8 items-center justify-center rounded bg-ink text-surface disabled:opacity-40 hover:bg-ink-2"
            title="Gửi câu hỏi"
          >
            <Send size={13} />
          </button>
        </div>
      </form>
    </aside>
  )
}
