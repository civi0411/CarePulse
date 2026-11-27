// Một chỗ duy nhất chọn cách hiển thị câu trả lời theo loại (kind). Thêm loại thẻ mới: thêm một dòng vào RENDERERS.
// Trợ lý điều dưỡng trả Answer (AG-UI), trợ lý dược sĩ trả PharmReply: cả hai quy về AnswerKind ở đây.
import { lazy, Suspense, type ReactNode } from 'react'
import type { Answer } from '../lib/api'
import { CaseAnswer } from '../ward/CaseAnswer'
import { AnswerView } from './AnswerView'
import type { DrawerTarget } from './SourceDrawer'
import type { BotMsg } from './useAssistantRuntime'

const PharmacistAnswer = lazy(() => import('./PharmacistAnswer').then((m) => ({ default: m.PharmacistAnswer })))

export type AnswerKind = Answer['kind'] | 'pharmacist'
export type RenderProps = { m: BotMsg; ask: (q: string, task?: string) => void; onOpen: (t: DrawerTarget) => void; onToast: (msg: string) => void }

export const answerKind = (m: BotMsg): AnswerKind | null => (m.pharm ? 'pharmacist' : m.answer?.kind ?? null)

const general = ({ m, ask, onOpen, onToast }: RenderProps) => <AnswerView a={m.answer!} onAsk={ask} onOpen={onOpen} onToast={onToast} />

const RENDERERS: Record<AnswerKind, (p: RenderProps) => ReactNode> = {
  lookup: general, care_plan: general, not_linked: general, intro: general, out_of_scope: general, clarify: general, forbidden: general,
  case: ({ m, ask, onToast }) => m.answer?.kind === 'case' ? <CaseAnswer a={m.answer} onAsk={ask} onToast={onToast} /> : null,
  pharmacist: ({ m }) => (
    <Suspense fallback={<p className="note m-0">Đang hiển thị…</p>}>
      <PharmacistAnswer r={m.pharm!} msgId={m.id} reusedOrder={m.reusedOrder} retrievalMode={m.retrievalMode} />
    </Suspense>
  ),
}

export function RenderAnswer(p: RenderProps) {
  const k = answerKind(p.m)
  if (!k) return null
  return (
    <>
      {p.m.retrievalMode === 'DEGRADED' && k !== 'pharmacist' && (
        <div role="alert" className="mb-2 rounded-lg border border-warn/40 bg-warn-soft px-3 py-2 text-[12.5px] text-warn">
          <b>Chế độ tra cứu chuẩn dự phòng:</b> Kho tài liệu mở rộng tạm gián đoạn — chỉ dùng dữ liệu bảng quy chuẩn, tạm ngắt suy luận tự do.
        </div>
      )}
      {RENDERERS[k](p)}
    </>
  )
}

// Nhãn ngắn của một câu trả lời cho lịch sử thao tác (không chứa câu hỏi, chỉ loại công cụ và kết quả)
export function answerLabel(m: BotMsg): string | null {
  if (m.pharm) return 'Hỏi trợ lý dược sĩ (tra bảng an toàn thuốc)'
  const a = m.answer
  if (!a) return null
  switch (a.kind) {
    case 'case': return `Trợ lý: ${(a as { moduleName?: string }).moduleName ?? a.view}`
    case 'lookup': return a.found ? `Tra cứu quy trình · ${a.citations.length} nguồn` : 'Tra cứu quy trình · không tìm thấy nguồn'
    case 'care_plan': return `Gợi ý kế hoạch chăm sóc · ${a.diagnoses.length} chẩn đoán`
    case 'not_linked': return 'Hỏi chức năng chưa liên kết nguồn'
    case 'out_of_scope': return 'Yêu cầu ngoài phạm vi'
    case 'clarify': return 'Hỏi lại để chọn chức năng'
    default: return null
  }
}
