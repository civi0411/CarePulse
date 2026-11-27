// Không gian Làm việc Điều dưỡng Tại giường (Tách 3 Phân khu sạch sẽ — Mở thẳng MAR 24h & Nhập Sinh hiệu)
import {
  Activity,
  ClipboardList,
  Clock,
  NotebookPen,
  RefreshCw,
  Sparkles,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { Button } from '../components/ui/button'
import type { CareNote } from '../lib/api'
import type { RoleKey } from '../lib/roles'
import { cn } from '../lib/utils'
import { ward, type CaseRecord, type Sheet } from '../lib/ward'
import { ErrorNote } from './bits'
import { CarePlanTree } from './CarePlanTree'
import { NoteSheet } from './NoteSheet'
import { NursingPlan, NursingTaskBoard, QuickBedsideVitalsBar } from './NursingPlan'

export type NursingSubTab = 'mar' | 'plan' | 'note'

export function UnifiedNursing({
  cid,
  role,
  sheet,
  rec,
  onToast,
  onChanged,
  initialSubTab = 'mar',
}: {
  cid: string
  role: RoleKey
  sheet: Sheet
  rec: CaseRecord
  onToast: (m: string) => void
  onChanged: () => void
  initialSubTab?: NursingSubTab
}) {
  const [subTab, setSubTab] = useState<NursingSubTab>(initialSubTab)
  const [note, setNote] = useState<CareNote | null>(null)
  const [noteErr, setNoteErr] = useState<string | null>(null)
  const [noteReloadKey, setNoteReloadKey] = useState(0)
  const [loadingNote, setLoadingNote] = useState(false)

  const primaryDx = rec.diagnoses.find((d) => d.primary) ?? rec.diagnoses[0]
  const deviceLedgerEnabled = Boolean(rec.ward_feature_config?.bedside_device_ledger_enabled)

  useEffect(() => { setSubTab(initialSubTab) }, [initialSubTab])

  useEffect(() => {
    if (subTab !== 'note') return
    let alive = true
    setLoadingNote(true)
    ward
      .note(cid)
      .then((r) => {
        if (!alive) return
        setNote(r.note)
        setNoteErr(null)
      })
      .catch((e) => {
        if (!alive) return
        setNoteErr(e instanceof Error ? e.message : 'Không tải được phiếu chăm sóc')
      })
      .finally(() => {
        if (alive) setLoadingNote(false)
      })
    return () => { alive = false }
  }, [cid, subTab, noteReloadKey, sheet.version])

  return (
    <div className="grid gap-3.5">
      {/* Thanh 3 Phân khu Điều dưỡng rõ ràng */}
      <section className="rounded-xl border border-line bg-card p-3">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
          <div className="inline-flex flex-wrap rounded-xl bg-soft p-1 border border-line/60" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={subTab === 'mar'}
              onClick={() => setSubTab('mar')}
              className={cn(
                'flex items-center gap-1.5 rounded-lg px-3 py-2 text-[13px] font-semibold transition-all cursor-pointer min-h-[40px]',
                subTab === 'mar' ? 'bg-card text-ink shadow-xs' : 'text-muted hover:text-ink',
              )}
            >
              <Clock className="size-4 text-sky" />
              <span>1. MAR 24h & Sinh hiệu</span>
            </button>

            <button
              type="button"
              role="tab"
              aria-selected={subTab === 'plan'}
              onClick={() => setSubTab('plan')}
              className={cn(
                'flex items-center gap-1.5 rounded-lg px-3 py-2 text-[13px] font-semibold transition-all cursor-pointer min-h-[40px]',
                subTab === 'plan' ? 'bg-card text-ink shadow-xs' : 'text-muted hover:text-ink',
              )}
            >
              <ClipboardList className="size-4 text-ok" />
              <span>2. Kế hoạch NANDA & SOP</span>
            </button>

            <button
              type="button"
              role="tab"
              aria-selected={subTab === 'note'}
              onClick={() => setSubTab('note')}
              className={cn(
                'flex items-center gap-1.5 rounded-lg px-3 py-2 text-[13px] font-semibold transition-all cursor-pointer min-h-[40px]',
                subTab === 'note' ? 'bg-card text-ink shadow-xs' : 'text-muted hover:text-ink',
              )}
            >
              <NotebookPen className="size-4 text-sky" />
              <span>3. Mẫu 37/BV2 – 38/BV2 (TT 32/2023)</span>
            </button>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            {subTab === 'note' && (
              <Button size="sm" variant="ghost" onClick={() => setNoteReloadKey((k) => k + 1)}>
                <RefreshCw className="size-3.5 mr-1" /> Đồng bộ Y lệnh
              </Button>
            )}
          </div>
        </div>
      </section>

      {/* Phân khu 1 (Mặc định): Thực hiện Y lệnh MAR 24h & Nhập Sinh hiệu / Foley tại giường */}
      {subTab === 'mar' && (
        <div className="grid gap-3.5">
          <QuickBedsideVitalsBar key={cid} cid={cid} rec={rec} onToast={onToast} onChanged={onChanged} />
          <NursingTaskBoard cid={cid} role={role} rec={rec} sheetVersion={sheet.version} onToast={onToast} onChanged={onChanged} />
          {deviceLedgerEnabled && rec.clinicalBrief?.bedside_devices && rec.clinicalBrief.bedside_devices.length > 0 && (
            <section className="rounded-xl border border-line bg-card p-3.5 text-[12.5px]">
              <h3 className="m-0 mb-2 flex items-center gap-1.5 text-[14px] font-bold text-ink">
                <Activity className="size-4 text-sky" /> Sổ Theo dõi Thiết bị Tại giường (Đã bật theo cấu hình viện)
              </h3>
              <div className="grid gap-2 sm:grid-cols-3">
                {rec.clinicalBrief.bedside_devices.map((dev) => (
                  <div key={dev.device_id} className="rounded-lg border border-line bg-paper p-2.5">
                    <b className="text-ink">{dev.label}</b>
                    <div className="text-muted">{dev.current_reading}</div>
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>
      )}

      {/* Phân khu 2: Kế hoạch Chăm sóc NANDA-I, NIC, NOC & Cây SOP CP03 */}
      {subTab === 'plan' && (
        <div className="grid gap-3.5">
          <NursingPlan
            cid={cid}
            role={role}
            version={sheet.version}
            onToast={onToast}
            onChanged={onChanged}
          />
          {primaryDx && <CarePlanTree icd={primaryDx.icd10} />}
        </div>
      )}

      {/* Phân khu 3: Phiếu Theo dõi & Chăm sóc Thông tư 32/2023/TT-BYT (Mẫu 37/BV2 – 38/BV2) */}
      {subTab === 'note' && (
        <div className="grid gap-3">
          {noteErr && <ErrorNote msg={noteErr} onClose={() => setNoteErr(null)} />}
          {loadingNote && !note && (
            <div className="rounded-xl border border-line bg-card p-8 text-center text-muted">
              <RefreshCw className="size-5 animate-spin mx-auto mb-2 text-sky" />
              Đang tổng hợp Phiếu theo dõi & chăm sóc (Mẫu 37/BV2 – 38/BV2, TT 32/2023/TT-BYT)...
            </div>
          )}
          {note && (
            <div className="grid gap-2">
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-paper border border-line px-3 py-2 text-[12.5px]">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-ink">Trạng thái Y lệnh:</span>
                  <span className={cn('rounded-full px-2 py-0.5 text-[11px] font-semibold', note.ordersOfficial ? 'bg-ok-soft text-ok' : 'bg-warn-soft text-warn')}>
                    {note.ordersOfficial ? 'Y lệnh Chính thức' : 'Y lệnh Bản nháp'}
                  </span>
                  {!note.ordersOfficial && <span className="text-muted">(Cột thực hiện sẽ điền đủ sau khi Bác sĩ ký duyệt)</span>}
                </div>
                <Button size="sm" variant="ghost" onClick={() => { setNoteReloadKey((x) => x + 1); onToast('Đang đồng bộ phiếu theo MAR mới nhất...') }}>
                  <Sparkles className="size-3.5 mr-1" /> Đồng bộ từ MAR & Y lệnh
                </Button>
              </div>
              <NoteSheet key={`${cid}-${noteReloadKey}-${sheet.version}`} note={note} onToast={onToast} />
            </div>
          )}
        </div>
      )}
    </div>
  )
}
