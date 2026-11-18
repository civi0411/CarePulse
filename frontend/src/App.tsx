import { AssistantRuntimeProvider } from '@assistant-ui/react'
import { FlaskConical, Moon, SquarePen, Sun, WifiOff } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { RolePick, ScopePick, Stepper } from './chat/Flow'
import { ChatCtx, Thread } from './chat/Thread'
import { roleOf, type RoleKey, type Scope } from './lib/roles'
import { SourceDrawer, type DrawerTarget } from './chat/SourceDrawer'
import { useNurseRuntime } from './chat/useNurseRuntime'
import { Duck } from './components/Decor'
import { Button } from './components/ui/button'
import { api, type SourceStatus } from './lib/api'
import { cn } from './lib/utils'

// Ca đêm: chỉ lưu lựa chọn giao diện (không phải nội dung chat) để mở lại vẫn giữ.
function useNightMode() {
  const [night, setNight] = useState(() => { try { return localStorage.getItem('theme') === 'dark' } catch { return false } })
  useEffect(() => {
    document.documentElement.classList.toggle('dark', night)
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', night ? '#0f1418' : '#ffffff')
    try { localStorage.setItem('theme', night ? 'dark' : 'light') } catch { /* chế độ riêng tư */ }
  }, [night])
  return [night, setNight] as const
}

// Kết nối backend + trạng thái nguồn dữ liệu; mất kết nối → báo ngay (Safe Mode: người dùng tự quyết)
function useHealth() {
  const [sources, setSources] = useState<SourceStatus[] | null>(null)
  const [offline, setOffline] = useState(false)
  useEffect(() => {
    let alive = true
    const check = () => api.status().then((r) => { if (alive) { setSources(r.sources); setOffline(false) } }).catch(() => { if (alive) setOffline(true) })
    check()
    const t = setInterval(check, 30_000)
    const off = () => setOffline(true)
    window.addEventListener('online', check)
    window.addEventListener('offline', off)
    return () => { alive = false; clearInterval(t); window.removeEventListener('online', check); window.removeEventListener('offline', off) }
  }, [])
  return { sources, offline }
}

