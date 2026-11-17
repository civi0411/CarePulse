import {
  AlertCircle,
  BookOpen,
  Bot,
  ExternalLink,
  Send,
  Sparkles,
  X,
} from 'lucide-react'
import { useContext, useState } from 'react'
import { useClinicalStore } from '../../store/clinicalStore'
import type { Encounter, Patient } from '../../types/clinical'
import { SourceContext } from '../SourceContext'

interface Message {
  id: string
  sender: 'user' | 'assistant'
  text: string
  sourceId?: string
  sourceTitle?: string
  timestamp: string
}

const INITIAL_MESSAGES: Message[] = [
  {
    id: 'msg-0',
    sender: 'assistant',
    text: 'Xin chào Bác sĩ / Điều dưỡng. Tôi là Trợ lý Lâm sàng CarePulse AI, được neo trực tiếp vào Cơ sở Tri thức Lâm sàng Bộ Y tế (Knowledge Graph) và Lưới An toàn Dược. Tôi có thể hỗ trợ rà soát phác đồ, giải thích lý do chặn tương tác thuốc hoặc tính thang điểm lâm sàng.',
    timestamp: '08:00',
  },
]

export function ContextualChatDrawer({
  patient,
  encounter,
  isOpen,
  onClose,
}: {
  patient: Patient
  encounter: Encounter
  isOpen: boolean
  onClose: () => void
}) {
  const { openSource } = useContext(SourceContext)
  const { degradedMode } = useClinicalStore()
  const [messages, setMessages] = useState<Message[]>(INITIAL_MESSAGES)
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)

  if (!isOpen) return null

  const quickPrompts = [
    'Giải thích tại sao Levofloxacin bị chặn (HARD BLOCK)?',
    'Tiêu chuẩn tính điểm CURB-65 cho ca bệnh này?',
    'Khuyến cáo đổi kháng sinh IV sang PO theo QĐ 4815/QĐ-BYT?',
    'Điều dưỡng cần lưu ý gì khi tiêm Ceftriaxone cho ca này?',
  ]

  const handleSend = (textToSend?: string) => {
    const text = textToSend || input
    if (!text.trim() || loading) return

    const nowStr = new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })
    const userMsg: Message = {
      id: `usr-${Date.now()}`,
      sender: 'user',
      text,
      timestamp: nowStr,
    }

    setMessages((prev) => [...prev, userMsg])
    setInput('')
    setLoading(true)

    // Simulate grounded clinical RAG response
    setTimeout(() => {
      let replyText = ''
      let sourceId: string | undefined = undefined
      let sourceTitle: string | undefined = undefined

      const lower = text.toLowerCase()

      if (degradedMode) {
        replyText =
          '[CHẾ ĐỘ AN TOÀN - SAFE MODE]: Hệ thống AI đang ở trạng thái degraded do kiểm tra độ tin cậy hoặc kết nối. Các khuyến cáo AI tạm dừng. Nhân viên y tế vui lòng rà soát trực tiếp trên tài liệu Dược thư và Phác đồ Bộ Y tế.'
      } else if (lower.includes('levofloxacin') || lower.includes('chặn') || lower.includes('hard block')) {
        replyText =
          'Kháng sinh Levofloxacin bị KHÓA CỨNG (HARD BLOCK) vì bệnh nhân đang dùng thuốc chống đông Warfarin 2mg/ngày. Levofloxacin ức chế men gan CYP2C9 và cạnh tranh gắn protein huyết tương, làm tăng nồng độ tự do của Warfarin, đẩy INR tăng vọt gây nguy cơ xuất huyết nội tạng hoặc đột quỵ xuất huyết não đe dọa tính mạng.'
        sourceId = 'src-drug-ddi-warfarin'
        sourceTitle = 'Dược thư Quốc gia Việt Nam & CSDL Tương tác Thuốc'
      } else if (lower.includes('curb-65') || lower.includes('điểm')) {
        replyText =
          'Thang điểm CURB-65 của bệnh nhân Nguyễn Văn An là 2/5 điểm:\n- C (Confusion): Không (+0)\n- U (BUN > 7 mmol/L): Không (+0)\n- R (Respiratory Rate ≥ 30 ck/p): Nhịp thở 24 ck/p (+0)\n- B (Huyết áp < 90/60): HA 125/78 (+0)\n- 65 (Tuổi ≥ 65): 67 tuổi (+1)\nThêm tiêu chuẩn nhập viện nội trú do có bệnh nền Rung nhĩ và suy hô hấp nhẹ (SpO2 93%) → Phân tầng nguy cơ trung bình, chỉ định điều trị Nội trú khoa Nội.'
        sourceId = 'src-by-cap-2020'
        sourceTitle = 'Hướng dẫn chẩn đoán và điều trị CAP - QĐ 4815/QĐ-BYT'
      } else if (lower.includes('iv') || lower.includes('uống') || lower.includes('chuyển')) {
        replyText =
          'Tiêu chuẩn chuyển kháng sinh đường tiêm (IV) sang đường uống (PO) theo Quyết định 4815/QĐ-BYT gồm 5 tiêu chí bắt buộc:\n1. Hết sốt ≥ 24 giờ\n2. Mạch < 100 ck/phút, HA ổn định\n3. Nhịp thở < 24 ck/phút, SpO2 ≥ 95% khí trời\n4. Đường tiêu hóa dung nạp tốt, không nôn\n5. Chỉ số viêm (CRP/Bạch cầu) giảm ≥ 50% so với ban đầu.\nNếu đạt đủ 5 tiêu chí, chuyển sang Cefpodoxime 200mg uống 2 lần/ngày.'
        sourceId = 'src-by-cap-2020'
        sourceTitle = 'Phác đồ điều trị Viêm phổi mắc phải cộng đồng Bộ Y tế'
      } else {
        replyText = `Dựa trên hồ sơ BN ${patient.fullName} (${patient.age}T, PID ${patient.pid}) tại giai đoạn ${encounter.currentStage}: Sinh hiệu hiện tại Mạch ${encounter.intake.vitals.heartRate}, HA ${encounter.intake.vitals.bloodPressureSystolic}/${encounter.intake.vitals.bloodPressureDiastolic}, SpO2 ${encounter.intake.vitals.spO2}%. Các can thiệp cần tuân thủ bảng kiểm an toàn và đối chiếu tiền sử dị ứng Penicillin.`
        sourceId = 'src-by-cap-2020'
        sourceTitle = 'Quyết định 4815/QĐ-BYT'
      }

      const botMsg: Message = {
        id: `bot-${Date.now()}`,
        sender: 'assistant',
        text: replyText,
        sourceId,
        sourceTitle,
        timestamp: new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }),
      }

      setMessages((prev) => [...prev, botMsg])
      setLoading(false)
    }, 600)
  }

  return (
    <div className="fixed inset-y-0 right-0 z-40 flex w-full max-w-md flex-col border-l border-line bg-surface shadow-2xl animate-in slide-in-from-right duration-200">
      {/* Drawer Header */}
      <div className="flex items-center justify-between border-b border-line px-4 py-3 bg-sunken/40">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-ink text-surface">
            <Bot className="h-4 w-4" />
          </div>
          <div>
            <div className="flex items-center gap-1.5">
              <h3 className="text-[14px] font-semibold text-ink">Trợ lý Lâm sàng AI</h3>
              <span className="flex items-center gap-0.5 rounded bg-emerald-500/10 px-1.5 py-0.2 text-[10px] font-bold text-emerald-700">
                <Sparkles className="h-2.5 w-2.5" /> GRAPH-RAG
              </span>
            </div>
            <p className="text-[11px] text-ink-2 truncate max-w-[240px]">
              Ngữ cảnh: {patient.fullName} (PID: {patient.pid})
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={onClose}
          className="rounded p-1 text-ink-2 hover:bg-sunken hover:text-ink"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Safe Mode Alert */}
      {degradedMode && (
        <div className="flex items-center gap-2 border-b border-amber-300 bg-amber-50 px-4 py-2 text-[11px] font-medium text-amber-900">
          <AlertCircle className="h-3.5 w-3.5 text-amber-600 shrink-0" />
          <span>Hệ thống đang chạy chế độ Safe Mode (Degraded). Khuyến cáo AI bị vô hiệu.</span>
        </div>
      )}

      {/* Message Stream */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.map((m) => (
          <div
            key={m.id}
            className={`flex flex-col ${m.sender === 'user' ? 'items-end' : 'items-start'}`}
          >
            <div
              className={`max-w-[88%] rounded-xl px-3.5 py-2.5 text-[13px] leading-relaxed ${
                m.sender === 'user'
                  ? 'bg-ink text-surface'
                  : 'border border-line bg-sunken/80 text-ink'
              }`}
            >
              <div className="whitespace-pre-line">{m.text}</div>

              {m.sourceId && (
                <div className="mt-2.5 pt-2 border-t border-line/60 flex items-center justify-between text-[11px]">
                  <span className="font-medium text-ink-2 truncate max-w-[180px]">
                    Nguồn: {m.sourceTitle || m.sourceId}
                  </span>
                  <button
                    type="button"
                    onClick={() => openSource(m.sourceId!)}
                    className="inline-flex items-center gap-1 font-semibold text-ink hover:underline"
                  >
                    <span>Xem minh chứng</span>
                    <ExternalLink className="h-2.5 w-2.5" />
                  </button>
                </div>
              )}
            </div>
            <span className="mt-1 px-1 text-[10px] text-ink-2">{m.timestamp}</span>
          </div>
        ))}

        {loading && (
          <div className="flex items-center gap-2 text-[12px] text-ink-2">
            <div className="h-2 w-2 animate-bounce rounded-full bg-ink" />
            <div className="h-2 w-2 animate-bounce rounded-full bg-ink [animation-delay:0.2s]" />
            <div className="h-2 w-2 animate-bounce rounded-full bg-ink [animation-delay:0.4s]" />
            <span>Đang tra cứu Knowledge Graph & Lưới An toàn...</span>
          </div>
        )}
      </div>

      {/* Suggested Quick Prompts */}
      <div className="border-t border-line bg-sunken/30 p-2.5">
        <div className="flex items-center gap-1 text-[11px] font-semibold text-ink-2 mb-1.5">
          <BookOpen className="h-3 w-3" />
          <span>Gợi ý câu hỏi lâm sàng theo ngữ cảnh:</span>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {quickPrompts.map((q, idx) => (
            <button
              key={idx}
              type="button"
              onClick={() => handleSend(q)}
              className="rounded border border-line bg-surface px-2 py-1 text-[11px] text-ink-2 hover:border-ink hover:text-ink transition-colors text-left"
            >
              {q}
            </button>
          ))}
        </div>
      </div>

      {/* Input Box */}
      <div className="border-t border-line p-3 bg-surface">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            handleSend()
          }}
          className="flex items-center gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Hỏi về phác đồ, tương tác thuốc, liều dùng..."
            className="flex-1 rounded-lg border border-line bg-sunken px-3 py-2 text-[13px] text-ink focus:border-ink focus:outline-hidden"
          />
          <button
            type="submit"
            disabled={!input.trim() || loading}
            className="flex h-9 w-9 items-center justify-center rounded-lg bg-ink text-surface disabled:opacity-40 hover:bg-ink-2 transition-colors"
          >
            <Send className="h-4 w-4" />
          </button>
        </form>
      </div>
    </div>
  )
}
