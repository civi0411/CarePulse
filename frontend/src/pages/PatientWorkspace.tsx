// Không gian Bệnh án Chung Thống Nhất:
//  - 1 cột nội dung chính rộng rãi, bỏ rail trái & chat phải ghim cứng.
//  - Đổi ca nhanh & Trợ lý AI mở bằng SlideDrawer 1 chạm.
//  - Tích hợp 1 nút In BYT thống nhất, Giả lập CLS & Xuất viện (GATE_5).
import {
  AlertCircle,
  ArrowLeft,
  ChevronDown,
  ClipboardList,
  FileText,
  History,
  LayoutList,
  LogOut,
  MoreHorizontal,
  Printer,
  Search,
  ShieldAlert,
  Sparkles,
  TestTube,
} from 'lucide-react'
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import { Button } from '../components/ui/button'
import { SlideDrawer, StatusBadge } from '../components/ui/clinical'
import type { RoleKey } from '../lib/roles'
import { cn } from '../lib/utils'
import { GateLifecycleCalculator } from '../domain/policies/gateLifecycleCalculator'
import { policyFor } from '../domain/policies/rolePolicy'
import { AccessibleDialog } from '../presentation/design-system/AccessibleDialog'
import { GateStepper } from '../presentation/design-system/GateStepper'
import { ward, type CaseListItem } from '../lib/ward'
import { Activity } from '../ward/Activity'
import { ErrorNote } from '../ward/bits'
import { RoleCtx, WorkspaceCtx } from '../ward/CaseAnswer'
import { ClsSimulationModal } from '../ward/ClsSimulationModal'
import { useCarePlan, useCase } from '../ward/live'
import { Overview } from '../ward/Overview'
import { PrintTemplatesModal, type TemplateId } from '../ward/PrintTemplates'
import type { WorkTab } from '../ward/tabs'

const Orders = lazy(() => import('../ward/Orders').then((m) => ({ default: m.Orders })))
const UnifiedNursing = lazy(() => import('../ward/UnifiedNursing').then((m) => ({ default: m.UnifiedNursing })))

const TABS: { key: WorkTab; label: string; icon: typeof FileText }[] = [
  { key: 'overview', label: '1. Tổng quan & Chẩn đoán', icon: LayoutList },
  { key: 'orders', label: '2. Y lệnh & An toàn Thuốc', icon: FileText },
  { key: 'nursing', label: '3. MAR 24h & Chăm sóc', icon: ClipboardList },
  { key: 'history', label: '4. Nhật ký', icon: History },
]

