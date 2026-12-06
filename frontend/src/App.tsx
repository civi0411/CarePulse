import { AssistantRuntimeProvider } from '@assistant-ui/react'
import {
  BedDouble,
  Mic,
  Moon,
  Network,
  Pill,
  RotateCcw,
  Settings,
  ShieldAlert,
  Sun,
  WifiOff,
} from 'lucide-react'
import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { answerLabel } from './chat/renderers'
import { SourceDrawer, type DrawerTarget } from './chat/SourceDrawer'
import { ChatCtx, Thread } from './chat/Thread'
import { useAssistantRuntime, type BotMsg } from './chat/useAssistantRuntime'
import { Duck } from './components/Decor'
import { ErrorBoundary } from './components/ErrorBoundary'
import { Button } from './components/ui/button'
import { SlideDrawer } from './components/ui/clinical'
import { pharmacyQueueGateway } from './infrastructure/gateways/pharmacyQueueGateway'
import { clearSession, logSession } from './lib/activity'
import { api, type SourceStatus } from './lib/api'
import { ROLES, roleOf, type RoleKey } from './lib/roles'
import { cn } from './lib/utils'
import { getActingRole, setActingRole, ward, type CaseListItem } from './lib/ward'
import { PatientPicker } from './pages/PatientPicker'
import { PatientWorkspace } from './pages/PatientWorkspace'
import { AccessibleDialog } from './presentation/design-system/AccessibleDialog'
import { VisitPage } from './voice/VisitPage'
import { CASE_PLACEHOLDER, caseActions } from './ward/actions'
import { WorkspaceCtx } from './ward/CaseAnswer'
import { KillSwitchModal } from './ward/KillSwitchModal'
import { onSheet } from './ward/live'
import type { WorkTab } from './ward/tabs'

const PharmacyQueuePage = lazy(() =>
  import('./presentation/features/pharmacy/PharmacyQueuePage').then((m) => ({
    default: m.PharmacyQueuePage,
  })),
)
const KnowledgeArchitecturePage = lazy(() =>
  import('./presentation/features/knowledge/KnowledgeArchitecturePage').then((m) => ({
    default: m.KnowledgeArchitecturePage,
  })),
)

function useNightMode() {
  const [night, setNight] = useState(() => {
    try {
      return localStorage.getItem('theme') === 'dark'
    } catch {
      return false
    }
  })
  useEffect(() => {
    document.documentElement.classList.toggle('dark', night)
    document
      .querySelector('meta[name="theme-color"]')
      ?.setAttribute('content', night ? '#0b111a' : '#f8fafc')
    try {
      localStorage.setItem('theme', night ? 'dark' : 'light')
    } catch {
      /* chế độ riêng tư */
    }
  }, [night])
  return [night, setNight] as const
}

function useHealth() {
  const [sources, setSources] = useState<SourceStatus[] | null>(null)
  const [offline, setOffline] = useState(false)
  useEffect(() => {
    let alive = true
    const check = () =>
      api
        .status()
        .then((r) => {
          if (alive) {
            setSources(r.sources)
            setOffline(false)
          }
        })
        .catch(() => {
          if (alive) setOffline(true)
        })
    check()
    const t = setInterval(check, 30_000)
    const off = () => setOffline(true)
    window.addEventListener('online', check)
    window.addEventListener('offline', off)
    return () => {
      alive = false
      clearInterval(t)
      window.removeEventListener('online', check)
      window.removeEventListener('offline', off)
    }
  }, [])
  return { sources, offline }
}

