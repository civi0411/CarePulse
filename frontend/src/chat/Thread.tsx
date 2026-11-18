import { ActionBarPrimitive, ComposerPrimitive, MessagePrimitive, ThreadPrimitive } from '@assistant-ui/react'
import { ArrowDown, ArrowRight, Copy, RotateCcw, ShieldCheck, Square } from 'lucide-react'
import { createContext, useContext, useState } from 'react'
import { Duck, GiantCross, Pulse, Sparkle } from '../components/Decor'
import { Button } from '../components/ui/button'
import { AnswerView } from './AnswerView'
import type { Role } from '../lib/roles'
import { PharmacistAnswer } from './PharmacistAnswer'
import { SafetyCheck } from './SafetyCheck'
import type { DrawerTarget } from './SourceDrawer'
import type { BotMsg, Step } from './useNurseRuntime'

type Ctx = { ask: (q: string) => void; onOpen: (t: DrawerTarget) => void; onToast: (m: string) => void }
export const ChatCtx = createContext<Ctx>({ ask: () => {}, onOpen: () => {}, onToast: () => {} })

function Redacted({ text }: { text: string }) {
  const parts = text.split('[ĐÃ ẨN]')
  return <>{parts.map((p, i) => <span key={i}>{p}{i < parts.length - 1 && <span className="redact">ĐÃ ẨN</span>}</span>)}</>
}

function UserMessage({ text, redacted }: { text: string; redacted: string[] }) {
  return (
    <MessagePrimitive.Root className="flex justify-end py-2">
      <div className="max-w-[88%] rounded-[20px] rounded-br-md bg-ink px-4 py-2.5 text-bg whitespace-pre-wrap shadow-[var(--shadow-1)] [overflow-wrap:anywhere] sm:max-w-[78%]">
        <Redacted text={text} />
        {redacted.length > 0 && (
          <div className="mt-2 flex items-center gap-1.5 rounded-lg bg-sun/15 px-2.5 py-1 text-[12.5px] text-sun">
            <ShieldCheck className="size-3.5 shrink-0" aria-hidden />Đã tự ẩn {redacted.join(', ')} trước khi gửi
          </div>
        )}
      </div>
    </MessagePrimitive.Root>
  )
}

// Đang xử lý: đường nhịp tim + các bước dạng dòng thời gian. Xong: thu gọn, bấm để xem lại.
function Steps({ steps, running }: { steps: Step[]; running: boolean }) {
  const [open, setOpen] = useState(false)
  if (running) {
    return (
      <div className="thinking mb-2" role="status" aria-live="polite">
        <Pulse active />
        <ol>
          {steps.map((s) => <li key={s.key} className={s.done ? 'done' : 'now'}>{s.label}</li>)}
          {!steps.length && <li className="now">Đang xử lý…</li>}
        </ol>
      </div>
    )
  }
  if (!steps.length) return null
  return (
    <div className="mb-2 text-[13px] text-muted">
      <button type="button" className="cursor-pointer hover:text-ink" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
        {open ? 'Ẩn' : 'Xem'} các bước xử lý ({steps.length})
      </button>
      {open && (
        <div className="thinking mt-1"><ol>
          {steps.map((s) => <li key={s.key} className="done">{s.label}{s.ms !== undefined && <span className="ml-2 font-mono text-[11.5px] opacity-70">{s.ms} ms</span>}</li>)}
        </ol></div>
      )}
    </div>
  )
}

function AssistantMessage({ m }: { m: BotMsg }) {
  const { ask, onOpen, onToast } = useContext(ChatCtx)
  return (
    <MessagePrimitive.Root className="flex gap-3 py-2 sm:pr-6" data-mod={m.answer?.module ?? (m.pharm ? 3 : undefined)}>
      <span className="ava" aria-hidden><Duck size={26} /></span>
      <div className="min-w-0 flex-1">
        <Steps steps={m.steps} running={m.running && !m.answer && !m.pharm} />
        {m.error ? (
          <div className="answer is-error flex flex-wrap items-center justify-between gap-2" role="alert">
            <p className="m-0">{m.error}</p>
            <ActionBarPrimitive.Reload asChild><Button variant="outline" size="sm"><RotateCcw />Thử lại</Button></ActionBarPrimitive.Reload>
          </div>
        ) : m.answer ? (
          <AnswerView a={m.answer} onAsk={ask} onOpen={onOpen} onToast={onToast} />
        ) : m.pharm ? (
          <PharmacistAnswer r={m.pharm} msgId={m.id} />
        ) : null}
        {!m.running && !m.error && m.answer?.kind === 'care_plan' && m.answer.diagnoses.length > 0 && (
          <ActionBarPrimitive.Root hideWhenRunning autohide="not-last" className="mt-1 flex gap-1">
            <ActionBarPrimitive.Copy asChild>
              <Button variant="ghost" size="sm" title="Sao chép danh sách chẩn đoán"><Copy />Sao chép danh sách</Button>
            </ActionBarPrimitive.Copy>
          </ActionBarPrimitive.Root>
        )}
      </div>
    </MessagePrimitive.Root>
  )
}

