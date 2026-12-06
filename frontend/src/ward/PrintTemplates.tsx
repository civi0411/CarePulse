// Bộ 8 Biểu Mẫu Bản In / PDF Chuẩn Pháp Lý (CarePulse v4.1 Canonical).
// Đã tách từng biểu mẫu sang `frontend/src/ward/print/` + hỗ trợ `print:hidden` khi in.
import { FileText, Printer, X } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { createPortal } from 'react-dom'
import { Button } from '../components/ui/button'
import { ward, type CaseRecord, type NursingTaskItem, type Sheet } from '../lib/ward'
import { cn } from '../lib/utils'
import {
  ClsOrderTemplate,
  InpatientTreatmentSheetTemplate,
  Mar24hChartTemplate,
  OpdPrescriptionTemplate,
} from './print/ClinicalOrderTemplates'
import {
  DischargeInstructionsTemplate,
  DischargeSummary01Template,
  NursingCareSheet09Template,
  SbarHandoverTemplate,
} from './print/CareAndDischargeTemplates'
import { computeSha256Hex, safe, TEMPLATES, type TemplateId } from './print/PrintShared'

export { safe, TEMPLATES, type TemplateId }

export function PrintTemplatesModal({
  rec,
  sheet,
  tasks = [],
  initialTemplate = 'inpatient_treatment_sheet',
  onClose,
}: {
  rec: CaseRecord
  sheet: Sheet
  tasks?: NursingTaskItem[]
  initialTemplate?: TemplateId
  onClose: () => void
}) {
  const [selected, setSelected] = useState<TemplateId>(initialTemplate)
  const [liveTasks, setLiveTasks] = useState<NursingTaskItem[]>(tasks)
  useEffect(() => {
    if (tasks.length) {
      setLiveTasks(tasks)
      return
    }
    ward.tasks(rec.id).then(setLiveTasks).catch(() => {})
  }, [rec.id, tasks])
  const printedAt = useMemo(() => new Date().toLocaleString('vi-VN', { hour12: false }), [])
  const serverHash = sheet.audit_sha256 || rec.audit_sha256 || ''
  const [offlineHash, setOfflineHash] = useState('')

  useEffect(() => {
    if (serverHash) return
    let alive = true
    const seed = JSON.stringify({
      id: rec.id,
      version: sheet.version,
      officialAt: sheet.officialAt || '',
      lines: sheet.lines.map((l) => ({ id: l.id, drug: l.drug, dose: l.dose, route: l.route, overridden: !!l.overridden })),
    })
    computeSha256Hex(seed).then((h) => { if (alive) setOfflineHash(h) })
    return () => { alive = false }
  }, [serverHash, rec.id, sheet.version, sheet.officialAt, sheet.lines])

  const auditHash = serverHash || offlineHash || '[___]'

  const props = { rec, sheet, tasks: liveTasks, printedAt, auditHash }

  return createPortal(
    <div className="fixed inset-0 z-50 flex flex-col bg-black/60 backdrop-blur-sm lg:p-6 p-2 print:static print:bg-white print:p-0">
      <div className="mx-auto flex h-full w-full max-w-5xl flex-col rounded-2xl border border-line bg-card shadow-2xl overflow-hidden animate-in fade-in-50 print:border-0 print:rounded-none print:shadow-none print:max-w-none">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line bg-soft px-4 py-3 print:hidden">
          <div className="flex items-center gap-2">
            <FileText className="size-5 text-primary" />
            <b className="text-[15px] text-ink">Trung Tâm Xuất Bản Y Khoa & Biểu Mẫu Chuẩn (CarePulse Print Engine)</b>
          </div>
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              onClick={() => {
                void ward.printed(rec.id).catch(() => {})
                window.print()
              }}
              className="bg-primary text-white font-semibold"
            >
              <Printer className="size-4 mr-1.5" /> In Bản Này (Ctrl+P)
            </Button>
            <button type="button" onClick={onClose} className="ghost p-1 rounded-lg" aria-label="Đóng">
              <X className="size-5" />
            </button>
          </div>
        </div>

        <div className="flex overflow-x-auto border-b border-line bg-paper px-3 py-1.5 gap-1.5 scrollbar-thin print:hidden">
          {TEMPLATES.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setSelected(t.id)}
              className={cn(
                'rounded-lg px-2.5 py-1 text-left text-[12px] whitespace-nowrap transition-colors',
                selected === t.id ? 'bg-ink text-bg font-semibold shadow-sm' : 'text-muted hover:bg-soft hover:text-ink'
              )}
            >
              {t.title}
            </button>
          ))}
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto bg-neutral-100 p-4 sm:p-8 dark:bg-neutral-900 print:bg-white print:p-0 print:overflow-visible">
          <div className="mx-auto max-w-[800px] rounded bg-white p-8 text-black shadow-lg print:m-0 print:max-w-none print:p-0 print:shadow-none">
            {selected === 'cls_order' && <ClsOrderTemplate {...props} />}
            {selected === 'opd_prescription' && <OpdPrescriptionTemplate {...props} />}
            {selected === 'inpatient_treatment_sheet' && <InpatientTreatmentSheetTemplate {...props} />}
            {selected === 'mar_24h_chart' && <Mar24hChartTemplate {...props} />}
            {selected === 'nursing_care_sheet_09' && <NursingCareSheet09Template {...props} />}
            {selected === 'sbar_handover_sheet' && <SbarHandoverTemplate {...props} />}
            {selected === 'discharge_summary_01' && <DischargeSummary01Template {...props} />}
            {selected === 'discharge_instructions_patient' && <DischargeInstructionsTemplate {...props} />}
          </div>
        </div>
      </div>
    </div>,
    document.body
  )
}
