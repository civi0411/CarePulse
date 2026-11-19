import { ActionBarPrimitive, ComposerPrimitive, MessagePrimitive, ThreadPrimitive } from '@assistant-ui/react'
import { ArrowDown, ArrowRight, Copy, RotateCcw, ShieldCheck, Square } from 'lucide-react'
import { createContext, lazy, Suspense, useContext, useState } from 'react'
import { Duck, GiantCross, Pulse, Sparkle } from '../components/Decor'
import { Button } from '../components/ui/button'
import type { Role } from '../lib/roles'
import { cn } from '../lib/utils'
import { RenderAnswer } from './renderers'
import type { DrawerTarget } from './SourceDrawer'
import type { BotMsg, Step } from './useAssistantRuntime'

const SafetyCheck = lazy(() => import('./SafetyCheck').then((m) => ({ default: m.SafetyCheck })))

type Ctx = { ask: (q: string) => void; onOpen: (t: DrawerTarget) => void; onToast: (m: string) => void; onHelp?: () => void }
export const ChatCtx = createContext<Ctx>({ ask: () => {}, onOpen: () => {}, onToast: () => {} })

function Redacted({ text }: { text: string }) {
  const parts = text.split('[ĐÃ ẨN]')
  return <>{parts.map((p, i) => <span key={i}>{p}{i < parts.length - 1 && <span className="redact">ĐÃ ẨN</span>}</span>)}</>
}

