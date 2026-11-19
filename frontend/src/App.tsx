import { AssistantRuntimeProvider } from '@assistant-ui/react'
import { CircleHelp, FlaskConical, Moon, RotateCcw, SquarePen, Sun, UsersRound, WifiOff } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Coach, HelpButton, HelpDialog } from './chat/Help'
import { answerLabel } from './chat/renderers'
import { SourceDrawer, type DrawerTarget } from './chat/SourceDrawer'
import { ChatCtx, Thread } from './chat/Thread'
import { useAssistantRuntime, type BotMsg } from './chat/useAssistantRuntime'
import { useDemo } from './chat/useDemo'
import { Duck } from './components/Decor'
import { Button } from './components/ui/button'
import { clearSession, logSession } from './lib/activity'
import { api, type SourceStatus } from './lib/api'
import { ROLES, roleOf, type RoleKey } from './lib/roles'
import { cn } from './lib/utils'
import { ward, type CaseListItem } from './lib/ward'
import { PatientPicker } from './pages/PatientPicker'
import { PatientWorkspace, type ChatSession } from './pages/PatientWorkspace'
import { CASE_PLACEHOLDER, caseActions } from './ward/actions'
import type { WorkTab } from './ward/tabs'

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

// Hai trang: chọn người bệnh → hồ sơ + trợ lý theo ca. "Kiến thức chung" là chatbox không gắn ca (như P0).
// Trạng thái trang, vai, ca đang mở chỉ giữ trong bộ nhớ; nút Back của trình duyệt quay về trang chọn người bệnh
// (lịch sử trình duyệt không chứa mã ca).
type View = { page: 'pick' } | { page: 'general' } | { page: 'case'; cid: string }

