// Nối assistant-ui (ExternalStoreRuntime) với luồng AG-UI của backend. Trạng thái chat giữ trong bộ nhớ,
// assistant-ui lo hiển thị, cuộn, ô nhập, dừng, thử lại, sao chép.
import { useExternalStoreRuntime, type AppendMessage, type ThreadMessageLike } from '@assistant-ui/react'
import { useCallback, useRef, useState } from 'react'
import { ApiError, streamChat, type Answer } from '../lib/api'
import { askPharmacist, splitOrderAndQuestion, type PharmReply } from '../lib/pharmacist'
import { scrubPHI } from '../lib/phi'
import type { RoleKey } from '../lib/roles'

export type Step = { key: string; label: string; ms?: number; done: boolean }
export type UserMsg = { id: string; role: 'user'; text: string; redacted: string[] }
// reusedOrder: số dòng y lệnh lấy lại từ tin trước (tin này chỉ có câu hỏi), xem lastOrder bên dưới
export type BotMsg = { id: string; role: 'assistant'; steps: Step[]; answer?: Answer; pharm?: PharmReply; reusedOrder?: number; error?: string; running: boolean }
export type Msg = UserMsg | BotMsg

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

// caseId: ngữ cảnh ca đang gắn (đổi ca → nên bắt đầu hội thoại mới để không lẫn ngữ cảnh).
// Vai "Bác sĩ · kiểm định thuốc" khi chưa gắn ca hỏi trợ lý dược sĩ (core/pharmacist); còn lại hỏi trợ lý chatbox
// (đã gắn ca thì chatbox định tuyến tới công cụ theo ca: y lệnh, soát thuốc, kế hoạch, phiếu chăm sóc).
export function useNurseRuntime(role: RoleKey | null = null, caseId: string | null = null) {
  const ctxCase = useRef(caseId)
  ctxCase.current = caseId
  const [msgs, setMsgs] = useState<Msg[]>([])
  const [running, setRunning] = useState(false)
  const thread = useRef<string | null>(null)
  const abort = useRef<AbortController | null>(null)
  const seq = useRef(0)
  const roleRef = useRef(role)
  roleRef.current = role
  // Y lệnh gần nhất đã gửi trợ lý dược sĩ (đã qua lớp ẩn định danh 1). Chỉ nằm trong RAM của tab: không ghi
  // localStorage, máy chủ không lưu; mất khi tải lại trang hay bắt đầu hội thoại mới (reset).
  const lastOrder = useRef('')

  const ask = useCallback(async (raw: string, task?: string) => {
    if (!raw.trim() || abort.current) return
    const l1 = scrubPHI(raw.trim()) // Lớp 1: ẩn định danh ngay trên trình duyệt, bản gốc không gửi đi
    const uid = `u${++seq.current}`, bid = `b${seq.current}`
    const ctrl = new AbortController()
    abort.current = ctrl
    setRunning(true)
    setMsgs((m) => [...m, { id: uid, role: 'user', text: l1.text, redacted: l1.found },
      { id: bid, role: 'assistant', steps: [], running: true }])
    const patch = (f: (b: BotMsg) => Partial<BotMsg>) =>
      setMsgs((m) => m.map((x) => (x.id === bid && x.role === 'assistant' ? { ...x, ...f(x) } : x)))
    const start = (key: string) => patch((b) => ({ steps: [...b.steps.map((s) => ({ ...s, done: true })), { key, label: STEP_LABEL[key] ?? key, done: false }] }))
    const finish = (key: string, ms?: number) => patch((b) => ({ steps: b.steps.map((s) => (s.key === key ? { ...s, done: true, ms } : s)) }))
    try {
      if (roleRef.current !== 'nurse' && !ctxCase.current) {
        start('pharmacist_ask')
        const { question, order } = splitOrderAndQuestion(l1.text)
        // Tin chỉ có câu hỏi (vd hỏi tiếp về BHYT): dùng lại y lệnh của tin trước trong phiên
        const reused = order ? '' : lastOrder.current
        if (order) lastOrder.current = order
        const pharm = await askPharmacist(question, order || reused, ctrl.signal)
        patch(() => ({ pharm, reusedOrder: reused ? reused.split('\n').length : undefined }))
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
              setMsgs((m) => m.map((x) => (x.id === uid && x.role === 'user'
                ? { ...x, text: v.text, redacted: [...new Set([...x.redacted, ...v.redacted])] } : x)))
            } else if (e.name === 'answer') patch(() => ({ answer: e.value as Answer }))
        }
      }, ctrl.signal, ctxCase.current, task)
    } catch (err) {
      patch(() => ({
        error: ctrl.signal.aborted ? 'Đã dừng theo yêu cầu.'
          : err instanceof ApiError ? err.message : 'Không kết nối được trợ lý. Kiểm tra backend đang chạy (cổng 8000) rồi thử lại.',
      }))
    } finally {
      patch((b) => ({ running: false, steps: b.steps.map((s) => ({ ...s, done: true })) }))
      abort.current = null
      setRunning(false)
    }
  }, [])

  const reset = useCallback(() => { abort.current?.abort(); setMsgs([]); thread.current = null; lastOrder.current = '' }, [])

  const runtime = useExternalStoreRuntime<Msg>({
    messages: msgs,
    isRunning: running,
    convertMessage: convert,
    onNew: async (m: AppendMessage) => {
      await ask(m.content.map((p) => (p.type === 'text' ? p.text : '')).join('\n'))
    },
    onCancel: async () => { abort.current?.abort() },
    onReload: async (parentId) => {
      const u = [...msgs].reverse().find((x): x is UserMsg => x.role === 'user' && (parentId === null || x.id === parentId))
      if (u) await ask(u.text)
    },
  })

  return { runtime, ask, reset, empty: msgs.length === 0, running }
}
