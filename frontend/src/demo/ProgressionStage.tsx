import {
  AlertTriangle,
  ArrowDownRight,
  ArrowRight,
  Check,
  CheckCircle2,
  FileCheck,
  ShieldCheck,
  Stethoscope,
} from 'lucide-react'
import { EvidenceChip } from '../components/EvidenceChip'
import { StatusLabel } from '../components/StatusLabel'
import type { RoleId } from '../types'

interface ProgressionStageProps {
  role: RoleId
  gate6Approved: boolean
  onApproveGate6: () => void
  gate5Approved: boolean
  onApproveGate5: () => void
}

export function ProgressionStage({
  role,
  gate6Approved,
  onApproveGate6,
  gate5Approved,
  onApproveGate5,
}: ProgressionStageProps) {
  const isDoctor = role === 'doctor'

  return (
    <div className="space-y-5">
      {/* 1. Day 3 Bedside Clinical Assessment */}
      <section className="rounded-lg border border-line bg-surface p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
          <div className="flex items-center gap-2">
            <Stethoscope size={18} className="text-ink" aria-hidden />
            <div>
              <span className="text-[12px] font-semibold text-ink-3">ĐÁNH GIÁ ĐI BUỒNG SÁNG NGÀY 3 (MORNING ROUND)</span>
              <h2 className="text-base font-semibold text-ink">Diễn Tiến Lâm Sàng Sau 48 Giờ Điều Trị</h2>
            </div>
          </div>
          <StatusLabel kind="confirmed" label="Đáp ứng lâm sàng tốt" />
        </div>

        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-md border border-line bg-sunken p-3">
            <span className="text-[12px] text-ink-3">Thân nhiệt 24h qua</span>
            <p className="tnum mt-1 text-lg font-bold text-ok">36.8 °C</p>
            <p className="text-[12px] text-ink-2">Hết sốt hoàn toàn &gt; 24 giờ</p>
          </div>
          <div className="rounded-md border border-line bg-sunken p-3">
            <span className="text-[12px] text-ink-3">Hô hấp khí phòng</span>
            <p className="tnum mt-1 text-lg font-bold text-ok">SpO₂ 97%</p>
            <p className="text-[12px] text-ink-2">Đã cai oxy mũi (trước 92%)</p>
          </div>
          <div className="rounded-md border border-line bg-sunken p-3">
            <span className="text-[12px] text-ink-3">Nhịp thở &amp; Mạch</span>
            <p className="tnum mt-1 text-lg font-bold text-ink">18 l/p · 76 l/p</p>
            <p className="text-[12px] text-ink-2">Huyết động ổn định 120/75</p>
          </div>
          <div className="rounded-md border border-line bg-sunken p-3">
            <span className="text-[12px] text-ink-3">Khám phổi</span>
            <p className="mt-1 text-base font-semibold text-ink">Giảm ran nổ</p>
            <p className="text-[12px] text-ink-2">Ho ít đờm trong, ăn uống tốt</p>
          </div>
        </div>
      </section>

      {/* 2. Dynamic Delta Lab Comparison Table */}
      <section className="rounded-lg border border-line bg-surface p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
          <div>
            <span className="text-[12px] font-semibold text-ink-3">ĐỐI CHIẾU XÉT NGHIỆM ĐỘNG</span>
            <h3 className="text-base font-semibold text-ink">Bảng Biến Thiên Chỉ Số Cận Lâm Sàng (ΔLab)</h3>
          </div>
          <span className="text-[13px] text-ink-3">Mẫu lấy lại sau 48h (08:00 sáng Ngày 3)</span>
        </div>

        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-[14px]">
            <thead>
              <tr className="border-b border-line text-ink-3">
                <th className="pb-2 font-medium">Chỉ số xét nghiệm</th>
                <th className="pb-2 font-medium">Ngày 1 (Nhập viện)</th>
                <th className="pb-2 font-medium">Ngày 3 (Hiện tại)</th>
                <th className="pb-2 font-medium">Mức biến thiên (ΔLab)</th>
                <th className="pb-2 text-right font-medium">Đánh giá an toàn</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line text-ink">
              <tr className="bg-ok-bg/30">
                <td className="py-2.5 font-semibold">CRP (Định lượng)</td>
                <td className="tnum py-2.5 text-danger font-medium">86.0 mg/L</td>
                <td className="tnum py-2.5 font-bold text-ok">18.2 mg/L</td>
                <td className="tnum py-2.5 font-semibold text-ok">
                  <span className="inline-flex items-center gap-0.5">
                    <ArrowDownRight size={14} /> -78.8%
                  </span>
                </td>
                <td className="py-2.5 text-right">
                  <StatusLabel kind="confirmed" label="Đáp ứng kháng sinh rất tốt" />
                </td>
              </tr>
              <tr>
                <td className="py-2.5 font-semibold">Bạch cầu (WBC)</td>
                <td className="tnum py-2.5 text-danger font-medium">14.2 × 10⁹/L</td>
                <td className="tnum py-2.5 font-bold text-ok">8.6 × 10⁹/L</td>
                <td className="tnum py-2.5 font-semibold text-ok">
                  <span className="inline-flex items-center gap-0.5">
                    <ArrowDownRight size={14} /> -39.4%
                  </span>
                </td>
                <td className="py-2.5 text-right">
                  <StatusLabel kind="confirmed" label="Về khoảng bình thường" />
                </td>
              </tr>
              <tr>
                <td className="py-2.5 font-semibold">Creatinine &amp; eGFR</td>
                <td className="tnum py-2.5 text-ink-2">118 µmol/L (eGFR 48)</td>
                <td className="tnum py-2.5 text-ink">112 µmol/L (eGFR 51)</td>
                <td className="tnum py-2.5 text-ink-2">+6.2%</td>
                <td className="py-2.5 text-right">
                  <StatusLabel kind="info" label="Chức năng thận ổn định" />
                </td>
              </tr>
              <tr className="bg-sunken/40">
                <td className="py-2.5 font-semibold">INR (Đông máu Warfarin)</td>
                <td className="tnum py-2.5 text-ink-2">2.4</td>
                <td className="tnum py-2.5 font-bold text-ok">2.3</td>
                <td className="tnum py-2.5 text-ink-2">-4.1%</td>
                <td className="py-2.5 text-right">
                  <StatusLabel kind="confirmed" label="Trong mục tiêu (2.0–3.0)" />
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div className="mt-3 rounded-md border border-line bg-sunken p-3 text-[13px] text-ink-2">
          <strong className="text-ink">Ghi nhận dược lâm sàng:</strong> Không xảy ra tương tác làm tăng INR ngoài tầm kiểm soát giữa Azithromycin và Warfarin. Chỉ số đông máu ổn định tuyệt đối trong ngưỡng đích điều trị rung nhĩ.
        </div>
      </section>

      {/* 3. IV-to-Oral Step-Down Switch & GATE_6 */}
      <section className="rounded-lg border border-line bg-surface p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
          <div>
            <span className="text-[12px] font-semibold text-ink-3">HỖ TRỢ RA QUYẾT ĐỊNH XUỐNG THANG (IV-TO-ORAL SWITCH)</span>
            <h3 className="text-base font-semibold text-ink">Đề Xuất Chuyển Kháng Sinh Uống (GATE_6)</h3>
          </div>
          <StatusLabel
            kind={gate6Approved ? 'confirmed' : 'pending'}
            label={gate6Approved ? 'GATE 6 Đã duyệt xuống thang' : 'Chờ Bác sĩ duyệt'}
          />
        </div>

        <div className="mt-3 rounded-md border border-line bg-sunken p-3.5 text-[14px]">
          <p className="font-semibold text-ink">
            Kiểm tra 4 tiêu chuẩn chuyển đổi theo Hướng dẫn IDSA/ATS &amp; Bộ Y tế:
          </p>
          <ul className="mt-2 grid gap-1.5 sm:grid-cols-2 text-ink-2">
            <li className="flex items-center gap-2">
              <CheckCircle2 size={16} className="text-ok shrink-0" />
              <span>Hết sốt &gt; 24 giờ (<span className="tnum font-medium text-ink">36.8°C</span>)</span>
            </li>
            <li className="flex items-center gap-2">
              <CheckCircle2 size={16} className="text-ok shrink-0" />
              <span>Huyết động ổn định, thở khí phòng <span className="tnum font-medium text-ink">SpO₂ 97%</span></span>
            </li>
            <li className="flex items-center gap-2">
              <CheckCircle2 size={16} className="text-ok shrink-0" />
              <span>Chỉ số viêm giảm rõ rệt (<span className="tnum font-medium text-ink">ΔCRP -78.8%</span>)</span>
            </li>
            <li className="flex items-center gap-2">
              <CheckCircle2 size={16} className="text-ok shrink-0" />
              <span>Đường tiêu hóa dung nạp tốt, uống được thuốc</span>
            </li>
          </ul>

          <div className="mt-3 flex items-center justify-between border-t border-line pt-2 text-[13px]">
            <span className="text-ink-3">Khuyến cáo: Đủ điều kiện ngưng Ceftriaxone tiêm TM và cai thở oxy.</span>
            <div className="flex gap-1.5">
              <EvidenceChip id="S-IDSA" />
              <EvidenceChip id="S-UTD-CAP" />
            </div>
          </div>
        </div>

        {/* Change Plan Box */}
        <div className="mt-3 rounded-lg border border-line-strong p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="font-semibold text-ink">Kế hoạch điều trị tiếp theo:</p>
              <div className="mt-1 flex items-center gap-2 text-[14px] text-ink-2">
                <span className="line-through text-ink-3">Ceftriaxone 1g TMC chậm</span>
                <ArrowRight size={14} className="text-ink" />
                <span className="font-semibold text-ink">Cefuroxime axetil 500mg x 1 viên x 2 lần/ngày (Uống sau ăn)</span>
              </div>
            </div>

            {isDoctor ? (
              <button
                type="button"
                onClick={onApproveGate6}
                disabled={gate6Approved}
                className="inline-flex items-center gap-1.5 rounded-md border border-ink bg-ink px-3.5 py-1.5 text-[14px] font-medium text-surface hover:bg-ink-2 disabled:opacity-60"
              >
                <Check size={16} aria-hidden />
                {gate6Approved ? 'Bác sĩ đã phê duyệt GATE 6' : 'Bác sĩ duyệt xuống thang (GATE 6)'}
              </button>
            ) : (
              <span className="text-[13px] text-ink-3">Vai Điều dưỡng: Chờ Bác sĩ đi buồng xác nhận.</span>
            )}
          </div>
        </div>
      </section>

      {/* 4. MoH Form 01/BV-BYT Discharge Summary & GATE_5 */}
      <section className="rounded-lg border border-line bg-surface p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
          <div className="flex items-center gap-2">
            <FileCheck size={18} className="text-ink" aria-hidden />
            <div>
              <span className="text-[12px] font-semibold text-ink-3">BẢN TÓM TẮT HỒ SƠ BỆNH ÁN RA VIỆN (MẪU 01/BV-BYT)</span>
              <h3 className="text-base font-semibold text-ink">Ký Duyệt Xuất Viện &amp; Kê Toa Ngoại Trú (GATE_5)</h3>
            </div>
          </div>
          <StatusLabel
            kind={gate5Approved ? 'confirmed' : 'pending'}
            label={gate5Approved ? 'GATE 5 Đã ký xuất viện' : 'Chờ Bác sĩ ký xuất viện'}
          />
        </div>

        <div className="mt-4 rounded-lg border border-line bg-sunken/40 p-4 space-y-3 text-[14px]">
          <div>
            <span className="text-[12px] font-semibold text-ink-3">CHẨN ĐOÁN XUẤT VIỆN</span>
            <p className="font-semibold text-ink">
              Viêm phổi mắc phải cộng đồng mức độ trung bình (đã ổn định) / Rung nhĩ mạn tính - Suy thận mạn độ 3a.
            </p>
          </div>

          <div className="border-t border-line/60 pt-2.5">
            <span className="text-[12px] font-semibold text-ink-3">TOA THUỐC ĐIỀU TRỊ NGOẠI TRÚ (5 NGÀY)</span>
            <ol className="mt-1.5 list-decimal space-y-1 pl-4 text-ink">
              <li>
                <strong className="text-ink">Cefuroxime axetil 500mg:</strong> Uống 1 viên x 2 lần/ngày (sáng 08:00, chiều 18:00) sau khi ăn. Số lượng: 10 viên.
              </li>
              <li>
                <strong className="text-ink">Warfarin 3mg:</strong> Tiếp tục uống 1 viên/ngày vào lúc 20:00 tối (uống cố định giờ).
              </li>
              <li>
                <strong className="text-ink">Hẹn tái khám:</strong> Tái khám và xét nghiệm lại INR, Creatinine máu sau 7 ngày tại Phòng khám Tim mạch.
              </li>
            </ol>
          </div>

          <div className="rounded-md border border-watch/40 bg-watch-bg/20 p-3 text-[13px] text-ink">
            <div className="flex items-start gap-2">
              <AlertTriangle size={15} className="mt-0.5 shrink-0 text-watch" />
              <div>
                <strong className="text-ink">Cảnh báo an toàn người bệnh dùng thuốc chống đông:</strong> Dặn người bệnh và người nhà theo dõi sát các dấu hiệu xuất huyết: chảy máu chân răng kéo dài, vết bầm tím tự nhiên dưới da, tiểu đỏ, đi ngoài phân đen. Nếu có phải đến viện ngay.
              </div>
            </div>
          </div>
        </div>

        {/* Human Gate 5 Sign-off */}
        <div className="mt-4 border-t border-line pt-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <ShieldCheck size={16} className="text-ok" />
            <span className="text-[13px] text-ink-2">
              Bảo tồn tính bất biến: Hồ sơ sau khi ký duyệt sẽ lưu vĩnh viễn vào Event Store (Bất biến #5).
            </span>
          </div>

          {isDoctor ? (
            <button
              type="button"
              onClick={onApproveGate5}
              disabled={gate5Approved}
              className="inline-flex items-center gap-1.5 rounded-md border border-ink bg-ink px-4 py-2 text-[14px] font-medium text-surface hover:bg-ink-2 disabled:opacity-60"
            >
              <Check size={16} aria-hidden />
              {gate5Approved ? 'Bác sĩ đã ký duyệt xuất viện (GATE 5)' : 'Bác sĩ ký duyệt xuất viện (GATE 5)'}
            </button>
          ) : (
            <span className="text-[13px] text-ink-3">Vai Điều dưỡng: Thẩm quyền ký xuất viện thuộc Bác sĩ điều trị.</span>
          )}
        </div>
      </section>
    </div>
  )
}

