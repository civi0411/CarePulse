import {
  AlertOctagon,
  ArrowRight,
  CheckCircle2,
  FileSignature,
  Pill,
  ShieldAlert,
  ShieldCheck,
  Trash2,
} from 'lucide-react'
import { useState } from 'react'
import { SafetyAlertBanner } from '../../components/clinical/SafetyAlertBanner'
import { SignGateDialog } from '../../components/clinical/SignGateDialog'
import { useClinicalStore } from '../../store/clinicalStore'
import type { Encounter, Patient } from '../../types/clinical'

export function OrdersStep({
  patient: _patient,
  encounter,
  onProceed,
}: {
  patient: Patient
  encounter: Encounter
  onProceed: () => void
}) {
  const {
    prescribeMedication,
    removeMedicationOrder,
    approveOrdersGate4,
    advanceStage,
  } = useClinicalStore()

  const [signModalOpen, setSignModalOpen] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const meds = encounter.medicationOrders
  const isApproved = meds.some((m) => m.status === 'approved_gate4')
  const hasHardBlock = meds.some((m) => m.safetyStatus === 'HARD_BLOCK')

  const handleSimulateLevofloxacinHardBlock = () => {
    // Prescribe Levofloxacin which has known lethal DDI with Warfarin
    prescribeMedication(encounter.id, {
      drugName: 'Levofloxacin 500mg / 100ml',
      activeIngredient: 'Levofloxacin',
      dosage: '500mg',
      route: 'IV',
      frequency: '1 chai truyền tĩnh mạch chậm 60 phút / ngày',
      duration: '5 ngày',
      reason: 'Kháng sinh nhóm Fluoroquinolone điều trị viêm phổi',
      safetyStatus: 'HARD_BLOCK',
      warnings: [
        {
          type: 'DDI',
          severity: 'CRITICAL',
          message:
            'Tương tác Thuốc Cấp 1 (Chống chỉ định tuyệt đối): Levofloxacin ức chế chuyển hóa Warfarin qua enzym CYP2C9 và cạnh tranh gắn protein huyết tương, làm INR tăng đột ngột nguy hiểm, đe dọa biến chứng xuất huyết não/nội tạng.',
          sourceId: 'src-drug-ddi-warfarin',
        },
      ],
      sourceId: 'src-drug-ddi-warfarin',
      status: 'draft',
    })
    setErrorMessage(null)
  }

  const handleResolveHardBlock = () => {
    // Remove all hard-blocked orders
    meds
      .filter((m) => m.safetyStatus === 'HARD_BLOCK')
      .forEach((m) => removeMedicationOrder(encounter.id, m.id))
    setErrorMessage(null)
  }

  const handleSignConfirm = (doctorName: string) => {
    const res = approveOrdersGate4(encounter.id, doctorName)
    if (!res.success) {
      setErrorMessage(res.error || 'Không thể phê duyệt y lệnh')
    } else {
      setErrorMessage(null)
    }
  }

  const handleProceedToCare = () => {
    advanceStage(encounter.id, 'care')
    onProceed()
  }

  return (
    <div className="space-y-6">
      {/* Step Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="rounded bg-line px-2 py-0.5 font-mono text-[11px] font-bold uppercase tracking-wider text-ink">
              GATE 4
            </span>
            <h2 className="text-[18px] font-bold text-ink">Giai đoạn 5: Ra Y lệnh & Phanh An toàn Dược (CPOE)</h2>
          </div>
          <p className="text-[12px] text-ink-2 mt-0.5">
            Kê đơn điện tử, đối soát tương tác thuốc (DDI), dị ứng và hiệu chỉnh liều theo chức năng thận
          </p>
        </div>

        <div className="flex items-center gap-2">
          {!isApproved ? (
            <button
              type="button"
              disabled={hasHardBlock}
              onClick={() => setSignModalOpen(true)}
              className="inline-flex items-center gap-2 rounded-lg border border-ink bg-ink px-4 py-2 text-[13px] font-semibold text-surface hover:bg-ink-2 disabled:opacity-40 disabled:cursor-not-allowed transition-colors shadow-xs"
            >
              <FileSignature className="h-4 w-4" />
              <span>Ký Duyệt Y lệnh Thuốc (GATE_4)</span>
            </button>
          ) : (
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-[12px] font-bold text-emerald-700">
                <CheckCircle2 className="h-4 w-4" />
                <span>Y lệnh đã ký & Đã chuyển xuống eMAR Điều dưỡng</span>
              </span>

              <button
                type="button"
                onClick={handleProceedToCare}
                className="inline-flex items-center gap-1.5 rounded-lg border border-ink bg-ink px-4 py-1.5 text-[13px] font-semibold text-surface hover:bg-ink-2 transition-colors shadow-xs"
              >
                <span>Chuyển sang Bàn trực Điều dưỡng (eMAR)</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Safety Simulator Bar (Simulate DDI Invariant) */}
      <div className="rounded-xl border border-line bg-sunken/40 p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <ShieldAlert className="h-5 w-5 text-amber-600" />
          <div>
            <div className="font-semibold text-ink text-[13px]">Bộ mô phỏng Kiểm thử An toàn Lâm sàng</div>
            <div className="text-ink-2 text-[11px]">
              Thử kê đơn kháng sinh Levofloxacin để kiểm tra Phanh An toàn (HARD BLOCK) khi bệnh nhân dùng Warfarin
            </div>
          </div>
        </div>

        <div>
          {!hasHardBlock ? (
            <button
              type="button"
              onClick={handleSimulateLevofloxacinHardBlock}
              className="rounded-md border border-amber-600 bg-amber-500/10 px-3 py-1.5 text-[12px] font-semibold text-amber-800 hover:bg-amber-500/20 transition-colors"
            >
              Thử nghiệm: Kê Levofloxacin (DDI với Warfarin)
            </button>
          ) : (
            <button
              type="button"
              onClick={handleResolveHardBlock}
              className="rounded-md border border-emerald-600 bg-emerald-600 px-3 py-1.5 text-[12px] font-semibold text-white hover:bg-emerald-700 transition-colors"
            >
              Khắc phục: Hủy Levofloxacin & Trở về Phác đồ An toàn
            </button>
          )}
        </div>
      </div>

      {/* Hard Block Banner if present */}
      {hasHardBlock && (
        <SafetyAlertBanner
          status="HARD_BLOCK"
          warnings={meds.flatMap((m) => m.warnings)}
          onResolve={handleResolveHardBlock}
        />
      )}

      {errorMessage && (
        <div className="rounded-lg border border-red-300 bg-red-50 p-3 text-[13px] text-red-700 font-medium">
          {errorMessage}
        </div>
      )}

      {/* Medication Orders Table */}
      <div className="rounded-xl border border-line bg-surface overflow-hidden shadow-2xs">
        <table className="w-full text-left text-[13px] border-collapse">
          <thead>
            <tr className="border-b border-line bg-sunken/60 text-[11px] font-semibold uppercase tracking-wider text-ink-2">
              <th className="py-3 px-4">Tên thuốc & Hoạt chất</th>
              <th className="py-3 px-3">Liều lượng</th>
              <th className="py-3 px-3">Đường dùng</th>
              <th className="py-3 px-3">Tần suất & Cách dùng</th>
              <th className="py-3 px-3">Thời gian</th>
              <th className="py-3 px-3">Trạng thái An toàn</th>
              <th className="py-3 px-4 text-right">Thao tác</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {meds.map((m) => (
              <tr
                key={m.id}
                className={m.safetyStatus === 'HARD_BLOCK' ? 'bg-red-500/10' : ''}
              >
                <td className="py-3 px-4">
                  <div className="font-semibold text-ink flex items-center gap-1.5">
                    <Pill className="h-3.5 w-3.5 text-ink-2" />
                    <span>{m.drugName}</span>
                  </div>
                  <div className="text-[11px] text-ink-2 font-mono mt-0.5">
                    Hoạt chất: {m.activeIngredient}
                  </div>
                </td>

                <td className="py-3 px-3 font-mono font-medium text-ink">{m.dosage}</td>
                <td className="py-3 px-3">
                  <span className="rounded bg-line px-1.5 py-0.5 font-mono text-[11px] font-bold text-ink">
                    {m.route}
                  </span>
                </td>
                <td className="py-3 px-3 text-ink">{m.frequency}</td>
                <td className="py-3 px-3 text-ink-2">{m.duration}</td>

                <td className="py-3 px-3">
                  {m.safetyStatus === 'HARD_BLOCK' ? (
                    <span className="inline-flex items-center gap-1 rounded bg-red-600 px-2 py-0.5 font-mono text-[10px] font-bold text-white shadow-2xs">
                      <AlertOctagon className="h-3 w-3" />
                      <span>HARD BLOCK</span>
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded bg-emerald-500/10 px-2 py-0.5 font-mono text-[10px] font-bold text-emerald-700">
                      <ShieldCheck className="h-3 w-3" />
                      <span>AN TOÀN</span>
                    </span>
                  )}
                </td>

                <td className="py-3 px-4 text-right">
                  {!isApproved && (
                    <button
                      type="button"
                      onClick={() => removeMedicationOrder(encounter.id, m.id)}
                      className="p-1 rounded text-ink-2 hover:text-red-600 transition-colors"
                      title="Xóa y lệnh thuốc"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Sign Gate Dialog for GATE_4 */}
      <SignGateDialog
        isOpen={signModalOpen}
        gateCode="GATE_4"
        gateTitle="Phê duyệt Y lệnh Thuốc Điều trị (CPOE)"
        signerRole="DOCTOR"
        summary={[
          { label: 'Số lượng khoản thuốc', value: `${meds.length} thuốc đã kiểm tra an toàn` },
          { label: 'Kháng sinh chủ lực', value: 'Ceftriaxone 2g IV + Azithromycin 500mg IV' },
          { label: 'Kiểm tra DDI Warfarin', value: 'Đạt chuẩn (Không dùng Fluoroquinolone)' },
        ]}
        onClose={() => setSignModalOpen(false)}
        onSign={handleSignConfirm}
      />
    </div>
  )
}
