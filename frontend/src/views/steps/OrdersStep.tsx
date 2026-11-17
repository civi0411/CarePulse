import {
  Activity,
  AlertOctagon,
  AlertTriangle,
  ArrowRight,
  Calendar,
  CheckCircle2,
  Clock,
  FileSignature,
  Pill,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Trash2,
  Zap,
} from 'lucide-react'
import { useState } from 'react'
import { SafetyAlertBanner } from '../../components/clinical/SafetyAlertBanner'
import { SignGateDialog } from '../../components/clinical/SignGateDialog'
import { SEED_DAILY_CARE_PATHWAYS } from '../../mock/seedData'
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
    applyDailyOrderSet,
    approveOrdersGate4,
    advanceStage,
  } = useClinicalStore()

  const [signModalOpen, setSignModalOpen] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [successBanner, setSuccessBanner] = useState<string | null>(null)

  // Daily Pathway State (Day 1, 2, 3, 4)
  const [selectedDay, setSelectedDay] = useState<number>(1)
  const activePathway =
    SEED_DAILY_CARE_PATHWAYS.find((p) => p.day === selectedDay) || SEED_DAILY_CARE_PATHWAYS[0]

  const meds = encounter.medicationOrders
  const isApproved = meds.some((m) => m.status === 'approved_gate4')
  const hasHardBlock = meds.some((m) => m.safetyStatus === 'HARD_BLOCK')

  const handleApplyDailyOrderSet = () => {
    applyDailyOrderSet(encounter.id, activePathway.suggestedOrders)
    setSuccessBanner(`Đã nạp thành công bộ y lệnh gợi ý cho ${activePathway.dayLabel} vào CPOE!`)
    setTimeout(() => setSuccessBanner(null), 4000)
    setErrorMessage(null)
  }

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
              GATE 4 • CPOE
            </span>
            <h2 className="text-[18px] font-bold text-ink">
              Giai đoạn 5: Ra Y Lệnh Từng Ngày & Phanh An Toàn Dược Lâm Sàng
            </h2>
          </div>
          <p className="text-[12px] text-ink-2 mt-0.5">
            Lộ trình phác đồ đi buồng từng ngày (Day 1 - Day 4), kế hoạch theo dõi cận lâm sàng và phanh an toàn thuốc tự động (DDI, eGFR, Dị ứng, High-Alert)
          </p>
        </div>

        <div className="flex items-center gap-2">
          {!isApproved ? (
            <button
              type="button"
              disabled={hasHardBlock || meds.length === 0}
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

      {/* SECTION: PHÁC ĐỒ ĐIỀU TRỊ & GỢI Ý Y LỆNH TỪNG NGÀY (DAILY CARE PATHWAY) */}
      <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-violet-600" />
            <h3 className="text-[15px] font-bold text-ink">
              Phác Đồ Đi Buồng & Gợi Ý Y Lệnh Theo Ngày (Clinical Pathway)
            </h3>
            <span className="rounded bg-line px-2 py-0.5 font-mono text-[11px] text-ink-2">
              QĐ 4815/QĐ-BYT & IDSA/ATS
            </span>
          </div>

          {/* Day Selector Pills */}
          <div className="flex items-center gap-1.5 bg-sunken p-1 rounded-lg border border-line">
            {SEED_DAILY_CARE_PATHWAYS.map((p) => (
              <button
                key={p.day}
                type="button"
                onClick={() => setSelectedDay(p.day)}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-[12px] font-semibold transition-all ${
                  selectedDay === p.day
                    ? 'bg-ink text-surface shadow-2xs'
                    : 'text-ink-2 hover:text-ink hover:bg-surface'
                }`}
              >
                <Calendar className="h-3.5 w-3.5" />
                <span>{p.dayLabel}</span>
              </button>
            ))}
          </div>
        </div>

        {/* Selected Day Details Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* Left: Monitoring & Goals Protocol (6 cols) */}
          <div className="lg:col-span-6 space-y-3 rounded-lg border border-line bg-sunken/30 p-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="rounded bg-violet-500/10 border border-violet-500/20 px-2 py-0.5 font-mono text-[11px] font-bold text-violet-800">
                  {activePathway.phaseBadge}
                </span>
                <span className="font-bold text-[13px] text-ink">{activePathway.phaseTitle}</span>
              </div>
            </div>

            {/* Clinical Goals */}
            <div>
              <span className="font-semibold text-[12px] text-ink block mb-1">
                🎯 Mục tiêu lâm sàng trọng tâm:
              </span>
              <ul className="list-disc pl-5 text-[12px] text-ink-2 space-y-0.5">
                {activePathway.clinicalGoals.map((g, i) => (
                  <li key={i}>{g}</li>
                ))}
              </ul>
            </div>

            {/* Daily Monitoring Protocol */}
            <div className="border-t border-line pt-2.5 space-y-2 text-[12px]">
              <div>
                <span className="font-semibold text-ink flex items-center gap-1">
                  <Activity className="h-3.5 w-3.5 text-ink-2" />
                  <span>Theo dõi Sinh hiệu & Khám phổi:</span>
                </span>
                <p className="text-ink-2 pl-4">
                  {activePathway.monitoringGuide.vitalsFrequency} •{' '}
                  {activePathway.monitoringGuide.physicalExamFocus}
                </p>
              </div>

              <div>
                <span className="font-semibold text-ink flex items-center gap-1">
                  <Clock className="h-3.5 w-3.5 text-ink-2" />
                  <span>Cận lâm sàng theo dõi định kỳ:</span>
                </span>
                <div className="flex flex-wrap gap-1.5 pl-4 mt-1">
                  {activePathway.monitoringGuide.followUpLabs.map((lab, i) => (
                    <span
                      key={i}
                      className="rounded bg-line px-2 py-0.5 font-mono text-[11px] font-medium text-ink"
                    >
                      {lab}
                    </span>
                  ))}
                </div>
              </div>

              {/* Red Flags Alert Box */}
              <div className="rounded-lg border border-red-500/20 bg-red-500/5 p-2.5 text-[11.5px] space-y-1">
                <span className="font-bold text-red-900 flex items-center gap-1 font-mono uppercase text-[10.5px]">
                  <AlertTriangle className="h-3.5 w-3.5 text-red-700" />
                  <span>Dấu hiệu Cảnh Báo Nguy Cơ (Red Flags):</span>
                </span>
                <ul className="list-disc pl-4 text-red-800 space-y-0.5">
                  {activePathway.monitoringGuide.redFlags.map((rf, i) => (
                    <li key={i}>{rf}</li>
                  ))}
                </ul>
              </div>
            </div>
          </div>

          {/* Right: Suggested Orders & 1-Click Action (6 cols) */}
          <div className="lg:col-span-6 space-y-3 rounded-lg border border-line bg-surface p-4 flex flex-col justify-between">
            <div className="space-y-3">
              <div className="flex items-center justify-between border-b border-line pb-2">
                <span className="font-bold text-[13px] text-ink flex items-center gap-1.5">
                  <Pill className="h-4 w-4 text-emerald-600" />
                  <span>Bộ Y Lệnh Thuốc Gợi Ý ({activePathway.suggestedOrders.length} khoản)</span>
                </span>
                <span className="text-[11px] text-emerald-700 font-semibold font-mono">
                  Đã đối soát an toàn DDI & eGFR
                </span>
              </div>

              <div className="space-y-2">
                {activePathway.suggestedOrders.map((ord, i) => (
                  <div
                    key={i}
                    className="rounded-lg border border-line bg-sunken/40 p-2.5 text-[12px] flex items-center justify-between gap-2"
                  >
                    <div>
                      <div className="font-bold text-ink flex items-center gap-1.5">
                        <span>{ord.drugName}</span>
                        <span className="rounded bg-line px-1.5 py-0.2 font-mono text-[10px] text-ink">
                          {ord.route}
                        </span>
                      </div>
                      <div className="text-[11px] text-ink-2 mt-0.5">
                        {ord.dosage} • {ord.frequency} • {ord.duration}
                      </div>
                      <div className="text-[10.5px] text-ink-2 italic">{ord.reason}</div>
                    </div>

                    {ord.warnings && ord.warnings.length > 0 && (
                      <span className="shrink-0 rounded bg-amber-500/10 border border-amber-500/20 px-1.5 py-0.5 text-[10px] font-bold text-amber-800 font-mono">
                        Theo dõi
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </div>

            {/* 1-Click Apply Button */}
            <div className="pt-3 border-t border-line">
              <button
                type="button"
                onClick={handleApplyDailyOrderSet}
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg border border-ink bg-ink px-4 py-2.5 text-[13px] font-bold text-surface hover:bg-ink-2 transition-all shadow-xs"
              >
                <Zap className="h-4 w-4 text-amber-400" />
                <span>Nạp Bộ Y Lệnh {activePathway.dayLabel} vào Kê Đơn (1-Click CPOE)</span>
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Success Notification */}
      {successBanner && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-[13px] text-emerald-800 font-medium flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          <span>{successBanner}</span>
        </div>
      )}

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
      <div className="rounded-xl border border-line bg-surface overflow-hidden shadow-2xs space-y-0">
        <div className="p-4 border-b border-line flex items-center justify-between bg-sunken/30">
          <div>
            <h4 className="text-[14px] font-bold text-ink">Bảng Y Lệnh Hiện Tại Trong Hồ Sơ (CPOE)</h4>
            <p className="text-[11.5px] text-ink-2">
              Danh sách thuốc đã kê sẽ chuyển xuống Bảng dùng thuốc eMAR sau khi ký duyệt GATE_4
            </p>
          </div>
          <span className="font-mono text-[12px] font-bold text-ink bg-line px-2 py-0.5 rounded">
            {meds.length} khoản
          </span>
        </div>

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

            {meds.length === 0 && (
              <tr>
                <td colSpan={7} className="py-8 text-center text-[13px] text-ink-2">
                  Chưa có y lệnh thuốc nào. Nhấp vào nút "Nạp Bộ Y Lệnh" ở trên để đưa phác đồ vào kê đơn.
                </td>
              </tr>
            )}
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
