import { Check, CheckCircle2, ChevronRight, FileText, ShieldAlert } from 'lucide-react'
import { EvidenceChip } from '../components/EvidenceChip'
import { StatusLabel } from '../components/StatusLabel'
import type { RoleId } from '../types'

interface DiagnosisStageProps {
  role: RoleId
  gate3Approved: boolean
  onApproveGate3: () => void
  onNavigateToOrders: () => void
}

export function DiagnosisStage({
  role,
  gate3Approved,
  onApproveGate3,
  onNavigateToOrders,
}: DiagnosisStageProps) {
  return (
    <div className="space-y-5">
      {/* 1. Clinical Admission Summary & Previous Visit Continuity */}
      <section className="rounded-lg border border-line bg-surface p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
          <div>
            <span className="text-[13px] font-semibold text-ink-3">TÓM TẮT TIẾP NHẬN NỘI TRÚ</span>
            <h2 className="text-base font-semibold">Bệnh nhân Nguyễn Văn An (Nam, 67 tuổi · PID 10023187)</h2>
          </div>
          <StatusLabel kind="ai" label="AI trích xuất từ EMR" />
        </div>

        <p className="mt-3 text-[15px] leading-relaxed text-ink">
          Bệnh nhân nhập viện vào khoa Nội Tổng Hợp ngày 13/11/2026 với lý do sốt cao rét run (<span className="tnum font-medium">38.6°C</span>), ho khạc đờm vàng đục lượng vừa 3 ngày nay, khó thở tăng dần khi vận động, <span className="tnum font-medium">SpO₂ 92%</span> khí phòng. Khám phổi nghe ran nổ rải rác đáy phổi phải.
        </p>

        {/* Previous visit extraction */}
        <div className="mt-4 rounded-md border border-line bg-sunken p-3.5">
          <div className="flex items-start gap-2.5">
            <FileText size={18} className="mt-0.5 shrink-0 text-ink-2" aria-hidden />
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-[14px] font-semibold text-ink">
                  Dữ kiện sống còn trích xuất từ đợt điều trị trước (<span className="font-mono">V2603-0117</span> - Khoa Tim Mạch)
                </p>
                <EvidenceChip id="S-OH-VISIT" />
              </div>
              <ul className="mt-2 list-disc space-y-1 pl-4 text-[14px] text-ink-2">
                <li>
                  <strong className="text-ink">Rung nhĩ mạn tính:</strong> Đang duy trì <span className="font-semibold text-ink">Warfarin 3mg/ngày</span> (uống 20:00). INR nhập viện hiện tại: <span className="tnum font-semibold text-ink">2.4</span> (khoảng mục tiêu 2.0 – 3.0).
                </li>
                <li>
                  <strong className="text-ink">Tiền sử dị ứng thuốc:</strong> Từng bị <span className="font-semibold text-ink">phát ban nhẹ (dạng dát sẩn) với Penicillin</span> tháng 03/2026, không có co thắt phế quản hay phản vệ.
                </li>
                <li>
                  <strong className="text-ink">Chức năng thận cơ bản:</strong> eGFR dao động quanh <span className="tnum font-semibold text-ink">48 mL/min/1.73m²</span> (Suy thận mạn độ 3a).
                </li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      {/* 2. CURB-65 Risk Stratification Calculator */}
      <section className="rounded-lg border border-line bg-surface p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
          <div>
            <span className="text-[13px] font-semibold text-ink-3">THANG ĐIỂM TIÊN LƯỢNG NGUY CƠ</span>
            <h3 className="text-base font-semibold">Phân tầng Nguy cơ Tử vong Viêm phổi (CURB-65)</h3>
          </div>
          <div className="flex items-center gap-2">
            <span className="tnum text-lg font-bold text-ink">2 / 5 Điểm</span>
            <StatusLabel kind="pending" label="Nguy cơ trung bình" />
          </div>
        </div>

        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-[14px]">
            <thead>
              <tr className="border-b border-line text-ink-3">
                <th className="pb-2 font-medium">Tiêu chí CURB-65</th>
                <th className="pb-2 font-medium">Giá trị bệnh nhân</th>
                <th className="pb-2 text-right font-medium">Điểm</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line text-ink">
              <tr>
                <td className="py-2.5">
                  <span className="font-semibold">C</span> — Confusion (Rối loạn ý thức)
                </td>
                <td className="py-2.5 text-ink-2">Tỉnh táo, tiếp xúc tốt (Glasgow 15 điểm)</td>
                <td className="py-2.5 text-right font-mono font-semibold">0</td>
              </tr>
              <tr className="bg-sunken/40">
                <td className="py-2.5">
                  <span className="font-semibold">U</span> — Urea máu &gt; 7.0 mmol/L
                </td>
                <td className="py-2.5 text-ink-2">
                  Urea <span className="tnum font-semibold text-danger">8.1 mmol/L</span> (tương ứng eGFR 48)
                </td>
                <td className="py-2.5 text-right font-mono font-semibold text-danger">+1</td>
              </tr>
              <tr>
                <td className="py-2.5">
                  <span className="font-semibold">R</span> — Respiratory rate &ge; 30 l/p
                </td>
                <td className="py-2.5 text-ink-2">
                  Nhịp thở <span className="tnum">24 lần/phút</span>
                </td>
                <td className="py-2.5 text-right font-mono font-semibold">0</td>
              </tr>
              <tr>
                <td className="py-2.5">
                  <span className="font-semibold">B</span> — Huyết áp tâm thu &lt; 90 hoặc tâm trương &le; 60
                </td>
                <td className="py-2.5 text-ink-2">
                  Huyết áp <span className="tnum">125/75 mmHg</span> (ổn định)
                </td>
                <td className="py-2.5 text-right font-mono font-semibold">0</td>
              </tr>
              <tr className="bg-sunken/40">
                <td className="py-2.5">
                  <span className="font-semibold">65</span> — Tuổi &ge; 65
                </td>
                <td className="py-2.5 text-ink-2">
                  <span className="tnum font-semibold">67 tuổi</span>
                </td>
                <td className="py-2.5 text-right font-mono font-semibold text-danger">+1</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-md border border-line bg-sunken p-3 text-[14px]">
          <div>
            <span className="font-semibold text-ink">Khuyến nghị lâm sàng:</span> Tỷ lệ tử vong 30 ngày ước tính <span className="tnum font-semibold">9.2%</span>. Chỉ định điều trị nội trú tại Khoa Nội tổng hợp.
          </div>
          <div className="flex gap-1.5">
            <EvidenceChip id="S-IDSA" />
            <EvidenceChip id="S-UTD-CAP" />
          </div>
        </div>
      </section>

      {/* 3. Differential Diagnosis Ranking & Human Gate 3 */}
      <section className="rounded-lg border border-line bg-surface p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
          <div>
            <span className="text-[13px] font-semibold text-ink-3">CHẨN ĐOÁN PHÂN BIỆT &amp; XẾP HẠNG</span>
            <h3 className="text-base font-semibold">Đề xuất Chẩn đoán Xác định Tiếp nhận (GATE_3)</h3>
          </div>
          <StatusLabel kind={gate3Approved ? 'confirmed' : 'pending'} label={gate3Approved ? 'GATE 3 Đã chấp thuận' : 'Chờ Bác sĩ duyệt'} />
        </div>

        <div className="mt-4 space-y-3">
          {/* Top Choice: CAP J18.9 */}
          <div className={`rounded-lg border p-4 transition-colors ${gate3Approved ? 'border-ok bg-ok-bg/30' : 'border-line-strong bg-surface'}`}>
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-2">
                  <span className="inline-flex items-center justify-center rounded bg-ink px-1.5 py-0.5 font-mono text-[11px] font-semibold text-surface">
                    ƯU TIÊN 1
                  </span>
                  <h4 className="text-base font-bold text-ink">
                    J18.9 — Viêm phổi mắc phải cộng đồng (CAP), mức độ trung bình
                  </h4>
                </div>
                <p className="mt-1 text-[14px] text-ink-2">
                  Căn cứ: Sốt cao, ho khạc đờm đặc, SpO₂ 92%, CRP tăng cao 86 mg/L, Bạch cầu 14.2 × 10⁹/L, CURB-65 = 2.
                </p>
              </div>
              <span className="tnum rounded-full border border-line px-2.5 py-1 text-sm font-semibold text-ink">
                Xác suất 78%
              </span>
            </div>

            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-line/70 pt-2.5 text-[13px] text-ink-3">
              <span>Mã ICD-10: J18.9 · Tiêu chuẩn IDSA/ATS &amp; Bộ Y tế</span>
              <div className="flex gap-1.5">
                <EvidenceChip id="S-IDSA" />
                <EvidenceChip id="S-UTD-CAP" />
              </div>
            </div>
          </div>

          {/* Differential 2: AE-COPD */}
          <div className="rounded-lg border border-line bg-sunken/40 p-3.5 opacity-80">
            <div className="flex items-start justify-between gap-2">
              <div>
                <span className="font-medium text-ink">2. J44.1 — Đợt cấp bệnh phổi tắc nghẽn mạn tính (AE-COPD)</span>
                <p className="mt-0.5 text-[13px] text-ink-2">Ít nghĩ tới: Không có tiền sử hút thuốc lá nặng, không có dấu hiệu co kéo cơ hô hấp phụ kéo dài.</p>
              </div>
              <span className="tnum text-xs font-medium text-ink-3">14%</span>
            </div>
          </div>

          {/* Differential 3: Pulmonary TB */}
          <div className="rounded-lg border border-line bg-sunken/40 p-3.5 opacity-70">
            <div className="flex items-start justify-between gap-2">
              <div>
                <span className="font-medium text-ink">3. A15.0 — Lao phổi thâm nhiễm</span>
                <p className="mt-0.5 text-[13px] text-ink-2">Theo dõi: Diễn tiến cấp tính 3 ngày, nếu không đáp ứng kháng sinh sau 72 giờ sẽ làm AFB đờm.</p>
              </div>
              <span className="tnum text-xs font-medium text-ink-3">8%</span>
            </div>
          </div>
        </div>

        {/* Human Gate 3 Action Bar */}
        <div className="mt-5 border-t border-line pt-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-[13px] font-semibold text-ink-3">QUY TRÌNH DUYỆT (HUMAN GATE 3 - DIAGNOSIS ACCEPT)</p>
              <p className="text-[14px] text-ink-2">
                Bác sĩ điều trị kiểm tra tính chính xác của chẩn đoán lâm sàng trước khi chuyển sang bước lập y lệnh.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {role === 'doctor' ? (
                <>
                  {!gate3Approved ? (
                    <button
                      type="button"
                      onClick={onApproveGate3}
                      className="inline-flex items-center gap-1.5 rounded-md border border-ink bg-ink px-4 py-2 text-[14px] font-medium text-surface hover:bg-ink-2"
                    >
                      <Check size={16} aria-hidden />
                      Bác sĩ xác nhận chẩn đoán J18.9 (GATE 3)
                    </button>
                  ) : (
                    <div className="flex items-center gap-2">
                      <span className="inline-flex items-center gap-1.5 rounded-md border border-ok bg-ok-bg px-3 py-1.5 text-[14px] font-medium text-ok">
                        <CheckCircle2 size={16} aria-hidden />
                        Đã chốt GATE 3
                      </span>
                      <button
                        type="button"
                        onClick={onNavigateToOrders}
                        className="inline-flex items-center gap-1.5 rounded-md border border-ink bg-ink px-3.5 py-1.5 text-[14px] font-medium text-surface hover:bg-ink-2"
                      >
                        Sang lập Y Lệnh (Bước 2)
                        <ChevronRight size={15} aria-hidden />
                      </button>
                    </div>
                  )}
                </>
              ) : (
                <div className="rounded-md border border-line bg-sunken px-3 py-2 text-[13px] text-ink-2">
                  <ShieldAlert size={14} className="mr-1.5 inline text-ink-3" aria-hidden />
                  Vai Điều dưỡng: Quyền xác nhận chẩn đoán thuộc thẩm quyền Bác sĩ.
                </div>
              )}
            </div>
          </div>
        </div>
      </section>
    </div>
  )
}

