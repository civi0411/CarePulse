// Trang 2 · Làm việc với một người bệnh. Bố cục 3 cột kiểu ứng dụng chat quen thuộc:
//  - Trái: thông tin ca, các mục hồ sơ (Tổng quan, Y lệnh, Kế hoạch ĐD, Phiếu chăm sóc, Lịch sử thao tác), phiên trò chuyện gần đây.
//  - Giữa: trợ lý, đã gắn ngữ cảnh ca.
//  Bấm một mục hồ sơ: mục đó thay chỗ khung trợ lý ở giữa (toàn màn). Bấm "Trò chuyện mới" hoặc một phiên: quay về trợ lý.
// Màn hẹp: thanh trái thành ngăn kéo.
import { AlertCircle, ArrowLeft, ClipboardList, FileText, History, LayoutList, Menu, MessageSquare, NotebookPen, Plus, RefreshCw } from 'lucide-react'
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import { Button } from '../components/ui/button'
import type { CareNote } from '../lib/api'
import type { RoleKey } from '../lib/roles'
import { ward, type CaseListItem } from '../lib/ward'
import { Activity } from '../ward/Activity'
import { CarePlanTree } from '../ward/CarePlanTree'
import { RoleCtx, WorkspaceCtx } from '../ward/CaseAnswer'
import { useCarePlan, useCase } from '../ward/live'
import { NoteSheet } from '../ward/NoteSheet'
import { Overview } from '../ward/Overview'
import type { WorkTab } from '../ward/tabs'
import { ErrorNote } from '../ward/bits'

const Orders = lazy(() => import('../ward/Orders').then((m) => ({ default: m.Orders })))
const NursingPlan = lazy(() => import('../ward/NursingPlan').then((m) => ({ default: m.NursingPlan })))

export type ChatSession = { id: string; title: string; at: number }

const ITEMS: { key: WorkTab; label: string; icon: typeof FileText }[] = [
  { key: 'overview', label: 'Tổng quan', icon: LayoutList },
  { key: 'orders', label: 'Y lệnh', icon: FileText },
  { key: 'plan', label: 'Kế hoạch điều dưỡng', icon: ClipboardList },
  { key: 'note', label: 'Phiếu chăm sóc', icon: NotebookPen },
  { key: 'history', label: 'Lịch sử thao tác', icon: History },
]
const TITLE: Record<WorkTab, string> = { overview: 'Tổng quan', orders: 'Y lệnh', plan: 'Kế hoạch điều dưỡng', note: 'Phiếu chăm sóc', history: 'Lịch sử thao tác' }

const ago = (t: number) => {
  const m = Math.round((Date.now() - t) / 60000)
  return m < 1 ? 'vừa xong' : m < 60 ? `${m} phút trước` : new Date(t).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })
}

function NoteTab({ cid, onToast }: { cid: string; onToast: (m: string) => void }) {
  const [note, setNote] = useState<CareNote | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [n, setN] = useState(0)
  useEffect(() => {
    setNote(null)
    ward.note(cid).then((r) => setNote(r.note)).catch((e) => setErr(e instanceof Error ? e.message : 'Không dựng được phiếu'))
  }, [cid, n])
  if (err) return <ErrorNote msg={err} onClose={() => setErr(null)} />
  if (!note) return <p className="note m-0">Đang dựng nháp phiếu chăm sóc…</p>
  return (
    <div className="grid gap-2">
      <div className="flex flex-wrap items-center gap-2">
        {!note.ordersOfficial && <span className="text-[12.5px] text-warn">Y lệnh chưa chính thức: phần thực hiện y lệnh còn trống.</span>}
        <Button size="sm" variant="ghost" className="ml-auto" onClick={() => setN((x) => x + 1)} title="Dựng lại từ hồ sơ (mất phần đã sửa)"><RefreshCw />Dựng lại</Button>
      </div>
      <NoteSheet key={n} note={note} onToast={onToast} />
    </div>
  )
}

