// Nối assistant-ui (ExternalStoreRuntime) với các trợ lý ở backend: trợ lý điều dưỡng (luồng AG-UI) và trợ lý dược sĩ.
// Mỗi hồ sơ có một hội thoại riêng (khóa = mã ca, hoặc "general" khi hỏi kiến thức chung): đổi người bệnh rồi quay lại
// vẫn thấy hội thoại cũ. Tất cả chỉ nằm trong RAM của tab: không ghi localStorage/sessionStorage, tải lại trang là mất.
import { useExternalStoreRuntime, type AppendMessage, type ThreadMessageLike } from '@assistant-ui/react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, streamChat, type Answer } from '../lib/api'
import { askPharmacist, splitOrderAndQuestion, type PharmReply } from '../lib/pharmacist'
import { scrubPHI } from '../lib/phi'
import type { RoleKey } from '../lib/roles'

export type Step = { key: string; label: string; ms?: number; done: boolean }
export type UserMsg = { id: string; role: 'user'; text: string; redacted: string[] }
// reusedOrder: số dòng y lệnh lấy lại từ tin trước (tin này chỉ có câu hỏi), xem lastOrder bên dưới
export type BotMsg = { id: string; role: 'assistant'; steps: Step[]; answer?: Answer; pharm?: PharmReply; reusedOrder?: number; error?: string; running: boolean }
export type Msg = UserMsg | BotMsg
type Conv = { msgs: Msg[]; thread: string | null; lastOrder: string }

const STEP_LABEL: Record<string, string> = {
  redact_identifiers: 'Ẩn thông tin định danh (lớp 2, máy chủ)',
  classify: 'Phân loại yêu cầu',
  search_approved_documents: 'Tìm trong quy trình đang hiệu lực',
  match_nanda_library: 'Đối chiếu thư viện NANDA-I · NOC · NIC',
  'case.orders': 'Đọc phiếu y lệnh của ca (soạn từ phác đồ)',
  'case.safety': 'Soát an toàn thuốc bằng luật cố định',
  'case.plan': 'Gợi ý kế hoạch từ hồ sơ và y lệnh chính thức',
  'case.note': 'Nháp phiếu chăm sóc theo mẫu 09/BV-01',
  'case.summary': 'Đọc hồ sơ ca',
  pharmacist_ask: 'Tra bảng an toàn thuốc, truy xuất nguồn, soạn câu trả lời',
}

// Nội dung nút "Sao chép": câu trả lời + nguồn đầy đủ, dán được vào EMR hoặc tin nhắn nội bộ
function copyText(m: BotMsg): string {
  const a = m.answer
  if (!a) return ''
  if (a.kind === 'lookup' && a.found) {
    const L: string[] = []
    a.groups.forEach((g) => g.points.forEach((p) => L.push(`- ${p} [${g.cite}]`)))
    L.push('', 'Nguồn:')
    a.citations.forEach((c) => L.push(`[${c.n}] ${c.docCode} · ${c.docTitle}, mục ${c.section}${c.page > 0 ? `, trang ${c.page}` : ''}, phiên bản ${c.version}, hiệu lực ${c.effectiveFrom}`))
    return L.join('\n')
  }
  if (a.kind === 'care_plan') return a.diagnoses.map((d) => `- ${d.name} (NANDA-I ${d.code})`).join('\n')
  return ''
}

function convert(m: Msg): ThreadMessageLike {
  if (m.role === 'user') return { id: m.id, role: 'user', content: m.text, metadata: { custom: { redacted: m.redacted } } }
  return {
    id: m.id, role: 'assistant', content: copyText(m),
    status: m.running ? { type: 'running' } : m.error ? { type: 'incomplete', reason: 'error' } : { type: 'complete', reason: 'stop' },
    metadata: { custom: { msg: m } },
  }
}

// Tin đang chạy dở khi rời hội thoại: đánh dấu đã dừng để quay lại không thấy vòng chờ mãi
const settle = (msgs: Msg[]): Msg[] => msgs.map((x) => (x.role === 'assistant' && x.running
  ? { ...x, running: false, error: x.answer || x.pharm ? undefined : 'Đã dừng khi chuyển hồ sơ.', steps: x.steps.map((s) => ({ ...s, done: true })) } : x))

