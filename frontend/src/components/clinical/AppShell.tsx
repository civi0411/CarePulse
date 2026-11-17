import {
  AlertOctagon,
  Bot,
  History,
  Inbox,
  LayoutDashboard,
  LogOut,
  PlusCircle,
  RotateCcw,
  Search,
  ShieldCheck,
  Stethoscope,
  UserCheck,
  Network,
} from 'lucide-react'
import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useClinicalStore } from '../../store/clinicalStore'
import { ContextualChatDrawer } from './ContextualChatDrawer'
import { KnowledgeGraphModal } from './KnowledgeGraphModal'

export function AppShell({ children }: { children: React.ReactNode }) {
  const navigate = useNavigate()
  const location = useLocation()
  const {
    activeRole,
    setActiveRole,
    degradedMode,
    setDegradedMode,
    chatDrawerOpen,
    setChatDrawerOpen,
    activePatientId,
    activeEncounterId,
    patients,
    encounters,
    nurseRequests,
    resetToDemoDefaults,
  } = useClinicalStore()

  const [searchQuery, setSearchQuery] = useState('')
  const [searchFocused, setSearchFocused] = useState(false)
  const [kgModalOpen, setKgModalOpen] = useState(false)

  const activePatient = patients[activePatientId] || Object.values(patients)[0]
  const activeEncounter = encounters[activeEncounterId] || Object.values(encounters)[0]

  const pendingNurseRequestsCount = nurseRequests.filter((r) => r.status === 'pending').length

  const filteredPatients = Object.values(patients).filter(
    (p) =>
      p.fullName.toLowerCase().includes(searchQuery.toLowerCase()) ||
      p.pid.includes(searchQuery) ||
      p.bed.toLowerCase().includes(searchQuery.toLowerCase())
  )

  const navLinks = [
    { to: '/app/worklist', label: 'Bàn làm việc (Worklist)', icon: LayoutDashboard },
    { to: '/app/patients/new', label: 'Tiếp nhận mới', icon: PlusCircle },
    { to: `/app/enc/${activeEncounter?.id || 'ENC-10023187'}`, label: 'Ca khám lâm sàng', icon: Stethoscope },
    { to: '/app/inbox', label: 'Hộp thư duyệt y lệnh', icon: Inbox, badge: pendingNurseRequestsCount },
    { to: '/app/audit', label: 'Audit Log bất biến', icon: History },
  ]

  return (
    <div className="flex h-screen w-full flex-col bg-ground text-ink overflow-hidden antialiased font-sans">
      {/* Top Header Bar */}
      <header className="flex h-14 shrink-0 items-center justify-between border-b border-line bg-surface px-4 z-30">
        {/* Left: Brand & Search */}
        <div className="flex items-center gap-4">
          <Link to="/app/worklist" className="flex items-center gap-2 text-ink hover:opacity-80 transition-opacity">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-ink text-surface font-mono font-bold text-[14px]">
              CP
            </div>
            <div className="flex flex-col">
              <span className="text-[14px] font-bold tracking-tight leading-none">CAREPULSE OS</span>
              <span className="text-[10px] font-mono text-ink-2">CLINICAL EHR v2.0</span>
            </div>
          </Link>

          {/* Quick Patient Search Input */}
          <div className="relative hidden md:block w-72">
            <div className="relative">
              <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-ink-2" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                onFocus={() => setSearchFocused(true)}
                onBlur={() => setTimeout(() => setSearchFocused(false), 200)}
                placeholder="Tìm bệnh nhân (Tên, PID, giường)..."
                className="w-full rounded-md border border-line bg-sunken pl-8 pr-3 py-1.5 text-[12px] text-ink focus:border-ink focus:bg-surface focus:outline-hidden"
              />
            </div>

            {/* Search Dropdown */}
            {searchFocused && searchQuery.trim() && (
              <div className="absolute left-0 top-full mt-1 w-80 rounded-lg border border-line-strong bg-surface p-1 shadow-lg z-50">
                {filteredPatients.length > 0 ? (
                  filteredPatients.map((p) => (
                    <button
                      key={p.pid}
                      type="button"
                      onMouseDown={() => {
                        const targetEnc = Object.values(encounters).find((e) => e.patientId === p.pid)
                        if (targetEnc) {
                          navigate(`/app/enc/${targetEnc.id}`)
                        }
                      }}
                      className="flex w-full items-center justify-between rounded px-2.5 py-1.5 text-left hover:bg-sunken text-[12px]"
                    >
                      <div>
                        <div className="font-semibold text-ink">{p.fullName}</div>
                        <div className="text-[11px] text-ink-2">
                          PID: {p.pid} • {p.age}T • {p.gender}
                        </div>
                      </div>
                      <span className="text-[11px] font-mono text-ink-2">{p.bed}</span>
                    </button>
                  ))
                ) : (
                  <div className="p-2 text-[12px] text-ink-2 text-center">Không tìm thấy bệnh nhân</div>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Right Controls: Role Switcher, AI Status, Chat Drawer, Reset, Exit */}
        <div className="flex items-center gap-3">
          {/* Active Role Switcher (Enforcing Invariant #6 Authority Boundary) */}
          <div className="flex items-center rounded-lg border border-line bg-sunken p-0.5 text-[12px]">
            <button
              type="button"
              onClick={() => setActiveRole('DOCTOR')}
              className={`flex items-center gap-1.5 rounded-md px-2.5 py-1 font-medium transition-all ${
                activeRole === 'DOCTOR'
                  ? 'bg-surface font-semibold text-ink shadow-xs'
                  : 'text-ink-2 hover:text-ink'
              }`}
            >
              <Stethoscope className="h-3.5 w-3.5 text-blue-600" />
              <span>Bác sĩ điều trị</span>
            </button>
            <button
              type="button"
              onClick={() => setActiveRole('NURSE')}
              className={`flex items-center gap-1.5 rounded-md px-2.5 py-1 font-medium transition-all ${
                activeRole === 'NURSE'
                  ? 'bg-surface font-semibold text-ink shadow-xs'
                  : 'text-ink-2 hover:text-ink'
              }`}
            >
              <UserCheck className="h-3.5 w-3.5 text-emerald-600" />
              <span>Điều dưỡng</span>
            </button>
          </div>

          {/* AI Safety Mode / Degraded Mode Toggle (Invariant #7) */}
          <button
            type="button"
            onClick={() => setDegradedMode(!degradedMode)}
            className={`flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-[11px] font-semibold transition-colors ${
              degradedMode
                ? 'border-amber-500/40 bg-amber-500/10 text-amber-700'
                : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700'
            }`}
            title="Nhấp để chuyển đổi giữa Chế độ AI tiêu chuẩn và Chế độ Safe Mode (Degraded)"
          >
            {degradedMode ? (
              <>
                <AlertOctagon className="h-3.5 w-3.5" />
                <span>SAFE MODE: DEGRADED</span>
              </>
            ) : (
              <>
                <ShieldCheck className="h-3.5 w-3.5" />
                <span>AI SAFETY: ACTIVE</span>
              </>
            )}
          </button>

          {/* Knowledge Graph Explorer Button */}
          <button
            type="button"
            onClick={() => setKgModalOpen(true)}
            className="flex items-center gap-1.5 rounded-md border border-indigo-200 dark:border-indigo-800 bg-indigo-50 dark:bg-indigo-950/50 px-2.5 py-1 text-[12px] font-semibold text-indigo-700 dark:text-indigo-300 hover:bg-indigo-100 dark:hover:bg-indigo-900 transition-colors shadow-2xs"
            title="Khám phá Clinical Knowledge Graph (479 Nodes, 508 Cạnh)"
          >
            <Network className="h-3.5 w-3.5 text-indigo-600 dark:text-indigo-400" />
            <span className="hidden lg:inline">Knowledge Graph</span>
            <span className="rounded-full bg-indigo-200 dark:bg-indigo-800 px-1.5 py-0.2 text-[9px] font-mono">479</span>
          </button>

          {/* AI Contextual Chat Drawer Button */}
          <button
            type="button"
            onClick={() => setChatDrawerOpen(!chatDrawerOpen)}
            className={`flex items-center gap-1.5 rounded-md border px-3 py-1 text-[12px] font-semibold transition-all ${
              chatDrawerOpen
                ? 'border-ink bg-ink text-surface'
                : 'border-line bg-surface text-ink hover:bg-sunken'
            }`}
          >
            <Bot className="h-3.5 w-3.5 text-violet-500" />
            <span>Trợ lý AI</span>
          </button>

          {/* Reset Demo Defaults */}
          <button
            type="button"
            onClick={() => {
              if (window.confirm('Đặt lại toàn bộ dữ liệu lâm sàng về mặc định ban đầu?')) {
                resetToDemoDefaults()
              }
            }}
            className="flex items-center gap-1 rounded-md border border-line p-1.5 text-ink-2 hover:bg-sunken hover:text-ink transition-colors"
            title="Đặt lại dữ liệu Demo ban đầu"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>

          {/* Exit to Landing Page */}
          <Link
            to="/"
            className="flex items-center gap-1 rounded-md border border-line px-2.5 py-1 text-[12px] font-medium text-ink-2 hover:bg-sunken hover:text-ink transition-colors"
          >
            <LogOut className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Giới thiệu</span>
          </Link>
        </div>
      </header>

      {/* Main Body: Sidebar + Dynamic Workspace Area */}
      <div className="flex flex-1 overflow-hidden">
        {/* Sidebar Navigation */}
        <aside className="w-56 shrink-0 border-r border-line bg-sunken/40 flex flex-col justify-between p-3 hidden sm:flex">
          <div className="space-y-1">
            <div className="px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider text-ink-2">
              Điều hướng lâm sàng
            </div>
            {navLinks.map((link) => {
              const Icon = link.icon
              const isActive = location.pathname.startsWith(link.to)

              return (
                <Link
                  key={link.to}
                  to={link.to}
                  className={`flex items-center justify-between rounded-lg px-2.5 py-2 text-[13px] font-medium transition-colors ${
                    isActive
                      ? 'bg-surface font-semibold text-ink shadow-xs border border-line'
                      : 'text-ink-2 hover:bg-surface/60 hover:text-ink'
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <Icon className="h-4 w-4" />
                    <span>{link.label}</span>
                  </div>
                  {typeof link.badge === 'number' && link.badge > 0 && (
                    <span className="flex h-5 w-5 items-center justify-center rounded-full bg-red-600 font-mono text-[11px] font-bold text-white">
                      {link.badge}
                    </span>
                  )}
                </Link>
              )
            })}
          </div>

          {/* Active Session Info */}
          <div className="rounded-lg border border-line bg-surface p-2.5 text-[11px]">
            <div className="font-semibold text-ink">
              {activeRole === 'DOCTOR' ? 'BS. Phan Hoàng' : 'ĐD. Lê Thị Hương'}
            </div>
            <div className="text-ink-2 mt-0.5">
              Khoa Nội Tổng Hợp • Ca trực 24h
            </div>
            <div className="mt-2 flex items-center gap-1.5 text-[10px] text-emerald-600 font-mono font-medium">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
              <span>Event Sourcing Bất biến</span>
            </div>
          </div>
        </aside>

        {/* Dynamic Center Work Area */}
        <main className="flex-1 overflow-y-auto bg-ground flex flex-col">
          {children}
        </main>
      </div>

      {/* Contextual AI Assistant Drawer (Dockable) */}
      {activePatient && activeEncounter && (
        <ContextualChatDrawer
          patient={activePatient}
          encounter={activeEncounter}
          isOpen={chatDrawerOpen}
          onClose={() => setChatDrawerOpen(false)}
        />
      )}

      {/* Interactive Clinical Knowledge Graph Modal */}
      <KnowledgeGraphModal
        isOpen={kgModalOpen}
        onClose={() => setKgModalOpen(false)}
        patient={activePatient}
        encounter={activeEncounter}
      />
    </div>
  )
}