export function App() {
  const [role, setRole] = useState<RoleKey>('nurse')
  const [view, setView] = useState<View>({ page: 'pick' })
  const [tab, setTab] = useState<WorkTab | null>(null)
  // Phiên trò chuyện theo người bệnh (chỉ RAM): danh sách "Gần đây" và phiên đang mở
  const [sessions, setSessions] = useState<Record<string, ChatSession[]>>({})
  const [activeSid, setActiveSid] = useState<Record<string, string>>({})
  const sidSeq = useRef(1)
  const [cases, setCases] = useState<CaseListItem[] | null>(null)
  const caseId = view.page === 'case' ? view.cid : null
  const [night, setNight] = useNightMode()
  const health = useHealth()
  const [drawer, setDrawer] = useState<DrawerTarget>(null)
  const [toast, setToast] = useState<string | null>(null)
  const [help, setHelp] = useState(false)
  const [reloadKey, setReloadKey] = useState(0) // khôi phục dữ liệu minh họa → dựng lại trang hồ sơ
  const roleRef = useRef(role)
  roleRef.current = role

  const refreshCases = useCallback(() => { ward.patients().then(setCases).catch(() => {}) }, [])
  useEffect(() => { refreshCases() }, [refreshCases])

  // Câu trả lời xong: ghi một dòng lịch sử trong phiên (chỉ loại công cụ, không ghi câu hỏi)
  const onAnswer = useCallback((m: BotMsg, cid: string | null) => {
    if (!cid) return
    const label = answerLabel(m)
    if (label) logSession(cid, label, roleOf(roleRef.current).label)
  }, [])
  const sid = caseId ? activeSid[caseId] ?? 's0' : ''
  const convKey = caseId ? `${caseId}|${sid}` : 'general'
  // Câu hỏi đầu của một phiên đặt tên phiên (đã qua lớp ẩn định danh 1, chỉ giữ trong RAM)
  const onSend = useCallback((text: string, key: string) => {
    const [cid, id] = key.split('|')
    if (!id) return
    setSessions((all) => {
      const list = all[cid] ?? []
      const hit = list.find((x) => x.id === id)
      const next = hit ? list.map((x) => (x.id === id ? { ...x, at: Date.now() } : x)) : [{ id, title: text.replace(/\s+/g, ' ').slice(0, 60), at: Date.now() }, ...list]
      return { ...all, [cid]: next.sort((a, b) => b.at - a.at) }
    })
  }, [])
  const { runtime, ask, reset, resetAll, empty, running } = useAssistantRuntime(role, caseId, onAnswer, convKey, onSend)
  const newSession = useCallback(() => { if (caseId) setActiveSid((a) => ({ ...a, [caseId]: `s${sidSeq.current++}` })) }, [caseId])
  const busy = useRef(running)
  busy.current = running

  // ---- điều hướng ----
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

  const closeOverlays = useCallback(() => { setHelp(false); setDrawer(null) }, [])
  const demo = useDemo({
    runtime, running: () => busy.current, reset, closeOverlays,
    openGeneral: () => go({ page: 'general' }), openPicker: () => back(), openCase: (cid) => go({ page: 'case', cid }),
  })

  const current = cases?.find((c) => c.id === caseId) ?? null
  const chatRole = useMemo(() => {
    const base = roleOf(role)
    return current ? { ...base, examples: caseActions(role), placeholder: CASE_PLACEHOLDER, hello: `Hỏi về ${current.label}`, tools: { safety: false } } : base
  }, [role, current])

  const resetDemo = async () => {
    if (!window.confirm('Khôi phục dữ liệu minh họa gốc? Mọi xác nhận, sửa, kế hoạch và hội thoại trong phiên thử sẽ mất. Lịch sử thao tác vẫn giữ (chỉ ghi thêm).')) return
    await ward.reset().catch(() => {})
    resetAll(); clearSession(); setSessions({}); setActiveSid({}); refreshCases(); setReloadKey((k) => k + 1)
    setToast('Đã khôi phục dữ liệu minh họa')
  }

  useEffect(() => { if (!toast) return; const t = setTimeout(() => setToast(null), 2600); return () => clearTimeout(t) }, [toast])
  const closeDrawer = useCallback(() => setDrawer(null), [])
  const ctx = useMemo(() => ({ ask: (q: string) => { void ask(q) }, onOpen: setDrawer, onToast: setToast, onHelp: () => setHelp(true) }), [ask])
  const newChat = () => { demo.stop(); if (caseId) newSession(); else reset() }

  const coach = demo.coach && <Coach c={demo.coach} onClose={demo.stop} />
  const chatPage = view.page !== 'pick'

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <ChatCtx.Provider value={ctx}>
        <div className="flex h-dvh flex-col">
          <header className="topbar relative z-10 flex items-center gap-2 border-b border-line px-3 py-2 sm:px-4">
            <button type="button" onClick={() => view.page !== 'pick' && back()} className="flex min-w-0 flex-1 cursor-pointer items-center gap-2.5 text-left" aria-label="CarePulse, về danh sách người bệnh">
              <span className="brand-mark"><Duck size={26} /></span>
              <span className="hidden min-w-0 leading-tight sm:block">
                <span className="block font-display text-[17px] font-bold tracking-tight">Care<span className="text-mint">Pulse</span></span>
                <span className="block truncate text-[12px] text-muted">Trợ lý y lệnh và kế hoạch điều dưỡng</span>
              </span>
            </button>
            <label className="flex items-center gap-1.5 text-[13px] text-muted">
              <span className="hidden md:inline">Vai</span>
              <select className="field max-w-[160px] font-semibold text-ink sm:max-w-none" value={role} onChange={(e) => setRole(e.target.value as RoleKey)} aria-label="Vai đang dùng">
                {ROLES.map((r) => <option key={r.key} value={r.key}>{r.label}</option>)}
              </select>
            </label>
            <SourcesMenu sources={health.sources} offline={health.offline} />
            <Button variant="ghost" size="icon-sm" aria-label="Khôi phục dữ liệu minh họa" title="Khôi phục dữ liệu minh họa" onClick={resetDemo}><RotateCcw /></Button>
            <Button variant="ghost" size="icon-sm" aria-label={night ? 'Tắt chế độ ca đêm' : 'Bật chế độ ca đêm'} title="Ca đêm" onClick={() => setNight(!night)}>{night ? <Sun /> : <Moon />}</Button>
            {view.page === 'case' && <Button variant="ghost" size="icon-sm" aria-label="Hướng dẫn sử dụng" title="Hướng dẫn sử dụng" onClick={() => setHelp(true)}><CircleHelp /></Button>}
            {chatPage && <Button variant="outline" size="sm" aria-label="Hỏi mới" onClick={newChat}><SquarePen /><span className="hidden sm:inline">Hỏi mới</span></Button>}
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
            {view.page === 'pick' && (
              <>
                {coach && <div className="mx-auto w-full max-w-[1080px] px-4 pt-3">{coach}</div>}
                <div className="min-h-0 flex-1">
                  <PatientPicker cases={cases} role={role} onOpen={(cid) => go({ page: 'case', cid })} onGeneral={() => go({ page: 'general' })} demoPick={demo.demoPick} />
                </div>
              </>
            )}
            {view.page === 'general' && (
              <Thread empty={empty} role={chatRole} context={<>
                {coach}
                <div className="mb-2 flex flex-wrap items-center gap-2 text-[13px]">
                  <button type="button" onClick={back} className="inline-flex cursor-pointer items-center gap-1.5 rounded-full border border-dashed border-line-2 bg-card px-3 py-1 text-muted transition-colors hover:border-ink hover:text-ink">
                    <UsersRound className="size-3.5" aria-hidden />Chọn người bệnh
                  </button>
                  <span className="text-[12px] text-muted">Đang hỏi kiến thức chung, không gắn người bệnh</span>
                </div>
              </>} />
            )}
            {view.page === 'case' && (
              <PatientWorkspace key={reloadKey} cid={view.cid} cases={cases} role={role} tab={tab} setTab={setTab} onBack={back}
                sessions={sessions[view.cid] ?? []} activeSession={sid} onSession={(id) => setActiveSid((a) => ({ ...a, [view.cid]: id }))} onNewSession={newSession}
                onSwitch={(cid) => go({ page: 'case', cid })} onToast={setToast}
                chat={<Thread compact empty={empty} role={chatRole} context={coach || undefined} />} />
            )}
          </main>
        </div>
        {view.page !== 'case' && <HelpButton onClick={() => setHelp(true)} pulse={empty && !demo.coach} />}
        <HelpDialog open={help} onClose={() => setHelp(false)} onDemo={(d) => { void demo.runDemo(d) }} onTour={(k) => { void demo.runTour(k) }} />
        <SourceDrawer target={drawer} onClose={closeDrawer} />
        {toast && <div role="status" className="fixed bottom-24 left-1/2 z-50 max-w-[calc(100%-32px)] -translate-x-1/2 rounded-xl bg-ink px-4 py-2.5 text-[14px] text-bg">{toast}</div>}
      </ChatCtx.Provider>
    </AssistantRuntimeProvider>
  )
}
