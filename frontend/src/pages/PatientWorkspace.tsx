// Trang 2 · Làm việc với một người bệnh. Bố cục 3 cột kiểu ứng dụng chat quen thuộc:
//  - Trái: thông tin ca, các mục hồ sơ (Tổng quan, Y lệnh, Kế hoạch ĐD, Phiếu chăm sóc, Lịch sử thao tác), phiên trò chuyện gần đây.
//  - Giữa: trợ lý, đã gắn ngữ cảnh ca.
//  Bấm một mục hồ sơ: mục đó thay chỗ khung trợ lý ở giữa (toàn màn). Bấm "Trò chuyện mới" hoặc một phiên: quay về trợ lý.
// Màn hẹp: thanh trái thành ngăn kéo.
import { AlertCircle, ArrowLeft, ClipboardList, FileText, History, LayoutList, Menu, MessageSquare, Plus, Printer } from 'lucide-react'
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import { Button } from '../components/ui/button'
import type { RoleKey } from '../lib/roles'
import { ward, type CaseListItem } from '../lib/ward'
import { Activity } from '../ward/Activity'
import { RoleCtx, WorkspaceCtx } from '../ward/CaseAnswer'
import { useCarePlan, useCase } from '../ward/live'
import { Overview } from '../ward/Overview'
import { PrintTemplatesModal } from '../ward/PrintTemplates'
import type { WorkTab } from '../ward/tabs'
import { ErrorNote } from '../ward/bits'

const Orders = lazy(() => import('../ward/Orders').then((m) => ({ default: m.Orders })))
const UnifiedNursing = lazy(() => import('../ward/UnifiedNursing').then((m) => ({ default: m.UnifiedNursing })))

export type ChatSession = { id: string; title: string; at: number }

const ITEMS: { key: WorkTab; label: string; icon: typeof FileText }[] = [
  { key: 'overview', label: 'Tổng quan', icon: LayoutList },
  { key: 'orders', label: 'Y lệnh', icon: FileText },
  { key: 'nursing', label: 'Hồ sơ Điều dưỡng', icon: ClipboardList },
  { key: 'history', label: 'Lịch sử thao tác', icon: History },
]
const TITLE: Record<WorkTab, string> = {
  overview: 'Tổng quan',
  orders: 'Phiếu Y lệnh & An toàn Dược',
  nursing: 'Hồ sơ & Chăm sóc Điều dưỡng',
  history: 'Lịch sử thao tác',
  plan: 'Hồ sơ & Chăm sóc Điều dưỡng',
  note: 'Hồ sơ & Chăm sóc Điều dưỡng',
}

