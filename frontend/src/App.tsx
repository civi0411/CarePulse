import { AssistantRuntimeProvider } from '@assistant-ui/react'
import { Moon, RotateCcw, Settings, ShieldAlert, Sun, WifiOff } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { answerLabel } from './chat/renderers'
import { SourceDrawer, type DrawerTarget } from './chat/SourceDrawer'
import { ChatCtx, Thread } from './chat/Thread'
import { useAssistantRuntime, type BotMsg } from './chat/useAssistantRuntime'
import { Duck } from './components/Decor'
import { ErrorBoundary } from './components/ErrorBoundary'
import { Button } from './components/ui/button'
import { SlideDrawer, StatusBadge } from './components/ui/clinical'
import { clearSession, logSession } from './lib/activity'
import { api, type SourceStatus } from './lib/api'
import { ROLES, roleOf, type RoleKey } from './lib/roles'
import { cn } from './lib/utils'
import { getActingRole, setActingRole, ward, type CaseListItem } from './lib/ward'
import { PatientPicker } from './pages/PatientPicker'
import { PatientWorkspace } from './pages/PatientWorkspace'
import { VisitPage } from './voice/VisitPage'
import { CASE_PLACEHOLDER, caseActions } from './ward/actions'
import { KillSwitchModal } from './ward/KillSwitchModal'
import { onSheet } from './ward/live'
import type { WorkTab } from './ward/tabs'

function useNightMode() {
  const [night, setNight] = useState(() => { try { return localStorage.getItem('theme') === 'dark' } catch { return false } })
  useEffect(() => {
    document.documentElement.classList.toggle('dark', night)
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', night ? '#0b111a' : '#f8fafc')
    try { localStorage.setItem('theme', night ? 'dark' : 'light') } catch { /* chế độ riêng tư */ }
  }, [night])
  return [night, setNight] as const
}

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

function useDismissMenu(ref: React.RefObject<HTMLDivElement | null>, open: boolean, onClose: () => void) {
  useEffect(() => {
    if (!open) return
    const onDown = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) onClose() }
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    return () => { document.removeEventListener('mousedown', onDown); document.removeEventListener('keydown', onKey) }
  }, [ref, open, onClose])
}

function SourcesMenu({ sources, offline }: { sources: SourceStatus[] | null; offline: boolean }) {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  useDismissMenu(ref, open, () => setOpen(false))
  const linked = sources?.filter((s) => s.linked).length ?? 0
  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="flex cursor-pointer items-center gap-1.5 rounded-lg px-2 py-1 text-[12px] text-muted hover:bg-soft hover:text-ink"
      >
        <span className={cn('size-2 rounded-full', offline ? 'bg-danger' : sources ? 'bg-ok' : 'bg-line-2')} aria-hidden />
        <span className="hidden sm:inline tabular-nums">{offline ? 'Mất kết nối' : sources ? `Nguồn ${linked}/${sources.length}` : 'Đang kiểm tra…'}</span>
      </button>
      {open && sources && (
        <div className="absolute right-0 z-30 mt-1 w-[min(340px,calc(100vw-24px))] rounded-xl border border-line bg-card p-3 text-[13px] shadow-lg">
          <p className="mb-2 font-semibold text-ink">Nguồn tri thức kết nối</p>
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
    </div>
  )
}

function SystemAdminMenu({ onOpenKillSwitch, onRequestReset }: { onOpenKillSwitch: () => void; onRequestReset: () => void }) {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  useDismissMenu(ref, open, () => setOpen(false))
  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="flex cursor-pointer items-center gap-1 rounded-lg border border-line bg-card px-2.5 py-1.5 text-[12px] font-medium text-ink-2 hover:bg-soft"
        title="Cài đặt hệ thống & An toàn"
      >
        <Settings className="size-3.5 text-muted" />
        <span className="hidden md:inline">Hệ thống</span>
      </button>
      {open && (
        <div className="absolute right-0 z-30 mt-1 w-60 rounded-xl border border-line bg-card p-1.5 text-[13px] shadow-lg">
          <button
            type="button"
            onClick={() => { setOpen(false); onOpenKillSwitch() }}
            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-ink hover:bg-soft cursor-pointer"
          >
            <ShieldAlert className="size-4 text-danger" />
            <span>Công tắc An toàn (Quản trị)</span>
          </button>
          <button
            type="button"
            onClick={() => { setOpen(false); onRequestReset() }}
            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-ink hover:bg-soft cursor-pointer"
          >
            <RotateCcw className="size-4 text-muted" />
            <span>Nạp lại dữ liệu mẫu gốc</span>
          </button>
        </div>
      )}
    </div>
  )
}

