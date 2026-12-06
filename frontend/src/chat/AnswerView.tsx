import { ActionBarPrimitive } from '@assistant-ui/react'
import { Copy, ThumbsDown, ThumbsUp } from 'lucide-react'
import { useState } from 'react'
import { api, FEEDBACK_REASONS, type Answer, type FeedbackReason } from '../lib/api'
import { apiHref } from '../lib/pharmacist'
import { vnDate } from '../lib/utils'
import { Button } from '../components/ui/button'
import { CarePlan } from './CarePlan'
import type { DrawerTarget } from './SourceDrawer'

type Props = { a: Answer; onAsk: (q: string, task?: string) => void; onOpen: (t: DrawerTarget) => void; onToast: (m: string) => void }
type Found = Extract<Answer, { kind: 'lookup'; found: true }>

function ModuleTag({ a }: { a: Answer }) {
  return a.module ? <div className="mod"><b>{a.module}</b>Module {a.module} · {a.moduleName}</div> : null
}

function Feedback({ id, onToast }: { id: string; onToast: (m: string) => void }) {
  const [state, setState] = useState<'idle' | 'why' | 'done'>('idle')
  const send = (r: 'up' | 'down', reason?: FeedbackReason) => {
    api.feedback(id, r, reason).catch(() => {})
    setState('done')
    onToast(r === 'up' ? 'Cảm ơn, đã ghi nhận phản hồi' : 'Đã ghi nhận, câu trả lời sẽ được rà soát')
  }
  if (state === 'done') return <span className="note">Đã gửi phản hồi. Cảm ơn đồng nghiệp.</span>
  if (state === 'why') {
    return (
      <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Lý do chưa đúng">
        <span className="note">Chưa đúng vì:</span>
        {FEEDBACK_REASONS.map((r) => <button key={r.code} type="button" className="chip !py-1" onClick={() => send('down', r.code)}>{r.label}</button>)}
        <button type="button" className="link-btn" onClick={() => setState('idle')}>Huỷ</button>
      </div>
    )
  }
  return (
    <span className="flex gap-1.5">
      <button type="button" className="ghost inline-flex items-center gap-1" onClick={() => send('up')}><ThumbsUp className="size-3.5" />Hữu ích</button>
      <button type="button" className="ghost inline-flex items-center gap-1" onClick={() => setState('why')}><ThumbsDown className="size-3.5" />Chưa đúng</button>
    </span>
  )
}

function Cite({ n, onClick }: { n: number; onClick: () => void }) {
  return <button type="button" className="cite-sup" aria-label={`Xem nguồn ${n}`} onClick={onClick}>{n}</button>
}

// Tra cứu: nội dung chính trước, nguồn gọn ở cuối, phần phụ thu lại.
function Lookup({ a, onAsk, onOpen, onToast }: { a: Found } & Omit<Props, 'a'>) {
  const open = (n: number) => {
    const c = a.citations.find((x) => x.n === n)
    if (c?.url) window.open(apiHref(c.url), '_blank', 'noopener')
    else if (c) onOpen({ docCode: c.docCode, chunkId: c.chunkId })
  }
  const [main, ...more] = a.groups
  return (
    <div className="answer" data-mod={a.module ?? undefined}>
      <ModuleTag a={a} />
      <ul className="ans">{main.points.map((p, i) => <li key={i}>{p}<Cite n={main.cite} onClick={() => open(main.cite)} /></li>)}</ul>
      {more.length > 0 && (
        <details className="mt-1">
          <summary className="cursor-pointer py-1 text-[13.5px] font-semibold text-link">Thêm nội dung liên quan</summary>
          {more.map((g) => <ul key={g.cite} className="ans">{g.points.map((p, i) => <li key={i}>{p}<Cite n={g.cite} onClick={() => open(g.cite)} /></li>)}</ul>)}
        </details>
      )}
      <div className="mt-3 border-t border-line pt-2">
        <div className="mb-1 text-[12px] font-bold text-muted">Nguồn</div>
        {a.citations.map((c) => (
          <button key={c.chunkId} type="button" className="src-row" onClick={() => open(c.n)}>
            <span className="src-n">{c.n}</span>
            <span className="min-w-0 flex-1">
              <span className="block truncate font-semibold">Mục {c.section}</span>
              <span className="block truncate text-[12.5px] text-muted">{c.docCode} · {c.docTitle}{c.version ? ` · v${c.version} · hiệu lực ${vnDate(c.effectiveFrom)}` : ''}{c.page > 0 ? ` · tr.${c.page}` : ''}</span>
            </span>
            <span aria-hidden className="text-muted">›</span>
          </button>
        ))}
      </div>
      {a.followUps.length > 0 && <div className="chips mt-3">{a.followUps.map((q) => <button key={q} type="button" className="chip" onClick={() => onAsk(q)}>{q}</button>)}</div>}
      <div className="foot">
        <span className="note">Trích nguyên văn từ tài liệu.</span>
        <span className="flex flex-wrap gap-1.5">
          <ActionBarPrimitive.Copy asChild><button type="button" className="ghost inline-flex items-center gap-1" title="Sao chép kèm nguồn"><Copy className="size-3.5" />Sao chép</button></ActionBarPrimitive.Copy>
          <Feedback id={a.messageId} onToast={onToast} />
        </span>
      </div>
    </div>
  )
}

