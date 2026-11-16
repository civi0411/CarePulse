import { ChevronRight, MessageSquare } from 'lucide-react'
import { useState, type Dispatch } from 'react'
import { StatusLabel } from '../components/StatusLabel'
import { ROLE_ORDER, type ReviewAction, type ReviewState } from '../lib/review'
import type { VisitTab } from '../mock/chat'
import { roleLabel } from '../mock/roles'
import { MAIN_VISIT, patientByPid, visitById, visitsOfPid } from '../mock/visits'
import type { RoleId } from '../types'
import { DiagnosisStage } from './DiagnosisStage'
import { OrdersStage } from './OrdersStage'
import { PatientPanel } from './PatientPanel'
import { PlanStage } from './PlanStage'
import { ProgressionStage } from './ProgressionStage'
import type { LiveStatus } from './RecordsPage'

const tabs: { id: VisitTab; label: string; badge?: string }[] = [
  { id: 'overview', label: '1. Chẩn đoán & CURB-65', badge: 'GATE 3' },
  { id: 'orders', label: '2. Y lệnh & Phanh An toàn', badge: 'GATE 4' },
  { id: 'plan', label: '3. Kế hoạch & Lịch Chăm sóc', badge: 'NANDA' },
  { id: 'progression', label: '4. Diễn tiến & Xuất viện', badge: 'GATE 6/5' },
]