const ago = (t: number) => {
  const m = Math.round((Date.now() - t) / 60000)
  return m < 1 ? 'vừa xong' : m < 60 ? `${m} phút trước` : new Date(t).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })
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
  const { rec, sheet, err, update, reload } = useCase(cid, role)
  const { plan } = useCarePlan(cid)
  const [drawer, setDrawer] = useState(false)
  const [chatOpen, setChatOpen] = useState(false)
  const [printModalOpen, setPrintModalOpen] = useState(false)
  const head = cases?.find((c) => c.id === cid) ?? null

  const effectiveTab: WorkTab = (tab === 'plan' || tab === 'note') ? 'nursing' : (tab ?? (role === 'nurse' ? 'nursing' : 'overview'))

  // Ghi nhật ký một lượt mở hồ sơ (vai + thời điểm). Chặn ghi đôi khi React StrictMode chạy effect hai lần.
  const logged = useRef('')
  useEffect(() => {
    const k = `${cid}:${role}`
    if (logged.current === k) return
    logged.current = k
    ward.viewed(cid).catch(() => {})
  }, [cid, role])
  useEffect(() => { setDrawer(false) }, [cid])

  const openTab = useMemo(() => (t: WorkTab) => { setTab(t); setDrawer(false) }, [setTab])
  const ws = useMemo(() => ({ openTab }), [openTab])
  const dx = rec ? rec.diagnoses.find((d) => d.primary) ?? rec.diagnoses[0] : null

  // Gợi ý trạng thái ngắn cạnh từng mục (chữ, không dùng màu để báo)
  const hint: Partial<Record<WorkTab, string>> = {}
  if (sheet) {
    const s = sheet.summary
    hint.orders = sheet.status === 'official' ? 'chính thức' : s.blocked ? `${s.blocked} bị chặn` : s.lines ? `${s.fullyConfirmed}/${s.lines}` : 'trống'
  }
  if (plan) hint.nursing = plan.locked ? 'khóa' : plan.plan ? `bản ${plan.plan.version}` : 'chưa lập'

  const side = (
    <Sidebar cid={cid} head={head} cases={cases} tab={effectiveTab} onTab={openTab} hint={hint}
      sessions={sessions} activeSession={activeSession}
      onSession={(id) => { onSession(id); setChatOpen(true); setDrawer(false) }}
      onNew={() => { onNewSession(); setChatOpen(true); setDrawer(false) }}
      onBack={onBack} onSwitch={onSwitch} />
  )

  return (
    <RoleCtx.Provider value={role}>
      <WorkspaceCtx.Provider value={ws}>
        <div className="wsx flex h-full min-h-0 w-full overflow-hidden">
          <aside className="wsx-side hidden lg:flex shrink-0">{side}</aside>
          {drawer && (
            <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal aria-label="Hồ sơ và phiên trò chuyện">
              <div className="absolute inset-0 bg-black/30" onClick={() => setDrawer(false)} aria-hidden />
              <aside className="wsx-side relative flex h-full w-[min(300px,86vw)] shadow-xl">{side}</aside>
            </div>
          )}

          {/* Central Clinical Artifact Panel */}
          <section className="wsx-panel flex-1 flex flex-col min-w-0 min-h-0" aria-label={TITLE[effectiveTab]}>
            <header className="flex items-center gap-2 border-b border-line px-4 py-2.5 bg-paper shrink-0">
              <button type="button" className="sb-icon lg:hidden" onClick={() => setDrawer(true)} aria-label="Mở hồ sơ và phiên trò chuyện"><Menu className="size-4" /></button>
              <h2 className="m-0 flex-1 font-sans text-[15px] font-semibold tracking-normal truncate">
                {TITLE[effectiveTab]}
                <span className="ml-2 font-normal text-muted">· {head?.label ?? cid}</span>
                {head?.room && <span className="ml-1 text-xs text-muted font-normal">({head.room} - {head.bed})</span>}
                {dx && <span className="ml-2 text-xs font-mono bg-soft border border-line px-1.5 py-0.5 rounded text-ink-2 hidden sm:inline">{dx.icd10} {dx.title.split(' (')[0]}</span>}
              </h2>

              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  className="border-line text-ink hover:bg-soft text-[12.5px] font-medium"
                  onClick={() => setPrintModalOpen(true)}
                  title="Mở 8 biểu mẫu in và xuất bản y tế Bộ Y tế"
                >
                  <Printer className="size-3.5 mr-1 text-muted" />
                  <span className="hidden sm:inline">In Biểu Mẫu</span>
                </Button>
                <Button
                  size="sm"
                  variant={chatOpen ? 'default' : 'outline'}
                  className={chatOpen ? 'bg-primary text-white font-medium' : 'border-line text-ink font-medium'}
                  onClick={() => setChatOpen(!chatOpen)}
                >
                  <MessageSquare className="size-4 mr-1.5" />
                  {chatOpen ? 'Thu gọn AI ✕' : 'Hỏi Trợ lý AI'}
                </Button>
              </div>
            </header>

            <div className="min-h-0 flex-1 overflow-y-auto">
              <div className="mx-auto w-full max-w-[1020px] p-4 sm:p-6">
                {err && <ErrorNote msg={err} onClose={() => {}} />}
                {!rec || !sheet ? (!err && <p className="note m-0">Đang tải hồ sơ…</p>) : (
                  <Suspense fallback={<p className="note m-0">Đang tải…</p>}>
                    {effectiveTab === 'overview' && <Overview rec={rec} onReload={reload} onToast={onToast} />}
                    {effectiveTab === 'orders' && <Orders cid={cid} role={role} sheet={sheet} rec={rec} onSheet={update} onToast={onToast} />}
                    {effectiveTab === 'nursing' && (
                      <UnifiedNursing
                        cid={cid}
                        role={role}
                        sheet={sheet}
                        rec={rec}
                        onToast={onToast}
                        onChanged={reload}
                        initialSubTab={tab === 'note' ? 'note' : 'plan'}
                      />
                    )}
                    {effectiveTab === 'history' && <Activity cid={cid} />}
                  </Suspense>
                )}
              </div>
            </div>
          </section>

          {/* Side-Car AI Copilot Assistant (Collapsible / Split-View) */}
          {chatOpen && (
            <aside className="w-full lg:w-[420px] xl:w-[460px] border-l border-line flex flex-col bg-card shrink-0 fixed inset-y-0 right-0 z-30 lg:static lg:z-auto shadow-2xl lg:shadow-none animate-in slide-in-from-right duration-200">
              <div className="flex items-center justify-between border-b border-line px-3 py-2 bg-paper shrink-0">
                <span className="font-semibold text-[13.5px] flex items-center gap-1.5 text-ink">
                  <MessageSquare className="size-4 text-primary" /> Trợ lý AI Lâm sàng Copilot
                </span>
                <button type="button" onClick={() => setChatOpen(false)} className="ghost p-1 text-muted hover:text-ink" aria-label="Đóng trợ lý">
                  ✕
                </button>
              </div>
              <div className="flex-1 min-h-0 overflow-hidden flex flex-col">
                {chat}
              </div>
            </aside>
          )}

          {/* Biểu Mẫu In Bệnh Viện */}
          {printModalOpen && rec && sheet && (
            <PrintTemplatesModal
              onClose={() => setPrintModalOpen(false)}
              rec={rec}
              sheet={sheet}
            />
          )}
        </div>
      </WorkspaceCtx.Provider>
    </RoleCtx.Provider>
  )
}