export function AnswerView({ a, onAsk, onOpen, onToast }: Props) {
  switch (a.kind) {
    case 'intro':
      return <div className="answer" data-mod={a.module ?? undefined}><p className="m-0">Chào đồng nghiệp, tôi là trợ lý điều dưỡng: tra cứu quy trình kèm nguồn và gợi ý kế hoạch chăm sóc.</p></div>
    case 'out_of_scope':
      return (
        <div className="answer" data-mod={a.module ?? undefined}>
          <span className="badge no">Ngoài phạm vi hỗ trợ</span>
          <p className="mt-2 mb-0">Yêu cầu này nằm ngoài phạm vi của tôi. Để đảm bảo an toàn, tôi chỉ tra cứu quy trình và gợi ý kế hoạch chăm sóc.</p>
        </div>
      )
    case 'forbidden':
      return (
        <div className="answer" data-mod={a.module ?? undefined}>
          <ModuleTag a={a} />
          <span className="badge no">Chưa có quyền tra cứu</span>
          <p className="mt-2 mb-0">Hỏi đáp y khoa cần đăng nhập để xác định vai và kho tri thức được phép đọc. Vui lòng đăng nhập rồi hỏi lại.</p>
        </div>
      )
    case 'clarify':
      return (
        <div className="answer">
          <p className="m-0">Chưa rõ nhu cầu tra cứu. Vui lòng chọn chức năng phù hợp:</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {a.options.map((o) => (
              <Button key={o.task} size="sm" variant="outline" onClick={() => onAsk(a.question, o.task)}>{o.label}</Button>
            ))}
          </div>
        </div>
      )
    case 'not_linked':
      return (
        <div className="answer" data-mod={a.module ?? undefined}>
          <ModuleTag a={a} />
          <span className="badge no">Chưa hoạt động</span>
          <p className="mt-2 mb-0">Tôi chưa kiểm tra y lệnh vì <b>{a.source.label}</b> chưa được liên kết. Tôi không đưa ra cảnh báo khi chưa có bộ tiêu chí được duyệt, để tránh cảnh báo không có căn cứ. Chị vui lòng đối chiếu với bác sĩ điều trị hoặc Dược lâm sàng.</p>
        </div>
      )
    case 'care_plan':
      return (
        <div className="answer" data-mod={a.module ?? undefined}>
          <ModuleTag a={a} />
          <div className="mb-2 flex flex-wrap items-center gap-2 text-[13px] text-muted"><span className="badge ok">Gợi ý kế hoạch chăm sóc</span>Theo thư viện NANDA-I · NOC · NIC (CP03)</div>
          <CarePlan facts={a.facts} diagnoses={a.diagnoses} related={a.related} onToast={onToast} onAsk={onAsk} />
        </div>
      )
    case 'lookup':
      if (!a.found) {
        return (
          <div className="answer" data-mod={a.module ?? undefined}>
            <ModuleTag a={a} />
            <span className="badge no">Không có trong tài liệu</span>
            <p className="mt-2">Tôi không tìm thấy nội dung này trong {a.documentCount} tài liệu đang hiệu lực, nên tôi không trả lời để tránh đưa thông tin không có căn cứ.</p>
            <ul className="ans mb-0">
              <li>Câu hỏi về liều thuốc, chỉ định điều trị: hỏi bác sĩ điều trị hoặc Dược lâm sàng.</li>
              <li>Muốn lập kế hoạch chăm sóc: mô tả tình trạng người bệnh (tuổi, bệnh chính, VAS, Braden, SpO₂, triệu chứng).</li>
            </ul>
          </div>
        )
      }
      return <Lookup a={a} onAsk={onAsk} onOpen={onOpen} onToast={onToast} />
    default:
      return null // thẻ theo ca và trợ lý dược sĩ: xem chat/renderers.tsx
  }
}