const CHAT_SCOPES: { key: RoleKey; label: string }[] = [
  { key: 'supervisor', label: 'Tự động' },
  { key: 'doctor_order', label: 'Chẩn đoán' },
  { key: 'doctor_drug', label: 'Thuốc & DDI' },
  { key: 'nurse', label: 'Điều dưỡng' },
]

const CASE_CHAT_SHORTCUTS = [
  { label: 'Tóm tắt ca', prompt: 'Tóm tắt ca' },
  { label: 'Chẩn đoán DDx', prompt: 'Đánh giá chẩn đoán và phân tầng nguy cơ' },
  { label: 'Soát DDI & Thận', prompt: 'Soát an toàn thuốc và eGFR ca này' },
  { label: 'Kế hoạch NANDA', prompt: 'Lập kế hoạch chăm sóc NANDA/NIC cho ca này' },
]

type View = { page: 'pick' } | { page: 'case'; cid: string } | { page: 'visit' }

export function App() {
  const [role, setRoleState] = useState<RoleKey>(() => getActingRole())
  const [chatScope, setChatScope] = useState<RoleKey>(() => getActingRole())
  const [view, setView] = useState<View>({ page: 'pick' })
  const [tab, setTab] = useState<WorkTab | null>(null)
  const [cases, setCases] = useState<CaseListItem[] | null>(null)
  const [casesErr, setCasesErr] = useState<string | null>(null)
  const caseId = view.page === 'case' ? view.cid : null
  const [aiOpen, setAiOpen] = useState(false)
  const [night, setNight] = useNightMode()
  const health = useHealth()
  const [drawer, setDrawer] = useState<DrawerTarget>(null)
  const [toast, setToast] = useState<string | null>(null)
  const [killSwitchOpen, setKillSwitchOpen] = useState(false)
  const [resetConfirmOpen, setResetConfirmOpen] = useState(false)
  const [resettingDemo, setResettingDemo] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)

  const changeRole = useCallback((next: RoleKey) => {
    setActingRole(next)
    setRoleState(next)
    setChatScope(next)
    setReloadKey((k) => k + 1)
  }, [])

  const refreshCases = useCallback(() => {
    setCasesErr(null)
    ward.patients()
      .then((list) => {
        setCases(list)
        setCasesErr(null)
      })
      .catch((e) => {
        setCasesErr(e instanceof Error ? e.message : 'Không tải được danh sách người bệnh từ máy chủ')
      })
  }, [])
  useEffect(() => {
    refreshCases()
    return onSheet(() => { if (viewRef.current.page === 'pick') refreshCases() })
  }, [refreshCases])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setAiOpen((o) => !o)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const scopeRef = useRef(chatScope)
  scopeRef.current = chatScope
  const onAnswer = useCallback((m: BotMsg, cid: string | null) => {
    if (!cid) return
    const label = answerLabel(m)
    if (label) logSession(cid, label, roleOf(scopeRef.current).label)
  }, [])
  const convKey = caseId ? `${caseId}|workspace` : 'general'
  const { runtime, ask, resetAll, empty } = useAssistantRuntime(chatScope, caseId, onAnswer, convKey)

  const pushed = useRef(false)
  const viewRef = useRef(view)
  viewRef.current = view
  const go = useCallback((v: View) => {
    if (viewRef.current.page === 'pick' && v.page !== 'pick' && !pushed.current) { window.history.pushState({ carepulse: 1 }, ''); pushed.current = true }
    setView(v)
    if (v.page === 'case') { setTab(null); refreshCases() }
    if (v.page === 'pick') refreshCases()
  }, [refreshCases])
  const back = useCallback(() => { if (pushed.current) window.history.back(); else go({ page: 'pick' }) }, [go])
  useEffect(() => {
    const onPop = () => { pushed.current = false; setView({ page: 'pick' }); refreshCases() }
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [refreshCases])

  const current = cases?.find((c) => c.id === caseId) ?? null
  const chatRole = useMemo(() => {
    const base = roleOf(chatScope)
    return current ? { ...base, examples: caseActions(chatScope), placeholder: CASE_PLACEHOLDER, hello: `Hỏi nhanh về ${current.label} · ${current.patientId}`, tools: { safety: false } } : base
  }, [chatScope, current])

  const confirmResetDemo = async () => {
    setResettingDemo(true)
    try {
      await ward.reset()
      resetAll(); clearSession(); refreshCases(); setReloadKey((k) => k + 1)
      setResetConfirmOpen(false)
      setToast('Đã nạp lại dữ liệu mẫu gốc')
    } catch (e) {
      setToast(e instanceof Error ? e.message : 'Không thể nạp lại dữ liệu mẫu')
    } finally {
      setResettingDemo(false)
    }
  }

  useEffect(() => { if (!toast) return; const t = setTimeout(() => setToast(null), 2600); return () => clearTimeout(t) }, [toast])
  const closeDrawer = useCallback(() => setDrawer(null), [])
  const ctx = useMemo(() => ({ ask: (q: string, task?: string) => { void ask(q, task) }, onOpen: setDrawer, onToast: setToast, fill: (q: string) => runtime.thread.composer.setText(q) }), [ask, runtime])

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <ChatCtx.Provider value={ctx}>
        <div className="flex h-dvh flex-col bg-bg">
          <header className="topbar relative z-20 flex h-[52px] shrink-0 items-center justify-between gap-3 border-b border-line px-3 sm:px-5">
            <div className="flex min-w-0 items-center gap-2.5">
              <button
                type="button"
                onClick={() => view.page !== 'pick' && back()}
                className={cn('flex min-w-0 items-center gap-2 text-left', view.page !== 'pick' && 'cursor-pointer hover:opacity-80')}
                aria-label="ClinLoop, về Bảng Điều phối Khoa Phòng"
              >
                <span className="brand-mark shrink-0">
                  <Duck size={26} />
                </span>
                <span className="font-display text-[16px] font-bold tracking-tight text-ink">
                  Clin<span className="text-mint">Loop</span>
                </span>
              </button>
              <span className="hidden sm:inline text-line-2">/</span>
              <span className="hidden sm:inline truncate text-[13px] font-medium text-muted">
                {current ? `${current.room} ${current.bed} · ${current.label}` : view.page === 'visit' ? 'Phòng khám Ngoại TK – Cột sống · Khám bằng giọng nói' : 'Điều phối Lâm sàng Khoa phòng'}
              </span>
              <StatusBadge tone="neutral" className="hidden lg:inline-flex !text-[11px]">
                Dữ liệu mô phỏng
              </StatusBadge>
            </div>

            <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
              <label className="sr-only" htmlFor="role-switcher">Vai trò thao tác</label>
              <select
                id="role-switcher"
                aria-label="Vai trò thao tác"
                value={role}
                onChange={(e) => changeRole(e.target.value as RoleKey)}
                className="h-8 rounded-lg border border-line-2 bg-card px-2 text-[12px] font-medium text-ink outline-none focus:border-sky cursor-pointer"
              >
                {ROLES.map((r) => (
                  <option key={r.key} value={r.key}>{r.short}</option>
                ))}
              </select>
              <SourcesMenu sources={health.sources} offline={health.offline} />
              <Button
                size="sm"
                variant={aiOpen ? 'default' : 'outline'}
                onClick={() => setAiOpen((o) => !o)}
                className={cn(!aiOpen && 'border-sky/30 bg-sky-soft/70 text-ink hover:bg-sky-soft')}
              >
                <Duck size={18} />
                <span>Trợ lý AI</span>
                <kbd className="hidden md:inline rounded border border-current/20 px-1 text-[10px] font-mono opacity-75">⌘K</kbd>
              </Button>
              <Button variant="ghost" size="icon-sm" aria-label={night ? 'Tắt chế độ ca đêm' : 'Bật chế độ ca đêm'} title="Chế độ ca đêm" onClick={() => setNight(!night)}>
                {night ? <Sun className="size-4" /> : <Moon className="size-4" />}
              </Button>
              <SystemAdminMenu onOpenKillSwitch={() => setKillSwitchOpen(true)} onRequestReset={() => setResetConfirmOpen(true)} />
            </div>
          </header>

          {health.offline && (
            <div role="status" className="flex items-center gap-2 border-b border-danger/20 bg-danger-soft px-4 py-1.5 text-[12.5px] font-medium text-danger">
              <WifiOff className="size-4 shrink-0" />Mất kết nối tới máy chủ. Tạm thời tra cứu theo quy trình giấy của khoa phòng.
            </div>
          )}

          <main className="flex min-h-0 flex-1 flex-col">
            <ErrorBoundary>
              {view.page === 'pick' && (
                <PatientPicker
                  cases={cases}
                  error={casesErr}
                  onRetry={refreshCases}
                  role={role}
                  onOpen={(cid) => go({ page: 'case', cid })}
                  onOpenVisit={() => go({ page: 'visit' })}
                />
              )}
              {view.page === 'visit' && <VisitPage onBack={back} />}
              {view.page === 'case' && (
                <PatientWorkspace
                  key={reloadKey}
                  cid={view.cid}
                  cases={cases}
                  role={role}
                  tab={tab}
                  setTab={setTab}
                  onBack={back}
                  onSwitch={(cid) => go({ page: 'case', cid })}
                  onToast={setToast}
                  onOpenAi={() => setAiOpen(true)}
                />
              )}
            </ErrorBoundary>
          </main>
        </div>

        <SlideDrawer
          open={aiOpen}
          onClose={() => setAiOpen(false)}
          side="right"
          title={
            <>
              <span className="grid size-6 shrink-0 place-items-center rounded-md bg-sky-soft border border-sky/30 text-ink">
                <Duck size={18} />
              </span>
              <span className="truncate">{current ? `Trợ lý AI · ${current.label}` : 'Trợ lý AI Lâm sàng Toàn viện'}</span>
            </>
          }
        >
          <div className="flex flex-wrap items-center gap-1.5 border-b border-line bg-paper px-3 py-2 shrink-0">
            <span className="text-[11px] font-medium text-muted mr-0.5">Phạm vi:</span>
            {CHAT_SCOPES.map((sc) => (
              <button
                key={sc.key}
                type="button"
                onClick={() => setChatScope(sc.key)}
                className={cn(
                  'rounded-full border px-2.5 py-0.5 text-[11.5px] font-medium cursor-pointer transition-colors',
                  chatScope === sc.key ? 'border-sky bg-sky text-white' : 'border-line bg-card text-ink-2 hover:bg-soft',
                )}
              >
                {sc.label}
              </button>
            ))}
          </div>

          {current && (
            <div className="flex flex-wrap gap-1.5 border-b border-line bg-soft/50 px-3 py-2 shrink-0">
              {CASE_CHAT_SHORTCUTS.map((sc) => (
                <button
                  key={sc.label}
                  type="button"
                  onClick={() => void ask(sc.prompt)}
                  className="rounded-full border border-line bg-card px-2.5 py-1 text-[11.5px] font-medium text-ink-2 hover:border-sky hover:text-sky-ink cursor-pointer"
                >
                  {sc.label}
                </button>
              ))}
            </div>
          )}

          <div className="min-h-0 flex-1 overflow-hidden flex flex-col">
            <Thread compact empty={empty} role={chatRole} />
          </div>
        </SlideDrawer>

        <SourceDrawer target={drawer} onClose={closeDrawer} />
        {killSwitchOpen && (
          <KillSwitchModal
            open={killSwitchOpen}
            onClose={() => setKillSwitchOpen(false)}
            onToast={setToast}
          />
        )}
        {resetConfirmOpen && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-xs p-4" onClick={(e) => { if (e.target === e.currentTarget && !resettingDemo) setResetConfirmOpen(false) }}>
            <div role="dialog" aria-modal="true" aria-labelledby="reset-demo-title" className="w-full max-w-md rounded-xl border border-line bg-card p-5 shadow-2xl">
              <h3 id="reset-demo-title" className="m-0 font-display text-[16px] font-bold text-ink">Nạp lại dữ liệu mẫu gốc?</h3>
              <p className="m-0 mt-2 text-[13.5px] text-ink-2 leading-relaxed">
                Mọi thao tác ký duyệt, sinh hiệu, hoãn cữ và y lệnh thử nghiệm trong phiên sẽ trở về trạng thái ban đầu (nhật ký sự kiện kiểm toán vẫn được giữ nguyên).
              </p>
              <div className="mt-4 flex justify-end gap-2">
                <Button variant="outline" size="sm" disabled={resettingDemo} onClick={() => setResetConfirmOpen(false)}>Hủy</Button>
                <Button size="sm" disabled={resettingDemo} onClick={() => void confirmResetDemo()}>
                  {resettingDemo ? 'Đang nạp lại...' : 'Xác nhận nạp lại'}
                </Button>
              </div>
            </div>
          </div>
        )}
        {toast && <div role="status" className="fixed bottom-6 left-1/2 z-50 max-w-[calc(100%-32px)] -translate-x-1/2 rounded-lg bg-ink px-4 py-2 text-[13.5px] font-medium text-bg shadow-lg">{toast}</div>}
      </ChatCtx.Provider>
    </AssistantRuntimeProvider>
  )
}