export function VisitPage({
  visitId,
  tab,
  role,
  state,
  dispatch,
  live,
  onTab,
  onRole,
  onOpenVisit,
  onBack,
  onAsk,
}: {
  visitId: string
  tab: VisitTab
  role: RoleId
  state: ReviewState
  dispatch: Dispatch<ReviewAction>
  live: LiveStatus
  onTab: (t: VisitTab) => void
  onRole: (r: RoleId) => void
  onOpenVisit: (id: string) => void
  onBack: () => void
  onAsk: (visitId: string) => void
}) {
  const visit = visitById(visitId) ?? visitById(MAIN_VISIT)!
  const patient = patientByPid(visit.pid)
  const siblings = visitsOfPid(visit.pid)
  const isMain = visit.id === MAIN_VISIT

  // Clinical Gates Local State
  const [gate3Approved, setGate3Approved] = useState(false)
  const [gate6Approved, setGate6Approved] = useState(false)
  const [gate5Approved, setGate5Approved] = useState(false)

  const notBuilt = (
    <div className="rounded-lg border border-line-strong bg-sunken p-5">
      <p className="font-semibold text-ink">Visit này là hồ sơ lưu trữ tham chiếu</p>
      <p className="mt-1 max-w-[62ch] text-[14px] text-ink-2">
        Để trải nghiệm quy trình tương tác lâm sàng 4 bước đầy đủ, hãy mở visit hiện tại{' '}
        <span className="font-mono font-semibold text-ink">{MAIN_VISIT}</span>.
      </p>
      <button
        type="button"
        onClick={() => onOpenVisit(MAIN_VISIT)}
        className="mt-3 rounded-md border border-ink bg-ink px-3.5 py-1.5 text-[14px] font-medium text-surface hover:bg-ink-2"
      >
        Mở visit {MAIN_VISIT} (Khoa Nội)
      </button>
    </div>
  )

  return (
    <div className="mx-auto max-w-[1240px] px-4 py-4 sm:px-6">
      {/* Breadcrumb Navigation */}
      <nav aria-label="Đường dẫn" className="flex items-center gap-1.5 text-[13px] text-ink-3">
        <button type="button" onClick={onBack} className="underline underline-offset-2 hover:text-ink">
          Hồ sơ bệnh án
        </button>
        <ChevronRight size={13} aria-hidden />
        <span className="font-mono text-ink">{visit.id}</span>
        <span className="text-ink-3">·</span>
        <span className="text-ink-2">{patient?.name}</span>
      </nav>

      {/* Top Visit Banner */}
      <div className="mt-2.5 rounded-lg border border-line bg-surface p-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-bold text-ink">{patient?.name}</h1>
              <span className="font-mono text-xs font-semibold text-ink-3">
                (PID {visit.pid})
              </span>
            </div>
            <p className="mt-0.5 text-[14px] text-ink-2">
              {patient?.sex}, {patient?.age} tuổi · {visit.ward} · Vào viện:{' '}
              <span className="tnum font-medium text-ink">{visit.admitted}</span>
              {visit.discharged && (
                <>
                  , Ra viện: <span className="tnum font-medium text-ink">{visit.discharged}</span>
                </>
              )}
            </p>
            <p className="mt-1 font-medium text-ink">{visit.diagnosis}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <StatusLabel
              kind={isMain ? live.orders.kind : visit.status === 'Đang điều trị' ? 'pending' : 'info'}
              label={isMain ? `Y lệnh: ${live.orders.label}` : visit.status}
            />
            <button
              type="button"
              onClick={() => onAsk(visit.id)}
              className="inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface px-3 py-1.5 text-[13px] font-medium text-ink hover:border-ink"
            >
              <MessageSquare size={14} aria-hidden />
              Hỏi AI về ca này
            </button>
          </div>
        </div>

        {/* Previous visits continuity strip */}
        <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-line/70 pt-2.5 text-[13px]">
          <span className="text-ink-3">Các đợt điều trị của bệnh nhân này:</span>
          {siblings.map((s) => (
            <button
              key={s.id}
              type="button"
              aria-current={s.id === visit.id ? 'page' : undefined}
              onClick={() => onOpenVisit(s.id)}
              className={`rounded border px-2.5 py-0.5 text-xs font-medium transition-colors ${
                s.id === visit.id
                  ? 'border-ink bg-ink text-surface'
                  : 'border-line bg-surface text-ink-2 hover:border-ink hover:text-ink'
              }`}
            >
              <span className="font-mono">{s.id}</span> ({s.admitted}) · {s.diagnosis}
            </button>
          ))}
        </div>
      </div>

      {/* Main Tab Bar & Prominent Role Switcher */}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
        {/* 4 Causal Workflow Tabs */}
        <div
          role="tablist"
          aria-label="Các bước quy trình lâm sàng"
          className="inline-flex flex-wrap rounded-lg border border-line-strong bg-surface p-0.5"
        >
          {tabs.map((t) => (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={tab === t.id}
              onClick={() => onTab(t.id)}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-[14px] font-medium transition-colors ${
                tab === t.id
                  ? 'bg-ink text-surface'
                  : 'text-ink-2 hover:bg-sunken hover:text-ink'
              }`}
            >
              <span>{t.label}</span>
              {t.badge && (
                <span
                  className={`rounded px-1.5 py-0.2 font-mono text-[10px] ${
                    tab === t.id ? 'bg-surface/20 text-surface' : 'bg-sunken text-ink-3'
                  }`}
                >
                  {t.badge}
                </span>
              )}
            </button>
          ))}
        </div>

        {/* Role Switcher: Doctor vs Nurse */}
        <div className="flex items-center gap-2">
          <span className="text-[13px] font-medium text-ink-3">Thao tác với vai:</span>
          <div
            role="radiogroup"
            aria-label="Chọn vai lâm sàng"
            className="inline-flex rounded-lg border border-line-strong bg-surface p-0.5"
          >
            {ROLE_ORDER.map((r) => (
              <button
                key={r}
                type="button"
                role="radio"
                aria-checked={role === r}
                onClick={() => onRole(r)}
                className={`rounded-md px-3 py-1 text-[13px] font-medium transition-colors ${
                  role === r
                    ? 'bg-ink text-surface'
                    : 'text-ink-2 hover:bg-sunken hover:text-ink'
                }`}
              >
                {roleLabel[r]}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Master 2-Column Clinical Workspace */}
      <div className="mt-4">
        {isMain ? (
          <div className="grid gap-5 lg:grid-cols-[18.5rem_minmax(0,1fr)] items-start">
            {/* Sticky Left Column: Patient Summary Panel */}
            <div className="lg:sticky lg:top-4 self-start">
              <PatientPanel
                visitId={visit.id}
                pid={visit.pid}
                onOpenVisit={onOpenVisit}
              />
            </div>

            {/* Right Column: Active Clinical Stage */}
            <main className="min-w-0">
              {/* Stage 1: Diagnosis & CURB-65 */}
              <div hidden={tab !== 'overview'}>
                <DiagnosisStage
                  role={role}
                  gate3Approved={gate3Approved}
                  onApproveGate3={() => setGate3Approved(true)}
                  onNavigateToOrders={() => onTab('orders')}
                />
              </div>

              {/* Stage 2: Orders & Safety Shield */}
              <div hidden={tab !== 'orders'}>
                <OrdersStage
                  state={state}
                  dispatch={dispatch}
                  role={role}
                  onNavigateToPlan={() => onTab('plan')}
                />
              </div>

              {/* Stage 3: Nursing Care Plan & Timeline */}
              <div hidden={tab !== 'plan'}>
                <PlanStage
                  state={state}
                  dispatch={dispatch}
                  role={role}
                />
              </div>

              {/* Stage 4: Day 3 Evolution & Discharge */}
              <div hidden={tab !== 'progression'}>
                <ProgressionStage
                  role={role}
                  gate6Approved={gate6Approved}
                  onApproveGate6={() => setGate6Approved(true)}
                  gate5Approved={gate5Approved}
                  onApproveGate5={() => setGate5Approved(true)}
                />
              </div>
            </main>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="grid gap-5 lg:grid-cols-[18.5rem_minmax(0,1fr)]">
              <PatientPanel visitId={visit.id} pid={visit.pid} onOpenVisit={onOpenVisit} />
              <div className="space-y-4">
                <section className="rounded-lg border border-line bg-surface p-4">
                  <h2 className="text-sm font-semibold text-ink">Tóm tắt hồ sơ lưu trữ</h2>
                  <p className="mt-1.5 text-[14px] text-ink-2">{visit.summary}</p>
                </section>
                {notBuilt}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