// Lần đầu: màn chào "Ca trực ban ngày" + 3 chương module. "Hỏi mới" về sau: một dòng + chip, không chiếm màn hình.
function Empty({ full, role }: { full: boolean; role: Role }) {
  const { ask } = useContext(ChatCtx)
  if (!full) {
    return (
      <div className="mx-auto w-full max-w-[860px] px-4 pt-6">
        <p className="mb-2 font-semibold">Gợi ý câu hỏi</p>
        <div className="chips">{role.examples.map((c, i) => <button key={i} type="button" className="chip" data-mod={c.n} onClick={() => ask(c.example)}>{c.title}</button>)}</div>
      </div>
    )
  }
  return (
    <section className="welcome mx-auto w-full max-w-[960px] px-4 pt-4 pb-4 sm:pt-8">
      <div className="hero mb-3">
        <div className="hero-art" aria-hidden>
          <GiantCross className="giant" />
          <span className="duck"><Duck size={88} /></span>
          <span className="quip">Không nguồn,<br />không nói.</span>
          <Sparkle className="spark s1" /><Sparkle className="spark s2" /><Sparkle className="spark s3" />
        </div>
        <div className="hero-copy">
          <p className="eyebrow"><span className="live" />Ca trực · tra cứu tại điểm chăm sóc</p>
          <h1>Chào {role.short},<br /><mark>{role.hello}</mark></h1>
          <p className="lede">Mọi câu trả lời đều lấy từ tài liệu đã nạp, có mã, phiên bản, mục và trang. Không có căn cứ thì tôi nói thẳng là không có.</p>
        </div>
      </div>
      <div className="chapters">
        {role.examples.map((c, i) => (
          <button key={i} type="button" className="chapter" data-mod={c.n} onClick={() => ask(c.example)}>
            <span className="ch-n" aria-hidden>0{i + 1}</span>
            <span className="ch-t">{c.title}</span>
            <span className="ch-d">{c.desc}</span>
            <span className="ch-go">Thử ví dụ <span aria-hidden>→</span></span>
          </button>
        ))}
      </div>
    </section>
  )
}

function Composer({ placeholder }: { placeholder: string }) {
  return (
    <ComposerPrimitive.Root className="flex items-end gap-2 rounded-[20px] border-[1.5px] border-line-2 bg-card p-2 pl-4 shadow-[var(--shadow-2)] transition-colors focus-within:border-sky">
      <ComposerPrimitive.Input
        rows={1} maxLength={4000} autoComplete="off" spellCheck={false} aria-label="Tin nhắn" submitOnEnter
        // Chỉ tự focus trên màn rộng: điện thoại sẽ bật bàn phím và cuộn mất màn chào
        autoFocus={window.matchMedia('(min-width: 640px)').matches}
        placeholder={placeholder}
        // 16px: iOS không tự phóng to khi chạm vào ô nhập
        className="max-h-40 min-h-10 flex-1 resize-none bg-transparent py-2 text-base outline-none placeholder:text-muted/80"
      />
      <ThreadPrimitive.If running={false}>
        <ComposerPrimitive.Send asChild>
          <Button size="icon" className="size-11 rounded-[14px]" aria-label="Gửi"><ArrowRight className="!size-5" /></Button>
        </ComposerPrimitive.Send>
      </ThreadPrimitive.If>
      <ThreadPrimitive.If running>
        <ComposerPrimitive.Cancel asChild>
          <Button variant="outline" className="h-11 rounded-[14px] px-4" aria-label="Dừng"><Square className="fill-current" />Dừng</Button>
        </ComposerPrimitive.Cancel>
      </ThreadPrimitive.If>
    </ComposerPrimitive.Root>
  )
}

export function Thread({ firstRun, empty, role }: { firstRun: boolean; empty: boolean; role: Role }) {
  return (
    <ThreadPrimitive.Root className="flex min-h-0 flex-1 flex-col">
      {/* Không tự cuộn xuống đáy khi mới mở: màn chào trên điện thoại cao hơn màn hình, phải thấy phần đầu trước */}
      <ThreadPrimitive.Viewport autoScroll={!empty} scrollToBottomOnInitialize={false} className="relative flex min-h-0 flex-1 flex-col overflow-y-auto overscroll-contain">
        {role.tools.safety && <SafetyCheck />}
        <ThreadPrimitive.Empty><Empty full={firstRun && !role.tools.safety} role={role} /></ThreadPrimitive.Empty>
        <div className="mx-auto w-full max-w-[820px] px-4 pt-4 pb-2">
          <ThreadPrimitive.Messages>
            {({ message }) => {
              const c = message.metadata.custom as { redacted?: string[]; msg?: BotMsg }
              if (message.role === 'user') {
                const text = message.content.map((p) => (p.type === 'text' ? p.text : '')).join('')
                return <UserMessage text={text} redacted={c.redacted ?? []} />
              }
              return c.msg ? <AssistantMessage m={c.msg} /> : null
            }}
          </ThreadPrimitive.Messages>
        </div>
        <ThreadPrimitive.ViewportFooter className="dock sticky bottom-0 mt-auto">
          <div className="relative -mt-3"><ThreadPrimitive.If running><Pulse active /></ThreadPrimitive.If><ThreadPrimitive.If running={false}><Pulse active={false} /></ThreadPrimitive.If></div>
          <div className="relative mx-auto w-full max-w-[820px] px-4 pt-1 pb-[max(10px,env(safe-area-inset-bottom))]">
            {!empty && (
              <ThreadPrimitive.ScrollToBottom asChild>
                <Button variant="outline" size="icon-sm" aria-label="Cuộn xuống cuối"
                  className="absolute -top-12 left-1/2 -translate-x-1/2 rounded-full bg-card disabled:invisible"><ArrowDown /></Button>
              </ThreadPrimitive.ScrollToBottom>
            )}
            <Composer placeholder={role.placeholder} />
            <p className="mt-1.5 flex items-center justify-center gap-1.5 text-center text-[12px] text-muted">
              <ShieldCheck className="size-3.5 shrink-0 text-mint" aria-hidden />Không nhập họ tên, mã người bệnh, SĐT: hệ thống tự ẩn hai lớp. Công cụ hỗ trợ, không thay thế y lệnh.
            </p>
          </div>
        </ThreadPrimitive.ViewportFooter>
      </ThreadPrimitive.Viewport>
    </ThreadPrimitive.Root>
  )
}
