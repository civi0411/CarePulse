import { AssistantRuntimeProvider } from '@assistant-ui/react'
import { FlaskConical, Moon, RotateCcw, SquarePen, Sun, WifiOff } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Coach, DEMOS, HelpButton, HelpDialog, type CoachState, type Demo, type TourKey } from './chat/Help'
import { ChatCtx, Thread } from './chat/Thread'
import { ROLES, roleOf, type RoleKey } from './lib/roles'
import { SourceDrawer, type DrawerTarget } from './chat/SourceDrawer'
import { useNurseRuntime } from './chat/useNurseRuntime'
import { Duck } from './components/Decor'
import { Button } from './components/ui/button'
import { api, type SourceStatus } from './lib/api'
import { cn } from './lib/utils'
import { getActingRole, setActingRole, ward, type CaseListItem } from './lib/ward'
import { CaseContext } from './ward/AttachCase'
import { RoleCtx } from './ward/CaseAnswer'
import { CASE_PLACEHOLDER, caseActions } from './ward/ContextBar'

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))
const reduceMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches
const TOUR_QUESTION = DEMOS[0].question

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
  // Một màn hình duy nhất là chatbox. Vai và ca đang gắn chỉ giữ trong bộ nhớ (không lưu xuống trình duyệt).
  const [role, setRole] = useState<RoleKey>(getActingRole)
  const [caseId, setCaseId] = useState<string | null>(null)
  const [cases, setCases] = useState<CaseListItem[] | null>(null)
  const { runtime, ask, reset, empty, running } = useNurseRuntime(role, caseId)
  const [night, setNight] = useNightMode()
  const health = useHealth()
  const [drawer, setDrawer] = useState<DrawerTarget>(null)
  const [toast, setToast] = useState<string | null>(null)
  const [help, setHelp] = useState(false)
  const [coach, setCoach] = useState<CoachState | null>(null)
  const [demoPick, setDemoPick] = useState<string | null>(null)
  const [flash, setFlash] = useState(false)
  const demoRun = useRef(0)
  const busy = useRef(running)
  busy.current = running

  const refreshCases = useCallback(() => { ward.patients().then(setCases).catch(() => {}) }, [])
  useEffect(() => { refreshCases() }, [refreshCases])
  const current = cases?.find((c) => c.id === caseId) ?? null
  const chatRole = useMemo(() => {
    const base = roleOf(role)
    return current ? { ...base, examples: caseActions(role), placeholder: CASE_PLACEHOLDER, hello: `${current.label} đã gắn, cần gì?`, tools: { safety: false } } : base
  }, [role, current])

  // Đổi ngữ cảnh ca → hội thoại mới để không lẫn câu trả lời của ca khác
  const attach = (id: string | null) => { if (id !== caseId) reset(); setCaseId(id) }
  const stopDemo = () => { demoRun.current++; setCoach(null); setDemoPick(null); setFlash(false) }

  // ---- Mẫu hướng dẫn: app tự thao tác trên đúng giao diện người dùng sẽ dùng; trợ lý trả lời thật ----
  const alive = (run: number) => run === demoRun.current
  // Gõ từng chữ vào ô chat rồi gửi, chờ trợ lý trả lời xong
  const typeAndAsk = async (run: number, q: string) => {
    const composer = runtime.thread.composer
    await sleep(300)
    if (reduceMotion()) composer.setText(q)
    else {
      for (let i = 1; i <= q.length; i++) {
        if (!alive(run)) return false
        composer.setText(q.slice(0, i))
        await sleep(q.length > 60 ? 18 : 30)
      }
    }
    await sleep(450)
    if (!alive(run)) return false
    composer.send()
    await sleep(250)
    while (busy.current) { if (!alive(run)) return false; await sleep(150) }
    return alive(run)
  }

  const runDemo = async (d: Demo) => {
    const run = ++demoRun.current
    setHelp(false); setDrawer(null); reset(); setCaseId(d.caseId ?? null)
    setCoach({ mod: d.mod, title: d.title, text: 'app đang gõ câu hỏi mẫu vào ô chat…' })
    if (!(await typeAndAsk(run, d.question))) return
    setCoach({ mod: d.mod, title: d.title, text: d.after, done: true })
  }

  // "Cách dùng": từng bước hoặc cả 3 bước liền
  const runTour = async (keys: TourKey[]) => {
    const run = ++demoRun.current
    const total = keys.length
    setHelp(false); setDrawer(null)
    const say = (n: number, title: string, text: string, done = false) => setCoach({ mod: 1, title, text, n, total, done })
    for (const [i, k] of keys.entries()) {
      const n = i + 1
      if (k === 'ask' || (k === 'source' && !document.querySelector('.cite-sup'))) {
        reset(); setCaseId(null)
        say(n, 'Gõ câu hỏi', 'viết bằng lời thường rồi Enter. Không ghi họ tên, mã người bệnh.')
        if (!(await typeAndAsk(run, TOUR_QUESTION))) return
        if (k === 'ask') { say(n, 'Gõ câu hỏi', 'mỗi ý trả lời có số nguồn [1] đi kèm.', n === total); await sleep(1800) }
      }
      if (k === 'source') {
        say(n, 'Mở nguồn', 'bấm số [1] để mở đúng mục trong tài liệu gốc.')
        await sleep(1000)
        if (!alive(run)) return
        document.querySelector<HTMLButtonElement>('.cite-sup')?.click()
        if (n < total) { await sleep(2600); if (!alive(run)) return; setDrawer(null) }
        else say(n, 'Mở nguồn', 'tài liệu mở đúng mục, có mã, phiên bản, trang. Đóng ngăn để hỏi tiếp.', true)
      }
      if (k === 'case') {
        say(n, 'Gắn ca', 'bấm "Gắn ca bệnh" rồi chọn ca cần làm việc.')
        reset(); setCaseId(null)
        await sleep(500)
        setDemoPick('ca-01')
        await sleep(1600)
        if (!alive(run)) return
        setDemoPick(null); setCaseId('ca-01'); setFlash(true)
        say(n, 'Gắn ca', 'lối tắt theo ca hiện trên ô chat (soát thuốc, phiếu y lệnh…). Bấm × để bỏ ca.', true)
        await sleep(2600)
        setFlash(false)
      }
      if (!alive(run)) return
    }
  }

  const resetDemo = async () => {
    if (!window.confirm('Khôi phục dữ liệu minh họa gốc? Mọi xác nhận, sửa, kế hoạch trong phiên thử sẽ mất.')) return
    await ward.reset().catch(() => {})
    reset()
    refreshCases()
    setToast('Đã khôi phục dữ liệu minh họa')
  }

  useEffect(() => { if (!toast) return; const t = setTimeout(() => setToast(null), 2600); return () => clearTimeout(t) }, [toast])
  const closeDrawer = useCallback(() => setDrawer(null), [])
  const ctx = useMemo(() => ({ ask: (q: string, task?: string) => { void ask(q, task) }, onOpen: setDrawer, onToast: setToast, onHelp: () => setHelp(true) }), [ask])
  const newChat = () => { stopDemo(); reset() }

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <ChatCtx.Provider value={ctx}>
        <div className="flex h-dvh flex-col">
          <header className="topbar relative z-10 flex items-center gap-2 border-b border-line px-3 py-2 sm:px-4">
            <div className="flex min-w-0 flex-1 items-center gap-2.5">
              <span className="brand-mark"><Duck size={26} /></span>
              <div className="hidden min-w-0 leading-tight sm:block">
                <div className="font-display text-[17px] font-bold tracking-tight">Care<span className="text-mint">Pulse</span></div>
                <div className="truncate text-[12px] text-muted">Trợ lý y lệnh và kế hoạch điều dưỡng</div>
              </div>
            </div>
            <label className="flex items-center gap-1.5 text-[13px] text-muted">
              <span className="hidden md:inline">Vai</span>
              <select className="field max-w-[160px] font-semibold text-ink sm:max-w-none" value={role} onChange={(e) => { const r = e.target.value as RoleKey; setActingRole(r); setRole(r) }} aria-label="Vai đang dùng">
                {ROLES.map((r) => <option key={r.key} value={r.key}>{r.label}</option>)}
              </select>
            </label>
            <SourcesMenu sources={health.sources} offline={health.offline} />
            {caseId && <Button variant="ghost" size="icon-sm" aria-label="Khôi phục dữ liệu minh họa" title="Khôi phục dữ liệu minh họa" onClick={resetDemo}><RotateCcw /></Button>}
            <Button variant="ghost" size="icon-sm" aria-label={night ? 'Tắt chế độ ca đêm' : 'Bật chế độ ca đêm'} title="Ca đêm" onClick={() => setNight(!night)}>{night ? <Sun /> : <Moon />}</Button>
            <Button variant="outline" size="sm" aria-label="Hỏi mới" onClick={newChat}><SquarePen /><span className="hidden sm:inline">Hỏi mới</span></Button>
          </header>

          <div className="flex items-center justify-center gap-1.5 bg-warn-soft px-4 py-1 text-[12.5px] font-medium text-warn">
            <FlaskConical className="size-3.5 shrink-0" aria-hidden />Dữ liệu minh họa<span className="hidden sm:inline"> · chưa duyệt, không dùng cho người bệnh thật</span>
          </div>

          {health.offline && (
            <div role="status" className="flex items-center gap-2 bg-danger-soft px-4 py-1.5 text-[13px] font-medium text-danger">
              <WifiOff className="size-4 shrink-0" />Mất kết nối tới trợ lý. Câu hỏi mới chưa gửi được; tạm tra cứu theo tài liệu giấy và hỏi trực tiếp bác sĩ.
            </div>
          )}

          <main className="flex min-h-0 flex-1 flex-col">
            <RoleCtx.Provider value={role}>
              <Thread empty={empty} role={chatRole} context={<>
                {coach && <Coach c={coach} onClose={stopDemo} />}
                <CaseContext cases={cases} current={current} role={role} showActions onAttach={attach} onClear={() => attach(null)} onAsk={(q) => { void ask(q) }} demoPick={demoPick} flash={flash} />
              </>} />
            </RoleCtx.Provider>
          </main>
        </div>
        <HelpButton onClick={() => setHelp(true)} pulse={empty && !coach} />
        <HelpDialog open={help} onClose={() => setHelp(false)} onDemo={(d) => { void runDemo(d) }} onTour={(k) => { void runTour(k) }} />
        <SourceDrawer target={drawer} onClose={closeDrawer} />
        {toast && <div role="status" className="fixed bottom-24 left-1/2 z-50 max-w-[calc(100%-32px)] -translate-x-1/2 rounded-xl bg-ink px-4 py-2.5 text-[14px] text-bg">{toast}</div>}
      </ChatCtx.Provider>
    </AssistantRuntimeProvider>
  )
}