function useDismissMenu(
  ref: React.RefObject<HTMLDivElement | null>,
  open: boolean,
  onClose: () => void,
) {
  useEffect(() => {
    if (!open) return
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) onClose()
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey)
    }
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
        <span
          className={cn(
            'size-2 rounded-full',
            offline ? 'bg-danger' : sources ? 'bg-ok' : 'bg-line-2',
          )}
          aria-hidden
        />
        <span className="hidden xl:inline tabular-nums">
          {offline ? 'Mất kết nối' : sources ? `Nguồn ${linked}/${sources.length}` : 'Đang kiểm tra…'}
        </span>
      </button>
      {open && sources && (
        <div className="absolute right-0 z-30 mt-1 w-[min(340px,calc(100vw-24px))] rounded-xl border border-line bg-card p-3 text-[13px] shadow-lg">
          <p className="mb-2 font-semibold text-ink">Nguồn tri thức kết nối</p>
          <ul className="m-0 grid list-none gap-2 p-0">
            {sources.map((s) => (
              <li key={s.key} className="flex gap-2">
                <span
                  className={cn(
                    'mt-1.5 size-2 flex-none rounded-full',
                    s.linked ? 'bg-ok' : 'bg-line-2',
                  )}
                  aria-hidden
                />
                <span>
                  <b className="text-ink">{s.label}</b>
                  <br />
                  <span className="text-muted">
                    {s.usedBy} · {s.detail}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

function SystemAdminMenu({
  onOpenKillSwitch,
  onRequestReset,
}: {
  onOpenKillSwitch: () => void
  onRequestReset: () => void
}) {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  useDismissMenu(ref, open, () => setOpen(false))
  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="flex cursor-pointer items-center gap-1 rounded-lg border border-line bg-card px-2 py-1.5 text-[12px] font-medium text-ink-2 hover:bg-soft"
        title="Cài đặt hệ thống & An toàn"
        aria-label="Cài đặt hệ thống & An toàn"
      >
        <Settings className="size-3.5 text-muted" />
        <span className="hidden xl:inline">Hệ thống</span>
      </button>
      {open && (
        <div className="absolute right-0 z-30 mt-1 w-60 rounded-xl border border-line bg-card p-1.5 text-[13px] shadow-lg">
          <button
            type="button"
            onClick={() => {
              setOpen(false)
              onOpenKillSwitch()
            }}
            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-ink hover:bg-soft cursor-pointer"
          >
            <ShieldAlert className="size-4 text-danger" />
            <span>Công tắc An toàn (Quản trị)</span>
          </button>
          <button
            type="button"
            onClick={() => {
              setOpen(false)
              onRequestReset()
            }}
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

type View =
  | { page: 'pick' }
  | { page: 'case'; cid: string }
  | { page: 'pharmacy' }
  | { page: 'visit' }
  | { page: 'knowledge' }

function parseHashRoute(): { view: View; tab: WorkTab | null } {
  const raw = window.location.hash.replace(/^#\/?/, '')
  if (!raw || raw === 'ward') return { view: { page: 'pick' }, tab: null }
  if (raw === 'pharmacy' || raw === 'pharmacist') return { view: { page: 'pharmacy' }, tab: null }
  if (raw === 'outpatient/voice' || raw === 'visit') return { view: { page: 'visit' }, tab: null }
  if (raw === 'knowledge' || raw === 'kg') return { view: { page: 'knowledge' }, tab: null }
  const m = raw.match(/^ward\/([^/]+)(?:\/(overview|orders|nursing|history))?$/)
  if (m) {
    return {
      view: { page: 'case', cid: decodeURIComponent(m[1]) },
      tab: (m[2] as WorkTab | undefined) ?? null,
    }
  }
  return { view: { page: 'pick' }, tab: null }
}

function writeHashRoute(v: View, t: WorkTab | null) {
  const target =
    v.page === 'pick'
      ? '#/ward'
      : v.page === 'pharmacy'
        ? '#/pharmacy'
        : v.page === 'visit'
          ? '#/outpatient/voice'
          : v.page === 'knowledge'
            ? '#/knowledge'
            : `#/ward/${encodeURIComponent(v.cid)}${t ? `/${t}` : ''}`
  if (window.location.hash !== target) window.history.replaceState(null, '', target)
}

export function App() {
  const initialRoute = useMemo(() => parseHashRoute(), [])
  const [role, setRoleState] = useState<RoleKey>(() => getActingRole())
  const [chatScope, setChatScope] = useState<RoleKey>(() => getActingRole())
  const [view, setView] = useState<View>(initialRoute.view)
  const [tab, setTabState] = useState<WorkTab | null>(initialRoute.tab)
  const [cases, setCases] = useState<CaseListItem[] | null>(null)
  const [casesErr, setCasesErr] = useState<string | null>(null)
  const [pharmPendingCount, setPharmPendingCount] = useState<number>(0)
  const caseId = view.page === 'case' ? view.cid : null
  const [aiOpen, setAiOpen] = useState(false)
  const [night, setNight] = useNightMode()
  const health = useHealth()
  const [drawer, setDrawer] = useState<DrawerTarget>(null)
  const [toast, setToast] = useState<string | null>(null)
  const [killSwitchOpen, setKillSwitchOpen] = useState(false)
  const [resetConfirmOpen, setResetConfirmOpen] = useState(false)
  const [resettingDemo, setResettingDemo] = useState(false)

  const setTab = useCallback(
    (next: WorkTab | null) => {
      setTabState(next)
      if (view.page === 'case') writeHashRoute(view, next)
    },
    [view],
  )

  const refreshPharmBadge = useCallback(() => {
    pharmacyQueueGateway
      .listExceptions('PENDING_REVIEW')
      .then((res) => setPharmPendingCount(res.pending_count ?? 0))
      .catch(() => {})
  }, [])

  const refreshCases = useCallback(() => {
    setCasesErr(null)
    ward
      .patients()
      .then((list) => {
        setCases(list)
        setCasesErr(null)
      })
      .catch((e) => {
        setCasesErr(
          e instanceof Error ? e.message : 'Không tải được danh sách người bệnh từ máy chủ',
        )
      })
    refreshPharmBadge()
  }, [refreshPharmBadge])

  const viewRef = useRef(view)
  viewRef.current = view
  useEffect(() => {
    refreshCases()
    return onSheet(() => {
      if (viewRef.current.page === 'pick' || viewRef.current.page === 'pharmacy') refreshCases()
    })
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

  const go = useCallback(
    (v: View, initialTab: WorkTab | null = null) => {
      setView(v)
      setTabState(v.page === 'case' ? initialTab : null)
      writeHashRoute(v, v.page === 'case' ? initialTab : null)
      if (v.page === 'pick' || v.page === 'case' || v.page === 'pharmacy') {
        refreshCases()
      }
    },
    [refreshCases],
  )

  const changeRole = useCallback(
    (next: RoleKey) => {
      setActingRole(next)
      setRoleState(next)
      setChatScope(next)
      if (next === 'doctor_drug' && viewRef.current.page === 'pick') {
        go({ page: 'pharmacy' })
      } else if (next !== 'doctor_drug' && viewRef.current.page === 'pharmacy') {
        go({ page: 'pick' })
      }
    },
    [go],
  )

  const back = useCallback(() => go({ page: 'pick' }), [go])
  useEffect(() => {
    const onHash = () => {
      const parsed = parseHashRoute()
      setView(parsed.view)
      setTabState(parsed.tab)
    }
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])
  const workspaceNav = useMemo(
    () => ({
      openTab: (t: WorkTab) => {
        setTab(t)
        setAiOpen(false)
      },
    }),
    [setTab],
  )

  const current = cases?.find((c) => c.id === caseId) ?? null
  const blockedCount = useMemo(
    () => (cases ?? []).filter((c) => c.orders.blocked > 0).length,
    [cases],
  )

  const chatRole = useMemo(() => {
    const base = roleOf(chatScope)
    return current
      ? {
          ...base,
          examples: caseActions(chatScope),
          placeholder: CASE_PLACEHOLDER,
          hello: `Hỏi nhanh về ${current.label} · ${current.patientId}`,
          tools: { safety: false },
        }
      : base
  }, [chatScope, current])

  const confirmResetDemo = async () => {
    setResettingDemo(true)
    try {
      await ward.reset()
      resetAll()
      clearSession()
      refreshCases()
      go({ page: 'pick' })
      setResetConfirmOpen(false)
      setToast('Đã nạp lại dữ liệu mẫu gốc')
    } catch (e) {
      setToast(e instanceof Error ? e.message : 'Không thể nạp lại dữ liệu mẫu')
    } finally {
      setResettingDemo(false)
    }
  }

  useEffect(() => {
    if (!toast) return
    const t = setTimeout(() => setToast(null), 2600)
    return () => clearTimeout(t)
  }, [toast])
  const closeDrawer = useCallback(() => setDrawer(null), [])
  const ctx = useMemo(
    () => ({
      ask: (q: string, task?: string) => {
        void ask(q, task)
      },
      onOpen: setDrawer,
      onToast: setToast,
      fill: (q: string) => runtime.thread.composer.setText(q),
    }),
    [ask, runtime],
  )

  const navItems = [
    {
      key: 'ward',
      label: 'Nội trú',
      icon: BedDouble,
      active: view.page === 'pick' || view.page === 'case',
      badge: blockedCount > 0 ? blockedCount : undefined,
      badgeTone: 'danger' as const,
      onClick: () => go({ page: 'pick' }),
    },
    {
      key: 'pharmacy',
      label: 'Dược NĐ 131',
      icon: Pill,
      active: view.page === 'pharmacy',
      badge: pharmPendingCount > 0 ? pharmPendingCount : undefined,
      badgeTone: 'warn' as const,
      onClick: () => go({ page: 'pharmacy' }),
    },
    {
      key: 'visit',
      label: 'Khám Giọng nói',
      icon: Mic,
      active: view.page === 'visit',
      onClick: () => go({ page: 'visit' }),
    },
    {
      key: 'knowledge',
      label: 'Tri thức KG',
      icon: Network,
      active: view.page === 'knowledge',
      onClick: () => go({ page: 'knowledge' }),
    },
  ]

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <WorkspaceCtx.Provider value={workspaceNav}>
        <ChatCtx.Provider value={ctx}>
          <div className="flex h-dvh flex-col bg-bg">
            <header className="topbar relative z-20 flex min-h-[52px] shrink-0 flex-wrap items-center justify-between gap-2 border-b border-line px-3 py-1.5 sm:px-5">
              {/* Cụm thương hiệu + Ngữ cảnh */}
              <div className="flex min-w-0 items-center gap-2.5">
                <button
                  type="button"
                  onClick={() => view.page !== 'pick' && back()}
                  className={cn(
                    'flex min-w-0 items-center gap-2 text-left',
                    view.page !== 'pick' && 'cursor-pointer hover:opacity-80',
                  )}
                  aria-label="CarePulse, về Bảng Điều phối Khoa Phòng"
                >
                  <Duck className="size-7 shrink-0" />
                  <span className="font-display text-[16px] font-bold tracking-tight text-ink">
                    Care<span className="text-sky">Pulse</span>
                  </span>
                </button>
                {current && (
                  <>
                    <span className="hidden xl:inline text-line-2">/</span>
                    <span className="hidden xl:inline max-w-[220px] truncate text-[12.5px] font-medium text-muted">
                      {current.room} {current.bed} · {current.label}
                    </span>
                  </>
                )}
              </div>

              {/* Thanh Điều hướng 4 Không gian Lâm sàng */}
              <nav
                aria-label="Phân khu hệ thống"
                className="order-3 flex w-full items-center gap-1 overflow-x-auto pt-1 lg:order-none lg:w-auto lg:pt-0"
              >
                <div className="inline-flex items-center gap-1 rounded-xl border border-line bg-soft/70 p-1">
                  {navItems.map((item) => {
                    const Icon = item.icon
                    return (
                      <button
                        key={item.key}
                        type="button"
                        aria-current={item.active ? 'page' : undefined}
                        onClick={item.onClick}
                        className={cn(
                          'inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg px-2.5 py-1 text-[12.5px] font-semibold cursor-pointer transition-colors',
                          item.active
                            ? 'bg-card text-ink shadow-xs'
                            : 'text-muted hover:text-ink',
                        )}
                      >
                        <Icon
                          className={cn(
                            'size-3.5 shrink-0',
                            item.active ? 'text-sky' : 'text-muted',
                          )}
                          aria-hidden
                        />
                        <span>{item.label}</span>
                        {item.badge !== undefined && (
                          <span
                            className={cn(
                              'rounded-full px-1.5 py-0.2 text-[10.5px] font-bold tabular-nums',
                              item.badgeTone === 'danger'
                                ? 'bg-danger-soft text-danger'
                                : 'bg-warn-soft text-warn',
                            )}
                          >
                            {item.badge}
                          </span>
                        )}
                      </button>
                    )
                  })}
                </div>
              </nav>

              {/* Cụm Vai trò + Trợ lý AI + Hệ thống */}
              <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
                <label className="sr-only" htmlFor="role-switcher">
                  Vai trò thao tác
                </label>
                <select
                  id="role-switcher"
                  aria-label="Vai trò thao tác"
                  value={role}
                  onChange={(e) => changeRole(e.target.value as RoleKey)}
                  className="h-8 rounded-lg border border-line-2 bg-card px-2 text-[12px] font-medium text-ink outline-none focus:border-sky cursor-pointer"
                >
                  {ROLES.map((r) => (
                    <option key={r.key} value={r.key}>
                      {r.short}
                    </option>
                  ))}
                </select>
                <SourcesMenu sources={health.sources} offline={health.offline} />
                <Button
                  size="sm"
                  variant={aiOpen ? 'default' : 'outline'}
                  onClick={() => setAiOpen((o) => !o)}
                  className={cn(!aiOpen && 'border-sky/30 bg-sky-soft/70 text-ink hover:bg-sky-soft')}
                >
                  <Duck className="size-5" />
                  <span className="hidden sm:inline">Trợ lý AI</span>
                  <kbd className="hidden md:inline rounded border border-current/20 px-1 text-[10px] font-mono opacity-75">
                    ⌘K
                  </kbd>
                </Button>
                <Button
                  variant="ghost"
                  size="icon-sm"
                  aria-label={night ? 'Tắt chế độ ca đêm' : 'Bật chế độ ca đêm'}
                  title="Chế độ ca đêm"
                  onClick={() => setNight(!night)}
                >
                  {night ? <Sun className="size-4" /> : <Moon className="size-4" />}
                </Button>
                <SystemAdminMenu
                  onOpenKillSwitch={() => setKillSwitchOpen(true)}
                  onRequestReset={() => setResetConfirmOpen(true)}
                />
              </div>
            </header>

            {health.offline && (
              <div
                role="status"
                className="flex items-center gap-2 border-b border-danger/20 bg-danger-soft px-4 py-1.5 text-[12.5px] font-medium text-danger"
              >
                <WifiOff className="size-4 shrink-0" />
                Mất kết nối tới máy chủ. Tạm thời tra cứu theo quy trình giấy của khoa phòng.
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
                    onOpenPharmacy={() => go({ page: 'pharmacy' })}
                  />
                )}
                {view.page === 'pharmacy' && (
                  <Suspense fallback={<p className="note p-6">Đang tải Hàng đợi Dược lâm sàng…</p>}>
                    <PharmacyQueuePage
                      role={role}
                      cases={cases}
                      onOpenCase={(cid, nextTab) => go({ page: 'case', cid }, nextTab ?? 'orders')}
                      onToast={setToast}
                      onReviewed={refreshCases}
                    />
                  </Suspense>
                )}
                {view.page === 'visit' && <VisitPage onBack={back} />}
                {view.page === 'knowledge' && (
                  <Suspense fallback={<p className="note p-6">Đang tải Đồ thị Tri thức…</p>}>
                    <KnowledgeArchitecturePage />
                  </Suspense>
                )}
                {view.page === 'case' && (
                  <PatientWorkspace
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
                <Duck className="size-6 shrink-0" />
                <span className="truncate">
                  {current ? `Trợ lý AI · ${current.label}` : 'Trợ lý AI Lâm sàng Toàn viện'}
                </span>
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
                    chatScope === sc.key
                      ? 'border-sky bg-sky text-white'
                      : 'border-line bg-card text-ink-2 hover:bg-soft',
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
          <AccessibleDialog
            open={resetConfirmOpen}
            title="Nạp lại dữ liệu mẫu gốc?"
            onClose={() => {
              if (!resettingDemo) setResetConfirmOpen(false)
            }}
          >
            <p className="m-0 text-[13.5px] text-ink-2 leading-relaxed">
              Mọi thao tác ký duyệt, sinh hiệu, hoãn cữ và y lệnh thử nghiệm trong phiên sẽ trở về trạng thái ban đầu (nhật ký sự kiện kiểm toán vẫn được giữ nguyên).
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={resettingDemo}
                onClick={() => setResetConfirmOpen(false)}
              >
                Hủy
              </Button>
              <Button
                size="sm"
                disabled={resettingDemo}
                onClick={() => void confirmResetDemo()}
              >
                {resettingDemo ? 'Đang nạp lại...' : 'Xác nhận nạp lại'}
              </Button>
            </div>
          </AccessibleDialog>
          {toast && (
            <div
              role="status"
              className="fixed bottom-6 left-1/2 z-50 max-w-[calc(100%-32px)] -translate-x-1/2 rounded-lg bg-ink px-4 py-2 text-[13.5px] font-medium text-bg shadow-lg"
            >
              {toast}
            </div>
          )}
        </ChatCtx.Provider>
      </WorkspaceCtx.Provider>
    </AssistantRuntimeProvider>
  )
}
