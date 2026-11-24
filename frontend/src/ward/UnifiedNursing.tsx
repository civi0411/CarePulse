// Không gian Làm việc Điều dưỡng Hợp nhất (Unified Clinical Nursing Workspace)
// Tích hợp liền mạch:
// 1. Kế hoạch chăm sóc NANDA-I / NIC / NOC & Lịch trình nhiệm vụ điều dưỡng 24h (MAR JCI IPSG 1-3)
// 2. Phiếu chăm sóc người bệnh (Mẫu số 09/BV-01 / Thông tư 32/2023/TT-BYT)
// 3. Cây phác đồ chuẩn quy trình kỹ thuật CP03
// 4. In ấn trực tiếp biểu mẫu Điều dưỡng & Bảng MAR 24h
import {
  ClipboardList,
  NotebookPen,
  Printer,
  RefreshCw,
  Sparkles,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { Button } from '../components/ui/button'
import type { CareNote } from '../lib/api'
import type { RoleKey } from '../lib/roles'
import { ward, type CaseRecord, type Sheet } from '../lib/ward'
import { cn } from '../lib/utils'
import { ErrorNote } from './bits'
import { CarePlanTree } from './CarePlanTree'
import { NoteSheet } from './NoteSheet'
import { NursingPlan } from './NursingPlan'
import { PrintTemplatesModal } from './PrintTemplates'

export type NursingSubTab = 'plan' | 'note'

export function UnifiedNursing({
  cid,
  role,
  sheet,
  rec,
  onToast,
  onChanged,
  initialSubTab = 'plan',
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
  const [printModalOpen, setPrintModalOpen] = useState(false)
  const [loadingNote, setLoadingNote] = useState(false)

  const primaryDx = rec.diagnoses.find((d) => d.primary) ?? rec.diagnoses[0]

  // Tải hoặc làm mới dữ liệu Phiếu chăm sóc Mẫu 09
  useEffect(() => {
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
        setNoteErr(e instanceof Error ? (e instanceof Error ? e.message : String(e)) : 'Không tải được phiếu chăm sóc')
      })
      .finally(() => {
        if (alive) setLoadingNote(false)
      })
    return () => {
      alive = false
    }
  }, [cid, noteReloadKey])

  return (
    <div className="grid gap-3.5 animate-in fade-in-50">
      {/* Thanh Điều hướng & Thao tác Nghiệp vụ Điều dưỡng Hợp nhất */}
      <section className="rounded-2xl border border-line bg-card p-3 shadow-xs">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          {/* Segmented Control */}
          <div className="inline-flex rounded-xl bg-soft p-1 border border-line/60" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={subTab === 'plan'}
              onClick={() => setSubTab('plan')}
              className={cn(
                'flex items-center gap-2 rounded-lg px-3.5 py-1.5 text-[13px] font-semibold transition-all cursor-pointer',
                subTab === 'plan'
                  ? 'bg-card text-ink shadow-xs'
                  : 'text-muted hover:text-ink'
              )}
            >
              <ClipboardList className="size-4 text-[var(--mint-ink)]" />
              <span>1. Kế hoạch & MAR 24h</span>
            </button>

            <button
              type="button"
              role="tab"
              aria-selected={subTab === 'note'}
              onClick={() => setSubTab('note')}
              className={cn(
                'flex items-center gap-2 rounded-lg px-3.5 py-1.5 text-[13px] font-semibold transition-all cursor-pointer',
                subTab === 'note'
                  ? 'bg-card text-ink shadow-xs'
                  : 'text-muted hover:text-ink'
              )}
            >
              <NotebookPen className="size-4 text-sky-600" />
              <span>2. Phiếu chăm sóc (Mẫu 09)</span>
            </button>
          </div>

          {/* Quick Actions */}
          <div className="flex items-center gap-2 flex-wrap">
            <Button
              size="sm"
              variant="outline"
              className="border-line text-ink hover:bg-soft text-[12.5px] font-medium"
              onClick={() => setPrintModalOpen(true)}
            >
              <Printer className="size-3.5 mr-1 text-muted" />
              In Biểu Mẫu ĐD (Mẫu 09 & MAR)
            </Button>
            {subTab === 'note' && (
              <Button
                size="sm"
                variant="ghost"
                className="text-muted hover:text-ink text-[12.5px]"
                onClick={() => setNoteReloadKey((k) => k + 1)}
                title="Dựng lại nháp từ hồ sơ và y lệnh chính thức mới nhất"
              >
                <RefreshCw className="size-3.5 mr-1" />
                Đồng bộ Y lệnh
              </Button>
            )}
          </div>
        </div>

        {/* Clinical Context Hint */}
        <div className="mt-2.5 pt-2 border-t border-line/60 flex items-center justify-between text-[12px] text-muted">
          <div className="flex items-center gap-2 truncate">
            <span className="font-semibold text-ink-2">Chẩn đoán:</span>
            <span className="font-mono text-[11px] bg-soft px-1.5 py-0.5 rounded border border-line">
              {primaryDx?.icd10 || 'Chưa mã hóa'}
            </span>
            <span className="truncate">{primaryDx?.title || 'Chưa ghi nhận'}</span>
          </div>
          <span className="shrink-0 font-medium">
            {subTab === 'plan' ? 'Đề xuất NANDA-I / NIC / NOC & MAR 24h' : 'Mẫu số 09/BV-01 (TT 32/2023/TT-BYT)'}
          </span>
        </div>
      </section>

      {/* Chế độ 1: Kế hoạch Chăm sóc NANDA-I, NIC, NOC + MAR 24 Giờ */}
      {subTab === 'plan' && (
        <div className="grid gap-3">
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

      {/* Chế độ 2: Phiếu Chăm Sóc Người Bệnh Mẫu số 09/BV-01 */}
      {subTab === 'note' && (
        <div className="grid gap-3">
          {noteErr && <ErrorNote msg={noteErr} onClose={() => setNoteErr(null)} />}
          {loadingNote && !note && (
            <div className="rounded-2xl border border-line bg-card p-8 text-center text-muted">
              <RefreshCw className="size-5 animate-spin mx-auto mb-2 text-primary" />
              Đang tổng hợp diễn biến và thực hiện y lệnh cho Phiếu chăm sóc (Mẫu 09/BV-01)...
            </div>
          )}
          {note && (
            <div className="grid gap-2">
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-paper border border-line px-3 py-2 text-[12.5px]">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-ink">Trạng thái Y lệnh:</span>
                  <span
                    className={cn(
                      'rounded-full px-2 py-0.5 text-[11px] font-semibold',
                      note.ordersOfficial ? 'bg-ok-soft text-ok' : 'bg-warn-soft text-warn'
                    )}
                  >
                    {note.ordersOfficial ? 'Y lệnh Chính thức' : 'Y lệnh Bản nháp'}
                  </span>
                  {!note.ordersOfficial && (
                    <span className="text-muted">
                      (Cột thực hiện y lệnh sẽ tự động điền đầy đủ khi Bác sĩ ký chính thức)
                    </span>
                  )}
                </div>
                <Button
                  size="sm"
                  variant="ghost"
                  className="text-primary hover:bg-primary/10 font-medium"
                  onClick={() => {
                    setNoteReloadKey((x) => x + 1)
                    onToast('Đang tái lập Phiếu chăm sóc theo y lệnh và MAR mới nhất...')
                  }}
                >
                  <Sparkles className="size-3.5 mr-1" /> Tự động Đồng bộ từ MAR & Y lệnh
                </Button>
              </div>

              <NoteSheet key={noteReloadKey} note={note} onToast={onToast} />
            </div>
          )}
        </div>
      )}

      {/* Modal 8 Biểu mẫu in bệnh viện */}
      {printModalOpen && (
        <PrintTemplatesModal
          onClose={() => setPrintModalOpen(false)}
          rec={rec}
          sheet={sheet}
          initialTemplate={subTab === 'note' ? 'nursing_care_sheet_09' : 'mar_24h_chart'}
        />
      )}
    </div>
  )
}