// Vai Dược sĩ lâm sàng khi hỏi kiến thức chung → trợ lý dược sĩ; còn lại → trợ lý chatbox theo vai
// (đã gắn ca thì chatbox định tuyến tới công cụ theo ca: y lệnh, soát thuốc, kế hoạch, phiếu chăm sóc).
// onAnswer: báo khi có câu trả lời xong (để ghi lịch sử thao tác trong phiên, không kèm câu hỏi).
// convKey: khóa phiên trò chuyện (mỗi người bệnh có nhiều phiên). onSend: báo câu hỏi đã lọc định danh để đặt tên phiên (chỉ RAM).
export function useAssistantRuntime(role: RoleKey, caseId: string | null, onAnswer?: (m: BotMsg, caseId: string | null) => void,
  convKey?: string, onSend?: (text: string, key: string) => void) {
  const key = convKey ?? caseId ?? 'general'
  const sendRef = useRef(onSend)
  sendRef.current = onSend
  const ctxCase = useRef(caseId)
  ctxCase.current = caseId
  const roleRef = useRef(role)
  roleRef.current = role
  const answerRef = useRef(onAnswer)
  answerRef.current = onAnswer

  const convs = useRef(new Map<string, Conv>())
  const [msgs, setMsgs] = useState<Msg[]>([])
  const msgsRef = useRef(msgs)
  msgsRef.current = msgs
  const [running, setRunning] = useState(false)
  const thread = useRef<string | null>(null)
  // Y lệnh gần nhất đã gửi trợ lý dược sĩ (đã qua lớp ẩn định danh 1), chỉ trong RAM; mất khi tải lại hay hỏi mới
  const lastOrder = useRef('')
  const abort = useRef<AbortController | null>(null)
  const seq = useRef(0)
  const curKey = useRef(key)

  // Đổi hồ sơ: cất hội thoại hiện tại, mở hội thoại của hồ sơ mới (nếu đã có trong phiên)
  useEffect(() => {
    if (curKey.current === key) return
    abort.current?.abort()
    convs.current.set(curKey.current, { msgs: settle(msgsRef.current), thread: thread.current, lastOrder: lastOrder.current })
    const next = convs.current.get(key)
    curKey.current = key
    setMsgs(next?.msgs ?? [])
    thread.current = next?.thread ?? null
    lastOrder.current = next?.lastOrder ?? ''
  }, [key])

  const ask = useCallback(async (raw: string, task?: string) => {
    if (!raw.trim() || abort.current) return
    const l1 = scrubPHI(raw.trim()) // Lớp 1: ẩn định danh ngay trên trình duyệt, bản gốc không gửi đi
    const uid = `u${++seq.current}`, bid = `b${seq.current}`
    const askedFor = ctxCase.current
    sendRef.current?.(l1.text, curKey.current)
    const ctrl = new AbortController()
    abort.current = ctrl
    setRunning(true)
    setMsgs((m) => [...m, { id: uid, role: 'user', text: l1.text, redacted: l1.found }, { id: bid, role: 'assistant', steps: [], running: true }])
    const patch = (f: (b: BotMsg) => Partial<BotMsg>) =>
      setMsgs((m) => m.map((x) => (x.id === bid && x.role === 'assistant' ? { ...x, ...f(x) } : x)))
    const start = (k: string) => patch((b) => ({ steps: [...b.steps.map((s) => ({ ...s, done: true })), { key: k, label: STEP_LABEL[k] ?? k, done: false }] }))
    const finish = (k: string, ms?: number) => patch((b) => ({ steps: b.steps.map((s) => (s.key === k ? { ...s, done: true, ms } : s)) }))
    let result: BotMsg | null = null
    try {
      if (roleRef.current === 'doctor_drug' && !askedFor) {
        start('pharmacist_ask')
        const { question, order } = splitOrderAndQuestion(l1.text)
        const reused = order ? '' : lastOrder.current // tin chỉ có câu hỏi: dùng lại y lệnh của tin trước trong phiên
        if (order) lastOrder.current = order
        const pharm = await askPharmacist(question, order || reused, ctrl.signal)
        const reusedOrder = reused ? reused.split('\n').length : undefined
        patch(() => ({ pharm, reusedOrder }))
        result = { id: bid, role: 'assistant', steps: [], running: false, pharm, reusedOrder }
        return
      }
      await streamChat(l1.text, thread.current, (ev) => {
        const e = ev as Record<string, unknown>
        switch (ev.type) {
          case 'RUN_STARTED': thread.current = e.threadId as string; break
          case 'STEP_STARTED': start(e.stepName as string); break
          case 'STEP_FINISHED': finish(e.stepName as string, e.durationMs as number | undefined); break
          case 'TOOL_CALL_START': start(e.toolCallName as string); break
          case 'TOOL_CALL_END': patch((b) => ({ steps: b.steps.map((s) => ({ ...s, done: true })) })); break
          case 'RUN_ERROR': patch(() => ({ error: e.message as string })); break
          case 'CUSTOM':
            if (e.name === 'user_message') {
              const v = e.value as { text: string; redacted: string[] }
              setMsgs((m) => m.map((x) => (x.id === uid && x.role === 'user' ? { ...x, text: v.text, redacted: [...new Set([...x.redacted, ...v.redacted])] } : x)))
            } else if (e.name === 'answer') {
              const answer = e.value as Answer
              patch(() => ({ answer }))
              result = { id: bid, role: 'assistant', steps: [], running: false, answer }
            }
        }
      }, ctrl.signal, askedFor, task)
    } catch (err) {
      patch(() => ({
        error: ctrl.signal.aborted ? 'Đã dừng theo yêu cầu.'
          : err instanceof ApiError ? err.message : 'Không kết nối được trợ lý. Kiểm tra backend đang chạy (cổng 8000) rồi thử lại.',
      }))
    } finally {
      patch((b) => ({ running: false, steps: b.steps.map((s) => ({ ...s, done: true })) }))
      if (abort.current === ctrl) { abort.current = null; setRunning(false) }
      if (result) answerRef.current?.(result, askedFor)
    }
  }, [])

  // Hỏi mới: xóa hội thoại của hồ sơ đang mở. resetAll: xóa mọi hội thoại trong phiên (khôi phục dữ liệu minh họa).
  const reset = useCallback(() => { abort.current?.abort(); setMsgs([]); thread.current = null; lastOrder.current = '' }, [])
  const resetAll = useCallback(() => { convs.current.clear(); reset() }, [reset])

  const runtime = useExternalStoreRuntime<Msg>({
    messages: msgs,
    isRunning: running,
    convertMessage: convert,
    onNew: async (m: AppendMessage) => { await ask(m.content.map((p) => (p.type === 'text' ? p.text : '')).join('\n')) },
    onCancel: async () => { abort.current?.abort() },
    onReload: async (parentId) => {
      const u = [...msgs].reverse().find((x): x is UserMsg => x.role === 'user' && (parentId === null || x.id === parentId))
      if (u) await ask(u.text)
    },
  })

  return { runtime, ask, reset, resetAll, empty: msgs.length === 0, running }
}