export function PatientWorkspace({
  cid,
  cases,
  role,
  tab,
  setTab,
  onBack,
  onSwitch,
  onToast,
  onOpenAi,
}: {
  cid: string
  cases: CaseListItem[] | null
  role: RoleKey
  tab: WorkTab | null
  setTab: (t: WorkTab | null) => void
  onBack: () => void
  onSwitch: (id: string) => void
  onToast: (m: string) => void
  onOpenAi: () => void
}) {
  const { rec, sheet, err, update, reload } = useCase(cid, role)
  const { plan } = useCarePlan(cid)
  const [bedDrawerOpen, setBedDrawerOpen] = useState(false)
  const [bedFilter, setBedFilter] = useState('')
  const [printTemplate, setPrintTemplate] = useState<TemplateId | null>(null)
  const [clsSimOpen, setClsSimOpen] = useState(false)
  const [toolsOpen, setToolsOpen] = useState(false)
  const [discharging, setDischarging] = useState(false)
  const [dischargeConfirmOpen, setDischargeConfirmOpen] = useState(false)
  const policy = policyFor(role)
  const toolsRef = useRef<HTMLDivElement>(null)

  const head = cases?.find((c) => c.id === cid) ?? null
  const effectiveTab: WorkTab = tab === 'plan' || tab === 'note' ? 'nursing' : (tab ?? 'overview')

  const logged = useRef('')
  useEffect(() => {
    if (logged.current === cid) return
    logged.current = cid
    ward.viewed(cid).catch(() => {})
  }, [cid])

  useEffect(() => {
    setBedDrawerOpen(false)
    setToolsOpen(false)
  }, [cid])

  useEffect(() => {
    if (!toolsOpen) return
    const onDown = (e: MouseEvent) => {
      if (toolsRef.current && !toolsRef.current.contains(e.target as Node)) setToolsOpen(false)
    }
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [toolsOpen])

  const openTab = useMemo(() => (t: WorkTab) => setTab(t), [setTab])
  const ws = useMemo(() => ({ openTab }), [openTab])

  const dx = rec ? rec.diagnoses.find((d) => d.primary) ?? rec.diagnoses[0] : null
  const egfrLab = rec?.labs.find((l) => l.loinc === '33914-3' || l.name.toLowerCase().includes('egfr'))
  const isRetrievalDegraded = rec?.evidenceBundle?.retrieval_mode === 'DEGRADED'

  const filteredBeds = useMemo(() => {
    const q = bedFilter.trim().toLowerCase()
    const list = cases ?? []
    if (!q) return list.slice(0, 60)
    return list
      .filter(
        (c) =>
          c.label.toLowerCase().includes(q)
          || c.id.toLowerCase().includes(q)
          || c.patientId.toLowerCase().includes(q)
          || (c.room || '').toLowerCase().includes(q)
          || (c.bed || '').toLowerCase().includes(q)
          || c.diagnoses.some((d) => d.icd10.toLowerCase().includes(q)),
      )
      .slice(0, 60)
  }, [cases, bedFilter])

  const tabHints: Partial<Record<WorkTab, string>> = {}
  if (sheet) {
    const s = sheet.summary
    tabHints.orders = sheet.status === 'official' ? 'Chính thức' : s.blocked ? `${s.blocked} chặn` : s.lines ? `${s.fullyConfirmed}/${s.lines}` : undefined
  }
  if (plan) {
    tabHints.nursing = plan.locked ? 'Chờ duyệt' : plan.plan ? `v${plan.plan.version}` : undefined
  }

  const handleDischarge = async () => {
    setToolsOpen(false)
    setDischarging(true)
    try {
      const res = await ward.discharge(cid)
      onToast(`Đã chốt xuất viện ca ${head?.label ?? cid} (lưu trữ TTL ${res.ttl_hours}h).`)
      reload()
      setPrintTemplate('discharge_summary_01')
    } catch (e) {
      onToast(e instanceof Error ? e.message : 'Không chốt xuất viện được')
    } finally {
      setDischarging(false)
    }
  }

  return (
    <RoleCtx.Provider value={role}>
      <WorkspaceCtx.Provider value={ws}>
        <div className="flex min-h-0 flex-1 flex-col bg-bg">
          {/* Dải Thông Tin Bệnh Nhân Ghim + Thanh Tab */}
          <header className="sticky top-0 z-10 border-b border-line bg-paper px-3 pt-2 sm:px-6 shrink-0">
            <div className="mx-auto max-w-6xl">
              <div className="flex flex-wrap items-center justify-between gap-2 pb-2">
                <div className="flex min-w-0 flex-wrap items-center gap-2">
                  <Button size="sm" variant="ghost" onClick={onBack} className="!px-2">
                    <ArrowLeft className="size-4" />
                    <span className="hidden sm:inline">Danh sách</span>
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => setBedDrawerOpen(true)} className="!px-2.5">
                    <span>Đổi ca ({cases?.length ?? 0})</span>
                    <ChevronDown className="size-3.5 text-muted" />
                  </Button>

                  <div className="min-w-0 flex flex-wrap items-center gap-x-2 gap-y-1 pl-1">
                    <h1 className="m-0 text-[16px] font-bold text-ink">{head?.label ?? rec?.label ?? cid}</h1>
                    <span className="text-[12.5px] text-muted tabular-nums">
                      {head ? `${head.sex}, ${head.age ?? '?'}t · ${head.room} ${head.bed} · Ngày ${head.treatmentDay}` : ''}
                      {rec?.weightKg ? ` · ${rec.weightKg} kg` : ''}
                    </span>
                    {dx && (
                      <span className="rounded border border-line bg-soft px-1.5 py-0.5 font-mono text-[11.5px] text-ink-2">
                        {dx.icd10} · {dx.title.split(' (')[0]}
                      </span>
                    )}
                    {(head?.allergies?.length || rec?.allergies?.length) ? (
                      <StatusBadge tone="danger">
                        <AlertCircle className="size-3" /> Dị ứng: {(rec?.allergies || head?.allergies || []).join(', ')}
                      </StatusBadge>
                    ) : (
                      <StatusBadge tone="neutral">Không dị ứng</StatusBadge>
                    )}
                    {egfrLab && (
                      <StatusBadge tone={egfrLab.value < 50 ? 'warn' : 'neutral'}>
                        eGFR {egfrLab.value}
                      </StatusBadge>
                    )}
                    {rec?.dischargedAt && <StatusBadge tone="ok">Đã ra viện</StatusBadge>}
                  </div>
                </div>

                {/* Thanh hành động góc phải */}
                <div className="flex items-center gap-1.5 shrink-0">
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setPrintTemplate(effectiveTab === 'nursing' ? 'nursing_care_sheet_09' : 'inpatient_treatment_sheet')}
                  >
                    <Printer className="size-3.5" />
                    <span className="hidden sm:inline">In biểu mẫu</span>
                  </Button>
                  <Button size="sm" onClick={onOpenAi}>
                    <Sparkles className="size-3.5" />
                    <span>Hỏi AI ca này</span>
                  </Button>

                  <div ref={toolsRef} className="relative">
                    <Button
                      size="icon-sm"
                      variant="outline"
                      aria-label="Công cụ ca bệnh"
                      aria-expanded={toolsOpen}
                      onClick={() => setToolsOpen((o) => !o)}
                    >
                      <MoreHorizontal className="size-4" />
                    </Button>
                    {toolsOpen && (
                      <div className="absolute right-0 z-30 mt-1 w-60 rounded-xl border border-line bg-card p-1.5 text-[13px] shadow-lg">
                        {policy.canOrderCls() && (
                          <button
                            type="button"
                            onClick={() => { setToolsOpen(false); setClsSimOpen(true) }}
                            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-ink hover:bg-soft cursor-pointer"
                          >
                            <TestTube className="size-4 text-sky" />
                            <span>Mô phỏng LIS/PACS trả CLS</span>
                          </button>
                        )}
                        {policy.canDischargePatient() && (
                          <button
                            type="button"
                            disabled={discharging}
                            onClick={() => { setToolsOpen(false); setDischargeConfirmOpen(true) }}
                            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-ink hover:bg-soft cursor-pointer disabled:opacity-50"
                          >
                            <LogOut className="size-4 text-ok" />
                            <span>{discharging ? 'Đang chốt xuất viện…' : 'Chốt Xuất viện & Mẫu 01'}</span>
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              </div>

              {/* Thanh 4 Tab Cố Định Chung */}
              <nav className="-mb-px flex gap-1 overflow-x-auto" aria-label="Phân khu hồ sơ bệnh án">
                {TABS.map((t) => {
                  const active = effectiveTab === t.key
                  return (
                    <button
                      key={t.key}
                      type="button"
                      onClick={() => openTab(t.key)}
                      aria-current={active ? 'page' : undefined}
                      className={cn(
                        'inline-flex items-center gap-1.5 whitespace-nowrap border-b-2 px-3 py-2 text-[13px] font-semibold cursor-pointer transition-colors',
                        active
                          ? 'border-sky text-sky-ink'
                          : 'border-transparent text-muted hover:text-ink hover:border-line-2',
                      )}
                    >
                      <t.icon className="size-3.5 shrink-0" aria-hidden />
                      <span>{t.label}</span>
                      {tabHints[t.key] && (
                        <span className="rounded-full bg-soft px-1.5 py-0.5 text-[11px] font-medium text-ink-2 tabular-nums">
                          {tabHints[t.key]}
                        </span>
                      )}
                    </button>
                  )
                })}
              </nav>
            </div>
          </header>

          {rec && (
            <GateStepper
              gates={GateLifecycleCalculator.evaluate(rec, sheet, Boolean(head?.dischargedAt))}
            />
          )}

          {/* Nội dung chính rộng rãi (1 cột tập trung) */}
          <div className="min-h-0 flex-1 overflow-y-auto">
            <div className="mx-auto w-full max-w-6xl p-4 sm:p-6">
              {isRetrievalDegraded && (
                <div role="alert" className="mb-4 flex items-center gap-2 rounded-xl border border-warn/40 bg-warn-soft px-3.5 py-2.5 text-[12.5px] text-warn">
                  <ShieldAlert className="size-4 shrink-0" />
                  <span>
                    <b>Chế độ tra cứu dự phòng:</b> Kho vector tạm gián đoạn — chỉ dùng quy tắc chuẩn cố định.
                  </span>
                </div>
              )}
              {err && <ErrorNote msg={err} onClose={reload} />}
              {!rec || !sheet ? (
                !err && <p className="note m-0">Đang tải hồ sơ lâm sàng…</p>
              ) : (
                <Suspense fallback={<p className="note m-0">Đang tải phân khu…</p>}>
                  {effectiveTab === 'overview' && (
                    <Overview
                      key={cid}
                      rec={rec}
                      onReload={reload}
                      onToast={onToast}
                      onOpenTab={(t) => setTab(t)}
                      onOpenAssistant={onOpenAi}
                    />
                  )}
                  {effectiveTab === 'orders' && (
                    <Orders key={cid} cid={cid} role={role} sheet={sheet} rec={rec} onSheet={update} onReload={reload} onToast={onToast} />
                  )}
                  {effectiveTab === 'nursing' && (
                    <UnifiedNursing
                      key={cid}
                      cid={cid}
                      role={role}
                      sheet={sheet}
                      rec={rec}
                      onToast={onToast}
                      onChanged={reload}
                      initialSubTab={tab === 'note' ? 'note' : 'mar'}
                    />
                  )}
                  {effectiveTab === 'history' && <Activity key={cid} cid={cid} />}
                </Suspense>
              )}
            </div>
          </div>
        </div>

        {/* Ngăn Trái: Đổi nhanh 100 Giường bệnh */}
        <SlideDrawer
          open={bedDrawerOpen}
          onClose={() => setBedDrawerOpen(false)}
          side="left"
          widthClass="w-full sm:w-[340px]"
          title={`Chuyển nhanh Giường (${cases?.length ?? 0} ca)`}
        >
          <div className="border-b border-line p-3 shrink-0">
            <label className="relative block">
              <Search className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted" aria-hidden />
              <input
                type="search"
                value={bedFilter}
                onChange={(e) => setBedFilter(e.target.value)}
                placeholder="Tìm tên, mã ca, phòng, ICD-10…"
                className="h-9 w-full rounded-lg border border-line bg-paper pr-2 pl-8 text-[13px] outline-none focus:border-sky"
              />
            </label>
          </div>
          <ul className="m-0 min-h-0 flex-1 list-none overflow-y-auto p-2 space-y-1">
            {filteredBeds.map((c) => {
              const active = c.id === cid
              const isRed = c.orders.blocked > 0
              const isAmber = !isRed && (c.orders.warnings > 0 || c.orders.status !== 'official' || c.openRequests > 0)
              const bDx = c.diagnoses.find((d) => d.primary) ?? c.diagnoses[0]
              return (
                <li key={c.id}>
                  <button
                    type="button"
                    onClick={() => { setBedDrawerOpen(false); onSwitch(c.id) }}
                    className={cn(
                      'flex w-full items-start gap-2.5 rounded-lg border px-3 py-2 text-left cursor-pointer transition-colors',
                      active ? 'border-sky bg-sky-soft/60' : 'border-transparent hover:bg-soft',
                    )}
                  >
                    <span
                      className={cn('mt-1.5 size-2 shrink-0 rounded-full', isRed ? 'bg-danger' : isAmber ? 'bg-warn' : 'bg-ok')}
                      aria-hidden
                    />
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-1 text-[13px] font-semibold text-ink">
                        <span className="truncate">{c.label}</span>
                        <span className="font-mono text-[11px] font-normal text-muted shrink-0">{c.room}·{c.bed}</span>
                      </div>
                      <div className="truncate text-[11.5px] text-muted">
                        {bDx ? `${bDx.icd10} · ${bDx.title.split(' (')[0]}` : c.patientId}
                      </div>
                    </div>
                  </button>
                </li>
              )
            })}
          </ul>
          {(cases?.length ?? 0) > 60 && !bedFilter.trim() && (
            <div className="border-t border-line bg-paper px-3 py-2 text-[11.5px] text-muted shrink-0">
              Hiển thị 60 / {cases?.length ?? 0} ca đầu tiên — nhập tên, phòng hoặc ICD-10 để lọc toàn bộ.
            </div>
          )}
        </SlideDrawer>

        {printTemplate && rec && sheet && (
          <PrintTemplatesModal
            onClose={() => setPrintTemplate(null)}
            rec={rec}
            sheet={sheet}
            initialTemplate={printTemplate}
          />
        )}

        <AccessibleDialog
          open={dischargeConfirmOpen}
          title="Xác nhận Chốt Xuất viện (GATE 5)"
          onClose={() => {
            if (!discharging) setDischargeConfirmOpen(false)
          }}
        >
          <p className="m-0 text-[13.5px] text-ink-2 leading-relaxed">
            Thao tác này sẽ đóng đợt điều trị nội trú của người bệnh <b>{head?.label ?? cid}</b> và sinh Tổng kết bệnh án (Mẫu 01/BV-BYT). Bạn chắc chắn muốn tiếp tục?
          </p>
          <div className="mt-4 flex justify-end gap-2">
            <Button variant="outline" disabled={discharging} onClick={() => setDischargeConfirmOpen(false)}>
              Hủy
            </Button>
            <Button
              disabled={discharging}
              onClick={() => {
                setDischargeConfirmOpen(false)
                void handleDischarge()
              }}
            >
              {discharging ? 'Đang xử lý…' : 'Xác nhận Xuất viện'}
            </Button>
          </div>
        </AccessibleDialog>

        {clsSimOpen && (
          <ClsSimulationModal
            open={clsSimOpen}
            cid={cid}
            onClose={() => setClsSimOpen(false)}
            onToast={onToast}
            onSuccess={() => { reload(); onToast('Đã cập nhật sự kiện CLS mới vào hồ sơ.') }}
          />
        )}
      </WorkspaceCtx.Provider>
    </RoleCtx.Provider>
  )
}