function SourcesMenu({ sources, offline }: { sources: SourceStatus[] | null; offline: boolean }) {
  const linked = sources?.filter((s) => s.linked).length ?? 0
  return (
    <details className="relative">
      <summary className="flex cursor-pointer list-none items-center gap-1.5 rounded-lg px-2 py-1 text-[13px] text-muted hover:bg-soft hover:text-ink [&::-webkit-details-marker]:hidden">
        <span className={cn('size-2 rounded-full', offline ? 'bg-danger' : sources ? 'bg-ok' : 'bg-line-2')} aria-hidden />
        <span className="hidden sm:inline">{offline ? 'Mất kết nối' : sources ? `Nguồn ${linked}/${sources.length}` : 'Đang kiểm tra…'}</span>
      </summary>
      {sources && (
        <div className="absolute right-0 z-20 mt-1 w-[min(340px,calc(100vw-24px))] rounded-xl border border-line bg-card p-3 text-[13px]">
          <p className="mb-2 font-semibold text-ink">Nguồn dữ liệu</p>
          <ul className="m-0 grid list-none gap-2 p-0">
            {sources.map((s) => (
              <li key={s.key} className="flex gap-2">
                <span className={cn('mt-1.5 size-2 flex-none rounded-full', s.linked ? 'bg-ok' : 'bg-line-2')} aria-hidden />
                <span><b className="text-ink">{s.label}</b><br /><span className="text-muted">{s.usedBy} · {s.detail}</span></span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </details>
  )
}

export function App() {
  // Vai và phạm vi chỉ giữ trong bộ nhớ: tải lại trang thì chọn lại (không lưu gì xuống trình duyệt)
  const [role, setRole] = useState<RoleKey | null>(null)
  const { runtime, ask, reset, empty } = useNurseRuntime(role)
  const [night, setNight] = useNightMode()
  const health = useHealth()
  const [drawer, setDrawer] = useState<DrawerTarget>(null)
  const [toast, setToast] = useState<string | null>(null)
  const [firstRun, setFirstRun] = useState(true)
  const [scope, setScope] = useState<Scope | null>(null)
  const [step, setStep] = useState<1 | 2 | 3>(1)
  const pickRole = (r: RoleKey) => { if (r !== role) { reset(); setFirstRun(true) } setRole(r); setStep(scope ? 3 : 2) }
  const pickScope = (s: Scope) => { setScope(s); setStep(3) }

  useEffect(() => { if (!toast) return; const t = setTimeout(() => setToast(null), 2600); return () => clearTimeout(t) }, [toast])
  const closeDrawer = useCallback(() => setDrawer(null), [])
  const ctx = useMemo(() => ({ ask: (q: string) => { void ask(q) }, onOpen: setDrawer, onToast: setToast }), [ask])
  const newChat = () => { reset(); setFirstRun(false) }

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <ChatCtx.Provider value={ctx}>
        <div className="flex h-dvh flex-col">
          <header className="topbar relative z-10 flex items-center gap-2 border-b border-line px-3 py-2 sm:px-4">
            <div className="flex min-w-0 flex-1 items-center gap-2.5">
              <span className="brand-mark"><Duck size={26} /></span>
              <div className="min-w-0 leading-tight">
                <div className="font-display text-[17px] font-bold tracking-tight">Care<span className="text-mint">Pulse</span></div>
                <div className="truncate text-[12px] text-muted">Trợ lý y lệnh và kế hoạch điều dưỡng · v1</div>
              </div>
            </div>
            <SourcesMenu sources={health.sources} offline={health.offline} />
            <Button variant="ghost" size="icon-sm" aria-label={night ? 'Tắt chế độ ca đêm' : 'Bật chế độ ca đêm'} title="Ca đêm" onClick={() => setNight(!night)}>{night ? <Sun /> : <Moon />}</Button>
            <Button variant="outline" size="sm" aria-label="Hỏi mới" onClick={newChat}><SquarePen /><span className="hidden sm:inline">Hỏi mới</span></Button>
          </header>

          <div className="flex items-center justify-center gap-1.5 bg-warn-soft px-4 py-1 text-[12.5px] font-medium text-warn">
            <FlaskConical className="size-3.5 shrink-0" aria-hidden />Dữ liệu minh họa<span className="hidden sm:inline"> · chưa duyệt, không dùng cho người bệnh thật</span>
          </div>
          <Stepper role={role} scope={scope} onStep={setStep} />

          {health.offline && (
            <div role="status" className="flex items-center gap-2 bg-danger-soft px-4 py-1.5 text-[13px] font-medium text-danger">
              <WifiOff className="size-4 shrink-0" />Mất kết nối tới trợ lý. Câu hỏi mới chưa gửi được; tạm tra cứu theo tài liệu giấy và hỏi trực tiếp bác sĩ.
            </div>
          )}

          <main className="flex min-h-0 flex-1 flex-col">
            {step === 1 || !role ? <div className="min-h-0 flex-1 overflow-y-auto"><RolePick value={role} onPick={pickRole} /></div>
              : step === 2 || !scope ? <div className="min-h-0 flex-1 overflow-y-auto"><ScopePick value={scope} onPick={pickScope} /></div>
              : <Thread firstRun={firstRun} empty={empty} role={roleOf(role)} />}
          </main>
        </div>
        <SourceDrawer target={drawer} onClose={closeDrawer} />
        {toast && <div role="status" className="fixed bottom-24 left-1/2 z-50 max-w-[calc(100%-32px)] -translate-x-1/2 rounded-xl bg-ink px-4 py-2.5 text-[14px] text-bg">{toast}</div>}
      </ChatCtx.Provider>
    </AssistantRuntimeProvider>
  )
}