function UserMessage({ text, redacted, compact }: { text: string; redacted: string[]; compact?: boolean }) {
  return (
    <MessagePrimitive.Root className={cn('flex justify-end', compact ? 'py-1.5' : 'py-2')}>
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

function AssistantMessage({ m, compact }: { m: BotMsg; compact?: boolean }) {
  const { ask, onOpen, onToast } = useContext(ChatCtx)
  return (
    <MessagePrimitive.Root className={cn('flex gap-3', compact ? 'py-1.5' : 'py-2 sm:pr-6')} data-mod={m.answer?.module ?? (m.pharm ? 3 : undefined)}>
      {!compact && <span className="ava" aria-hidden><Duck size={26} /></span>}
      <div className="min-w-0 flex-1">
        <Steps steps={m.steps} running={m.running && !m.answer && !m.pharm} />
        {m.error ? (
          <div className="answer is-error flex flex-wrap items-center justify-between gap-2" role="alert">
            <p className="m-0">{m.error}</p>
            <ActionBarPrimitive.Reload asChild><Button variant="outline" size="sm"><RotateCcw />Thử lại</Button></ActionBarPrimitive.Reload>
          </div>
        ) : <RenderAnswer m={m} ask={ask} onOpen={onOpen} onToast={onToast} />}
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

// Màn chào tối giản: hình minh họa làm nền mờ và một câu chào. Hướng dẫn nằm sau nút vịt "?".
function Empty({ role }: { role: Role }) {
  return (
    <section className="welcome-min">
      <div className="welcome-bg" aria-hidden>
        <GiantCross className="welcome-cross" />
        <span className="welcome-duck"><Duck size={96} /></span>
        <Sparkle className="spark s1" /><Sparkle className="spark s3" />
      </div>
      <div className="relative">
        <h1 className="m-0 font-display text-[clamp(28px,4.4vw,44px)] leading-[1.08] font-extrabold tracking-[-0.03em]">
          Chào {role.short},<br /><mark>{role.hello}</mark>
        </h1>
        <p className="mx-auto mt-3 mb-0 max-w-[40ch] text-[15px] text-ink-2">Trả lời có nguồn. Không có căn cứ thì nói thẳng là không có.</p>
      </div>
    </section>
  )
}

// Khung chat nhỏ trong trang hồ sơ: một dòng chào và lối tắt theo vai, không có hình minh họa lớn
function CompactEmpty({ role }: { role: Role }) {
  const { ask } = useContext(ChatCtx)
  return (
    <section className="mx-auto grid w-full max-w-[760px] gap-4 px-4 pt-[12vh] pb-4">
      <div>
        <h2 className="m-0 font-sans text-[22px] font-semibold tracking-tight">{role.hello}</h2>
        <p className="m-0 mt-1 text-[14px] text-muted">Trợ lý đã đọc hồ sơ này. Hỏi bằng lời thường, hoặc bắt đầu từ một việc:</p>
      </div>
      <div className="grid gap-2 sm:grid-cols-2">
        {role.examples.map((e) => (
          <button key={e.example} type="button" className="starter" onClick={() => ask(e.example)}>
            <span className="block text-[14px] font-medium text-ink">{e.title}</span>
            <span className="block text-[13px] text-muted">{e.desc}</span>
          </button>
        ))}
      </div>
    </section>
  )
}

function Composer({ placeholder, compact }: { placeholder: string; compact?: boolean }) {
  return (
    <ComposerPrimitive.Root className={cn('flex items-end gap-2 border-[1.5px] border-line-2 bg-card shadow-[var(--shadow-2)] transition-colors focus-within:border-sky', compact ? 'rounded-2xl p-1.5 pl-3' : 'rounded-[20px] p-2 pl-4')}>
      <ComposerPrimitive.Input
        rows={1} maxLength={4000} autoComplete="off" spellCheck={false} aria-label="Tin nhắn" submitOnEnter
        // Chỉ tự focus trên màn rộng: điện thoại sẽ bật bàn phím và cuộn mất màn chào
        autoFocus={window.matchMedia('(min-width: 640px)').matches}
        placeholder={placeholder}
        // 16px: iOS không tự phóng to khi chạm vào ô nhập
        className={cn('flex-1 resize-none bg-transparent text-base outline-none placeholder:text-muted/80', compact ? 'max-h-32 min-h-9 py-1.5 sm:text-[14.5px]' : 'max-h-40 min-h-10 py-2')}
      />
      <ThreadPrimitive.If running={false}>
        <ComposerPrimitive.Send asChild>
          <Button size="icon" className={compact ? 'size-9 rounded-xl' : 'size-11 rounded-[14px]'} aria-label="Gửi"><ArrowRight className="!size-5" /></Button>
        </ComposerPrimitive.Send>
      </ThreadPrimitive.If>
      <ThreadPrimitive.If running>
        <ComposerPrimitive.Cancel asChild>
          <Button variant="outline" className={compact ? 'h-9 rounded-xl px-3' : 'h-11 rounded-[14px] px-4'} aria-label="Dừng"><Square className="fill-current" />Dừng</Button>
        </ComposerPrimitive.Cancel>
      </ThreadPrimitive.If>
    </ComposerPrimitive.Root>
  )
}

export function Thread({ empty, role, context, compact }: { empty: boolean; role: Role; context?: React.ReactNode; compact?: boolean }) {
  return (
    <ThreadPrimitive.Root className="flex min-h-0 flex-1 flex-col">
      {/* Không tự cuộn xuống đáy khi mới mở: màn chào trên điện thoại cao hơn màn hình, phải thấy phần đầu trước */}
      <ThreadPrimitive.Viewport autoScroll={!empty} scrollToBottomOnInitialize={false} className="relative flex min-h-0 flex-1 flex-col overflow-y-auto overscroll-contain">
        {role.tools.safety && !compact && <Suspense fallback={null}><SafetyCheck /></Suspense>}
        <ThreadPrimitive.Empty>{compact ? <CompactEmpty role={role} /> : !role.tools.safety && <Empty role={role} />}</ThreadPrimitive.Empty>
        <div className={cn('mx-auto w-full', compact ? 'max-w-[760px] px-4 pt-4 pb-1' : 'max-w-[820px] px-4 pt-4 pb-2')}>
          <ThreadPrimitive.Messages>
            {({ message }) => {
              const c = message.metadata.custom as { redacted?: string[]; msg?: BotMsg }
              if (message.role === 'user') {
                const text = message.content.map((p) => (p.type === 'text' ? p.text : '')).join('')
                return <UserMessage text={text} redacted={c.redacted ?? []} compact={compact} />
              }
              return c.msg ? <AssistantMessage m={c.msg} compact={compact} /> : null
            }}
          </ThreadPrimitive.Messages>
        </div>
        <ThreadPrimitive.ViewportFooter className="dock sticky bottom-0 mt-auto">
          <div className="relative -mt-3"><ThreadPrimitive.If running><Pulse active /></ThreadPrimitive.If><ThreadPrimitive.If running={false}><Pulse active={false} /></ThreadPrimitive.If></div>
          <div className={cn('relative mx-auto w-full pt-1 pb-[max(10px,env(safe-area-inset-bottom))]', compact ? 'max-w-[760px] px-4' : 'max-w-[820px] px-4')}>
            {!empty && (
              <ThreadPrimitive.ScrollToBottom asChild>
                <Button variant="outline" size="icon-sm" aria-label="Cuộn xuống cuối"
                  className="absolute -top-12 left-1/2 -translate-x-1/2 rounded-full bg-card disabled:invisible"><ArrowDown /></Button>
              </ThreadPrimitive.ScrollToBottom>
            )}
            {context}
            <Composer placeholder={role.placeholder} compact={compact} />
            <p className={cn('flex items-center justify-center gap-1.5 text-center text-muted', compact ? 'mt-1 text-[11.5px]' : 'mt-1.5 text-[12px]')}>
              <ShieldCheck className="size-3.5 shrink-0 text-mint" aria-hidden />{compact ? 'Không nhập họ tên, mã, SĐT: hệ thống tự ẩn. AI chỉ đề xuất.' : 'Không nhập họ tên, mã người bệnh, SĐT: hệ thống tự ẩn hai lớp. Công cụ hỗ trợ, không thay thế y lệnh.'}
            </p>
          </div>
        </ThreadPrimitive.ViewportFooter>
      </ThreadPrimitive.Viewport>
    </ThreadPrimitive.Root>
  )
}
