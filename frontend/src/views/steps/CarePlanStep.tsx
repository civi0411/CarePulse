import {
  ArrowRight,
  CheckCircle2,
  HeartHandshake,
  Pill,
  Send,
  ShieldCheck,
  UserCheck,
} from 'lucide-react'
import { useState } from 'react'
import { useClinicalStore } from '../../store/clinicalStore'
import type { Encounter, Patient } from '../../types/clinical'

export function CarePlanStep({
  patient,
  encounter,
  onProceed,
}: {
  patient: Patient
  encounter: Encounter
  onProceed: () => void
}) {
  const { recordEmarAdminister, requestNurseOrder, advanceStage } = useClinicalStore()
  const { diagnoses, interventions, emar, sbar } = encounter.nursingCare

  const [requestModalOpen, setRequestModalOpen] = useState(false)
  const [fluidTitle, setFluidTitle] = useState('Đề xuất bù dịch: NaCl 0.9% 500ml TTM 40 giọt/phút')
  const [fluidJustification, setFluidJustification] = useState('Người bệnh sốt 38.6°C, ăn uống kém, môi se nhẹ, cần bù dịch đẳng trương.')

  const handleAdministerMed = (emarId: string) => {
    recordEmarAdminister(encounter.id, emarId, 'ĐD. Lê Thị Hương', 'Đã đối chiếu 5 Đúng: Đúng người bệnh, Đúng thuốc, Đúng liều, Đúng đường, Đúng giờ.')
  }

  const handleSendOrderRequest = () => {
    requestNurseOrder({
      encounterId: encounter.id,
      patientId: patient.pid,
      patientName: patient.fullName,
      bed: patient.bed,
      requestedBy: 'ĐD. Lê Thị Hương',
      title: fluidTitle,
      detail: fluidJustification,
      clinicalJustification: fluidJustification,
    })
    setRequestModalOpen(false)
  }

  const handleProceedToDischarge = () => {
    advanceStage(encounter.id, 'discharge')
    onProceed()
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="rounded bg-line px-2 py-0.5 font-mono text-[11px] font-bold uppercase tracking-wider text-ink">
              NANDA & eMAR
            </span>
            <h2 className="text-[18px] font-bold text-ink">Giai đoạn 6: Kế hoạch Chăm sóc & Trạm Tablet Điều dưỡng</h2>
          </div>
          <p className="text-[12px] text-ink-2 mt-0.5">
            Quản trị dùng thuốc eMAR 24 giờ, phân định ranh giới can thiệp tự chủ và phối hợp y lệnh với bác sĩ
          </p>
        </div>

        <button
          type="button"
          onClick={handleProceedToDischarge}
          className="inline-flex items-center gap-2 rounded-lg border border-ink bg-ink px-4 py-2 text-[13px] font-semibold text-surface hover:bg-ink-2 transition-colors shadow-xs"
        >
          <span>Sang Diễn tiến Ngày 3 & Ra viện</span>
          <ArrowRight className="h-4 w-4" />
        </button>
      </div>

      {/* Grid: eMAR Timeline (Left) + NANDA-I & Interventions (Right) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column (6 cols): eMAR Administration Table */}
        <div className="lg:col-span-6 space-y-6">
          <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <div className="flex items-center gap-2">
                <Pill className="h-4 w-4 text-emerald-600" />
                <h3 className="text-[14px] font-semibold text-ink">Lịch Dùng Thuốc Đầu Giường (eMAR 24h)</h3>
              </div>
              <span className="rounded bg-sunken px-2 py-0.5 font-mono text-[11px] font-semibold text-ink">
                Quy trình 5 Đúng
              </span>
            </div>

            <div className="space-y-3">
              {emar.map((em) => (
                <div
                  key={em.id}
                  className="rounded-lg border border-line bg-sunken/40 p-3.5 flex items-center justify-between gap-3"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded bg-ink px-1.5 py-0.5 font-mono text-[11px] font-bold text-surface">
                        {em.scheduledTime}
                      </span>
                      <span className="font-semibold text-[13px] text-ink">{em.drugName}</span>
                      <span className="rounded bg-line px-1.5 py-0.2 font-mono text-[10px] text-ink-2">
                        {em.route}
                      </span>
                    </div>

                    {em.status === 'administered' ? (
                      <p className="mt-1.5 text-[11px] text-emerald-700 font-medium flex items-center gap-1">
                        <CheckCircle2 className="h-3 w-3" />
                        <span>Đã thực hiện lúc {em.administeredTime} bởi {em.administeredBy}</span>
                      </p>
                    ) : (
                      <p className="mt-1 text-[11px] text-ink-2">
                        Chưa tiêm/cho uống • Đang chờ thực hiện cữ này
                      </p>
                    )}
                  </div>

                  <div>
                    {em.status === 'administered' ? (
                      <span className="rounded bg-emerald-500/10 border border-emerald-500/30 px-2.5 py-1 text-[11px] font-bold text-emerald-700">
                        ĐÃ THỰC HIỆN
                      </span>
                    ) : (
                      <button
                        type="button"
                        onClick={() => handleAdministerMed(em.id)}
                        className="inline-flex items-center gap-1 rounded-md border border-ink bg-ink px-3 py-1.5 text-[12px] font-semibold text-surface hover:bg-ink-2 transition-colors shadow-2xs"
                      >
                        <UserCheck className="h-3.5 w-3.5" />
                        <span>Xác nhận 5 Đúng</span>
                      </button>
                    )}
                  </div>
                </div>
              ))}

              {emar.length === 0 && (
                <div className="py-6 text-center text-[13px] text-ink-2">
                  Chưa có y lệnh thuốc nào được phê duyệt từ bác sĩ.
                </div>
              )}
            </div>
          </div>

          {/* SBAR Clinical Handover Note */}
          <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-3">
            <div className="flex items-center justify-between border-b border-line pb-2">
              <h3 className="text-[14px] font-semibold text-ink">Bàn giao Ca trực SBAR</h3>
              <span className="font-mono text-[11px] text-ink-2">{sbar.updatedAt}</span>
            </div>

            <div className="space-y-2 text-[12px]">
              <div>
                <span className="font-bold text-ink font-mono text-[11px]">S - Situation: </span>
                <span className="text-ink-2">{sbar.situation}</span>
              </div>
              <div>
                <span className="font-bold text-ink font-mono text-[11px]">B - Background: </span>
                <span className="text-ink-2">{sbar.background}</span>
              </div>
              <div>
                <span className="font-bold text-ink font-mono text-[11px]">A - Assessment: </span>
                <span className="text-ink-2">{sbar.assessment}</span>
              </div>
              <div>
                <span className="font-bold text-ink font-mono text-[11px]">R - Recommendation: </span>
                <span className="text-ink-2">{sbar.recommendation}</span>
              </div>
            </div>
          </div>
        </div>

        {/* Right Column (6 cols): NANDA-I Care Plan & Authority Boundary */}
        <div className="lg:col-span-6 space-y-6">
          {/* NANDA-I Diagnoses */}
          <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-3">
            <div className="flex items-center justify-between border-b border-line pb-2">
              <div className="flex items-center gap-2">
                <HeartHandshake className="h-4 w-4 text-ink-2" />
                <h3 className="text-[14px] font-semibold text-ink">Chẩn đoán Điều dưỡng (NANDA-I)</h3>
              </div>
              <span className="text-[11px] font-mono text-ink-2">Phân loại Điều dưỡng</span>
            </div>

            <div className="space-y-2.5">
              {diagnoses.map((nd) => (
                <div key={nd.id} className="rounded-lg border border-line bg-sunken/30 p-3 text-[13px]">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-line px-1.5 py-0.2 font-mono text-[10px] font-bold text-ink">
                      NANDA {nd.nandaCode}
                    </span>
                    <span className="font-semibold text-ink">{nd.title}</span>
                  </div>
                  <p className="mt-1.5 text-[11px] text-ink-2">
                    Mục tiêu can thiệp: <span className="font-medium text-ink">{nd.targetGoal}</span>
                  </p>
                </div>
              ))}
            </div>
          </div>

          {/* Interventions & Authority Boundary (Invariant #6) */}
          <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-emerald-600" />
                <h3 className="text-[14px] font-semibold text-ink">Can thiệp & Ranh giới Thẩm quyền</h3>
              </div>
              <span className="rounded bg-line px-2 py-0.5 font-mono text-[10px] font-bold text-ink uppercase">
                BẤT BIẾN SỐ 6
              </span>
            </div>

            <div className="space-y-2.5">
              {interventions.map((ni) => (
                <div
                  key={ni.id}
                  className="rounded-lg border border-line bg-surface p-3 flex items-start justify-between gap-3 text-[13px]"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span
                        className={`rounded px-1.5 py-0.2 font-mono text-[10px] font-bold uppercase ${
                          ni.type === 'AUTONOMOUS'
                            ? 'bg-emerald-500/10 text-emerald-700'
                            : 'bg-amber-500/10 text-amber-700'
                        }`}
                      >
                        {ni.type === 'AUTONOMOUS' ? 'Tự chủ Điều dưỡng' : 'Cần Y lệnh Bác sĩ'}
                      </span>
                      <span className="font-medium text-ink">{ni.title}</span>
                    </div>
                    <div className="mt-1 text-[11px] text-ink-2">
                      Tần suất: {ni.frequency} • Phụ trách: {ni.assignedNurse}
                    </div>
                  </div>

                  <div>
                    {ni.type === 'ORDER_REQUIRED' && ni.status === 'pending' && (
                      <button
                        type="button"
                        onClick={() => setRequestModalOpen(true)}
                        className="inline-flex items-center gap-1 rounded bg-amber-500/15 border border-amber-500/30 px-2 py-1 text-[11px] font-semibold text-amber-800 hover:bg-amber-500/25 transition-colors"
                      >
                        <Send className="h-3 w-3" />
                        <span>Đề xuất Bác sĩ</span>
                      </button>
                    )}
                    {ni.status === 'completed' && (
                      <span className="rounded bg-emerald-500/10 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
                        Đã duyệt
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Modal: Request Doctor Order */}
      {requestModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 backdrop-blur-xs p-4">
          <div className="w-full max-w-md rounded-xl border border-line-strong bg-surface p-6 shadow-xl space-y-4">
            <h3 className="text-[16px] font-bold text-ink">Đề xuất Y lệnh gửi Bác sĩ điều trị</h3>
            <p className="text-[12px] text-ink-2">
              Điều dưỡng gửi yêu cầu y lệnh bổ sung. Yêu cầu sẽ xuất hiện ngay lập tức trong Hộp thư Duyệt y lệnh của Bác sĩ.
            </p>

            <div className="space-y-3 text-[13px]">
              <div>
                <label className="block text-[12px] font-medium text-ink">Nội dung y lệnh đề xuất:</label>
                <input
                  type="text"
                  value={fluidTitle}
                  onChange={(e) => setFluidTitle(e.target.value)}
                  className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink"
                />
              </div>

              <div>
                <label className="block text-[12px] font-medium text-ink">Biện luận lâm sàng đầu giường:</label>
                <textarea
                  rows={3}
                  value={fluidJustification}
                  onChange={(e) => setFluidJustification(e.target.value)}
                  className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink"
                />
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setRequestModalOpen(false)}
                className="rounded-lg border border-line px-3.5 py-1.5 text-[13px] font-medium text-ink-2 hover:bg-sunken"
              >
                Hủy
              </button>
              <button
                type="button"
                onClick={handleSendOrderRequest}
                className="inline-flex items-center gap-1.5 rounded-lg border border-ink bg-ink px-4 py-1.5 text-[13px] font-semibold text-surface hover:bg-ink-2 transition-colors"
              >
                <Send className="h-4 w-4" />
                <span>Gửi đề xuất tới Bác sĩ</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