function Sidebar({ cid, head, cases, tab, onTab, sessions, activeSession, onSession, onNew, onBack, onSwitch, hint }: {
  cid: string; head: CaseListItem | null; cases: CaseListItem[] | null; tab: WorkTab | null; onTab: (t: WorkTab) => void
  sessions: ChatSession[]; activeSession: string; onSession: (id: string) => void; onNew: () => void
  onBack: () => void; onSwitch: (id: string) => void; hint: Partial<Record<WorkTab, string>>
}) {
  const dx = head ? head.diagnoses.find((d) => d.primary) ?? head.diagnoses[0] : null
  return (
    <nav className="sb" aria-label="Hồ sơ và phiên trò chuyện">
      <div className="px-3 pt-3">
        <button type="button" className="sb-link" onClick={onBack}><ArrowLeft className="size-4" aria-hidden />Danh sách người bệnh</button>
      </div>

      <div className="mx-3 mt-2 rounded-lg border border-line bg-card px-3 py-2.5">
        <div className="flex items-baseline justify-between gap-2">
          <b className="truncate text-[14px]">{head?.label ?? cid}</b>
          {head && <span className="shrink-0 font-mono text-[11.5px] text-muted">{head.room} · {head.bed}</span>}
        </div>
        {head && <p className="m-0 font-mono text-[11.5px] text-muted">{head.patientId}</p>}
        {head && <p className="m-0 text-[12.5px] text-muted">{head.sex}, {head.age} tuổi · ngày {head.treatmentDay}</p>}
        {dx && <p className="m-0 mt-1 text-[12.5px] leading-snug text-ink-2"><span className="font-mono text-muted">{dx.icd10}</span> {dx.title.split(' (')[0]}
          {dx.known === false && <span className="block text-[11.5px] text-muted">Mã chưa có trong danh mục ICD-10 của kho tri thức</span>}</p>}
        {head?.dischargedAt && <p className="m-0 mt-1 text-[12px] font-medium text-ink-2">Đã ra viện</p>}
        {head && head.allergies.length > 0 && (
          <p className="m-0 mt-1.5 flex items-center gap-1 text-[12.5px] font-medium text-danger"><AlertCircle className="size-3.5" aria-hidden />Dị ứng: {head.allergies.join(', ')}</p>
        )}
        {cases && cases.length > 1 && (
          <select className="sb-select mt-2" value={cid} onChange={(e) => onSwitch(e.target.value)} aria-label="Chuyển sang người bệnh khác">
            {cases.map((c) => <option key={c.id} value={c.id}>{c.label} · {c.patientId}</option>)}
          </select>
        )}
      </div>

      <p className="sb-h">Hồ sơ</p>
      <ul className="m-0 list-none px-2 py-0">
        {ITEMS.map((it) => (
          <li key={it.key}>
            <button type="button" className="sb-item" aria-current={tab === it.key ? 'page' : undefined} onClick={() => onTab(it.key)}>
              <it.icon className="size-4 shrink-0" aria-hidden />
              <span className="min-w-0 flex-1 truncate">{it.label}</span>
              {hint[it.key] && <span className="sb-hint">{hint[it.key]}</span>}
            </button>
          </li>
        ))}
      </ul>

      <div className="mt-4 flex items-center justify-between px-3">
        <p className="sb-h !m-0 !p-0">Gần đây</p>
        <button type="button" className="sb-icon" onClick={onNew} aria-label="Cuộc trò chuyện mới" title="Cuộc trò chuyện mới"><Plus className="size-4" /></button>
      </div>
      <ul className="m-0 mt-1 min-h-0 flex-1 list-none overflow-y-auto px-2 pb-3">
        {sessions.length === 0 && <li className="px-2 py-1.5 text-[12.5px] text-muted">Chưa có phiên nào. Câu hỏi đầu tiên sẽ tạo phiên.</li>}
        {sessions.map((s) => (
          <li key={s.id}>
            <button type="button" className="sb-item" aria-current={s.id === activeSession ? 'page' : undefined} onClick={() => onSession(s.id)}>
              <MessageSquare className="size-4 shrink-0" aria-hidden />
              <span className="min-w-0 flex-1">
                <span className="block truncate">{s.title}</span>
                <span className="block text-[11.5px] text-muted">{ago(s.at)}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>
      <p className="m-0 border-t border-line px-3 py-2 text-[11.5px] leading-snug text-muted">Phiên trò chuyện chỉ giữ trong tab này, tải lại trang là mất.</p>
    </nav>
  )
}

export function PatientWorkspace({ cid, cases, role, tab, setTab, chat, sessions, activeSession, onSession, onNewSession, onBack, onSwitch, onToast }: {
  cid: string; cases: CaseListItem[] | null; role: RoleKey; tab: WorkTab | null; setTab: (t: WorkTab | null) => void
  chat: React.ReactNode; sessions: ChatSession[]; activeSession: string; onSession: (id: string) => void; onNewSession: () => void
  onBack: () => void; onSwitch: (id: string) => void; onToast: (m: string) => void
}) {
  const { rec, sheet, err, update, reload } = useCase(cid)
  const { plan } = useCarePlan(cid)
  const [drawer, setDrawer] = useState(false)
  const head = cases?.find((c) => c.id === cid) ?? null

  // Ghi nhật ký một lượt mở hồ sơ (vai + thời điểm). Chặn ghi đôi khi React StrictMode chạy effect hai lần.
  const logged = useRef('')
  useEffect(() => {
    const k = `${cid}:${role}`
    if (logged.current === k) return
    logged.current = k
    ward.viewed(cid, role).catch(() => {})
  }, [cid, role])
  useEffect(() => { setDrawer(false) }, [cid])
  useEffect(() => {
    if (!tab) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setTab(null) }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [tab, setTab])

  const openTab = useMemo(() => (t: WorkTab) => { setTab(t); setDrawer(false) }, [setTab])
  const ws = useMemo(() => ({ openTab }), [openTab])
  const dx = rec ? rec.diagnoses.find((d) => d.primary) ?? rec.diagnoses[0] : null

  // Gợi ý trạng thái ngắn cạnh từng mục (chữ, không dùng màu để báo)
  const hint: Partial<Record<WorkTab, string>> = {}
  if (sheet) {
    const s = sheet.summary
    hint.orders = sheet.status === 'official' ? 'chính thức' : s.blocked ? `${s.blocked} bị chặn` : s.lines ? `${s.fullyConfirmed}/${s.lines}` : 'trống'
  }
  if (plan) hint.plan = plan.locked ? 'khóa' : plan.plan ? `bản ${plan.plan.version}` : 'chưa lập'

  const side = (
    <Sidebar cid={cid} head={head} cases={cases} tab={tab} onTab={openTab} hint={hint}
      sessions={sessions} activeSession={activeSession} onSession={(id) => { onSession(id); setTab(null); setDrawer(false) }} onNew={() => { onNewSession(); setTab(null); setDrawer(false) }}
      onBack={onBack} onSwitch={onSwitch} />
  )

  return (
    <RoleCtx.Provider value={role}>
      <WorkspaceCtx.Provider value={ws}>
        <div className="wsx">
          <aside className="wsx-side hidden lg:flex">{side}</aside>
          {drawer && (
            <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal aria-label="Hồ sơ và phiên trò chuyện">
              <div className="absolute inset-0 bg-black/30" onClick={() => setDrawer(false)} aria-hidden />
              <aside className="wsx-side relative flex h-full w-[min(300px,86vw)] shadow-xl">{side}</aside>
            </div>
          )}

          {!tab && <section className="wsx-chat" aria-label="Trợ lý theo ca">
            <div className="flex items-center gap-2 border-b border-line px-3 py-2 lg:hidden">
              <button type="button" className="sb-icon" onClick={() => setDrawer(true)} aria-label="Mở hồ sơ và phiên trò chuyện"><Menu className="size-4" /></button>
              <b className="truncate text-[14px]">{head?.label ?? cid}</b>
              {head && head.allergies.length > 0 && <span className="text-[12px] font-medium text-danger">Dị ứng: {head.allergies.join(', ')}</span>}
            </div>
            {chat}
          </section>}

          {tab && (
            <section className="wsx-panel" aria-label={TITLE[tab]}>
              <header className="flex items-center gap-2 border-b border-line px-4 py-2.5">
                <button type="button" className="sb-icon lg:hidden" onClick={() => setDrawer(true)} aria-label="Mở hồ sơ và phiên trò chuyện"><Menu className="size-4" /></button>
                <h2 className="m-0 flex-1 font-sans text-[15px] font-semibold tracking-normal">{TITLE[tab]}<span className="ml-2 font-normal text-muted">· {head?.label ?? cid}</span></h2>
                <Button size="sm" variant="outline" onClick={() => setTab(null)}><MessageSquare />Về trò chuyện</Button>
              </header>
              <div className="min-h-0 flex-1 overflow-y-auto">
               <div className="mx-auto w-full max-w-[980px] p-4 sm:p-6">
                {err && <ErrorNote msg={err} onClose={() => {}} />}
                {!rec || !sheet ? (!err && <p className="note m-0">Đang tải hồ sơ…</p>) : (
                  <Suspense fallback={<p className="note m-0">Đang tải…</p>}>
                    {tab === 'overview' && <Overview rec={rec} />}
                    {tab === 'orders' && <Orders cid={cid} role={role} sheet={sheet} rec={rec} onSheet={update} onToast={onToast} />}
                    {tab === 'plan' && <div className="grid gap-3"><NursingPlan cid={cid} role={role} version={sheet.version} onToast={onToast} onChanged={reload} />{dx && <CarePlanTree icd={dx.icd10} />}</div>}
                    {tab === 'note' && <NoteTab cid={cid} onToast={onToast} />}
                    {tab === 'history' && <Activity cid={cid} />}
                  </Suspense>
                )}
               </div>
              </div>
            </section>
          )}
        </div>
      </WorkspaceCtx.Provider>
    </RoleCtx.Provider>
  )
}
