import {
  ArrowRight,
  Bot,
  Calculator,
  CheckCircle2,
  ExternalLink,
  FileCheck2,
  FileSignature,
} from 'lucide-react'
import { useContext, useState } from 'react'
import { SignGateDialog } from '../../components/clinical/SignGateDialog'
import { SourceContext } from '../../components/SourceContext'
import { useClinicalStore } from '../../store/clinicalStore'
import type { Encounter, Patient } from '../../types/clinical'

export function DiagnosisStep({
  patient,
  encounter,
  onProceed,
}: {
  patient: Patient
  encounter: Encounter
  onProceed: () => void
}) {
  const { openSource } = useContext(SourceContext)
  const { approveDiagnosisGate3, advanceStage } = useClinicalStore()
  const [signModalOpen, setSignModalOpen] = useState(false)

  // CURB-65 criteria state
  const [curbC, setCurbC] = useState(false) // Confusion
  const [curbU, setCurbU] = useState(false) // Urea > 7
  const [curbR, setCurbR] = useState(encounter.intake.vitals.respiratoryRate >= 30) // RR >= 30
  const [curbB, setCurbB] = useState(
    encounter.intake.vitals.bloodPressureSystolic < 90 || encounter.intake.vitals.bloodPressureDiastolic <= 60
  )
  const [curb65, setCurb65] = useState(patient.age >= 65) // Age >= 65

  // Total CURB-65
  const curbScore = (curbC ? 1 : 0) + (curbU ? 1 : 0) + (curbR ? 1 : 0) + (curbB ? 1 : 0) + (curb65 ? 1 : 0)

  const isApproved = encounter.diagnosis.status === 'approved_gate3'

  const handleSignConfirm = (doctorName: string) => {
    approveDiagnosisGate3(
      encounter.id,
      {
        primaryDiagnosis: {
          ...encounter.diagnosis.primaryDiagnosis,
          curb65Score: curbScore,
        },
      },
      doctorName
    )
  }

  const handleProceedToOrders = () => {
    advanceStage(encounter.id, 'orders')
    onProceed()
  }

  return (
    <div className="space-y-6">
      {/* Step Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="rounded bg-line px-2 py-0.5 font-mono text-[11px] font-bold uppercase tracking-wider text-ink">
              GATE 3
            </span>
            <h2 className="text-[18px] font-bold text-ink">Giai đoạn 4: Đánh giá Lâm sàng & Chốt Chẩn đoán</h2>
          </div>
          <p className="text-[12px] text-ink-2 mt-0.5">
            Xác lập chẩn đoán theo phân loại quốc tế ICD-10, chấm thang điểm nguy cơ CURB-65 và ký số pháp lý
          </p>
        </div>

        <div className="flex items-center gap-2">
          {!isApproved ? (
            <button
              type="button"
              onClick={() => setSignModalOpen(true)}
              className="inline-flex items-center gap-2 rounded-lg border border-ink bg-ink px-4 py-2 text-[13px] font-semibold text-surface hover:bg-ink-2 transition-colors shadow-xs"
            >
              <FileSignature className="h-4 w-4" />
              <span>Ký Phê duyệt Chẩn đoán (GATE_3)</span>
            </button>
          ) : (
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-[12px] font-bold text-emerald-700">
                <CheckCircle2 className="h-4 w-4" />
                <span>Đã ký bởi: {encounter.diagnosis.signedBy} ({encounter.diagnosis.signedAt})</span>
              </span>

              <button
                type="button"
                onClick={handleProceedToOrders}
                className="inline-flex items-center gap-1.5 rounded-lg border border-ink bg-ink px-4 py-1.5 text-[13px] font-semibold text-surface hover:bg-ink-2 transition-colors shadow-xs"
              >
                <span>Sang Ra Y lệnh & Kê đơn</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column (7 cols): Primary & Differential Diagnoses */}
        <div className="lg:col-span-7 space-y-6">
          {/* Primary Diagnosis Card */}
          <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <div className="flex items-center gap-2">
                <FileCheck2 className="h-4 w-4 text-ink-2" />
                <h3 className="text-[14px] font-semibold text-ink">Chẩn đoán Xác định (Primary Diagnosis)</h3>
              </div>
              <span className="rounded bg-emerald-500/10 border border-emerald-500/20 px-2 py-0.5 font-mono text-[11px] font-bold text-emerald-700">
                Độ tin cậy: {(encounter.diagnosis.primaryDiagnosis.confidence * 100).toFixed(0)}%
              </span>
            </div>

            <div className="rounded-lg border border-line-strong bg-sunken/40 p-4">
              <div className="flex items-center gap-2">
                <span className="rounded bg-ink px-2 py-0.5 font-mono text-[12px] font-bold text-surface">
                  {encounter.diagnosis.primaryDiagnosis.icd10}
                </span>
                <span className="text-[15px] font-bold text-ink">
                  {encounter.diagnosis.primaryDiagnosis.title}
                </span>
              </div>

              <p className="mt-3 text-[13px] text-ink leading-relaxed">
                {encounter.diagnosis.primaryDiagnosis.rationale}
              </p>

              <div className="mt-3 pt-3 border-t border-line flex items-center justify-between text-[11px]">
                <span className="text-ink-2">
                  Dẫn chứng: Quyết định 4815/QĐ-BYT Bộ Y tế Việt Nam
                </span>
                <button
                  type="button"
                  onClick={() => openSource(encounter.diagnosis.primaryDiagnosis.sourceId)}
                  className="inline-flex items-center gap-1 font-semibold text-ink hover:underline"
                >
                  <span>Xem tài liệu gốc</span>
                  <ExternalLink className="h-3 w-3" />
                </button>
              </div>
            </div>

            {/* Inpatient Clinical Pathway & Daily Rounding Roadmap */}
            <div className="rounded-lg border border-violet-500/20 bg-violet-500/5 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <span className="font-bold text-[13px] text-violet-950 flex items-center gap-1.5">
                  <span>📋 Phác Đồ Điều Trị & Lộ Trình Đi Buồng Từng Ngày (IDSA/ATS & BYT)</span>
                </span>
                <span className="rounded bg-violet-500/15 text-violet-900 font-mono text-[10px] font-bold px-2 py-0.5">
                  Phác đồ CAP Nội trú
                </span>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5 text-[11.5px]">
                <div className="rounded border border-line bg-surface p-2.5 space-y-1">
                  <div className="font-bold text-ink">Ngày 1: Cấp tính</div>
                  <p className="text-ink-2 leading-relaxed">
                    Kháng sinh IV kép (Ceftriaxone + Azithromycin), bù dịch, đo DHST mỗi 4h, làm xét nghiệm nền (CBC, CRP, eGFR, INR).
                  </p>
                </div>

                <div className="rounded border border-line bg-surface p-2.5 space-y-1">
                  <div className="font-bold text-ink">Ngày 2: Theo dõi 48h</div>
                  <p className="text-ink-2 leading-relaxed">
                    Đánh giá đáp ứng lâm sàng, đờm loãng, làm lại INR sau 48h đối soát tương tác Warfarin, theo dõi hạ sốt.
                  </p>
                </div>

                <div className="rounded border border-line bg-surface p-2.5 space-y-1">
                  <div className="font-bold text-ink">Ngày 3: Step-Down</div>
                  <p className="text-ink-2 leading-relaxed">
                    Delta CRP giảm &gt; 50%, hạ sốt &gt; 24h ➔ Chuyển kháng sinh uống (Cefuroxime), ngưng dịch truyền, chuẩn bị ra viện.
                  </p>
                </div>
              </div>
            </div>
          </div>

          {/* AI Differential Diagnoses Ranking */}
          <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-3">
            <div className="flex items-center justify-between border-b border-line pb-2">
              <div className="flex items-center gap-2">
                <Bot className="h-4 w-4 text-violet-600" />
                <h3 className="text-[14px] font-semibold text-ink">Chẩn đoán Phân biệt (AI Differential Ranking)</h3>
              </div>
              <span className="text-[11px] font-mono text-ink-2">GraphRAG Evidence</span>
            </div>

            <div className="space-y-3">
              {encounter.diagnosis.differentials.map((diff, idx) => (
                <div key={idx} className="rounded-lg border border-line bg-sunken/30 p-3.5 space-y-2">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[11px] font-bold text-ink-2">{diff.icd10}</span>
                      <span className="font-semibold text-[13px] text-ink">{diff.title}</span>
                    </div>
                    <span className="font-mono text-[11px] text-ink-2">
                      Xác suất: {(diff.probability * 100).toFixed(0)}%
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-[12px] pt-1">
                    <div className="rounded bg-emerald-500/5 p-2 text-emerald-800 border border-emerald-500/20">
                      <span className="font-semibold block text-[11px]">Bằng chứng ủng hộ:</span>
                      {diff.evidencePro.join(', ')}
                    </div>
                    <div className="rounded bg-red-500/5 p-2 text-red-800 border border-red-500/20">
                      <span className="font-semibold block text-[11px]">Bằng chứng phản biện:</span>
                      {diff.evidenceContra.join(', ')}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Right Column (5 cols): Interactive CURB-65 Calculator */}
        <div className="lg:col-span-5 space-y-6">
          <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-2">
              <div className="flex items-center gap-2">
                <Calculator className="h-4 w-4 text-ink-2" />
                <h3 className="text-[14px] font-semibold text-ink">Thang điểm CURB-65</h3>
              </div>
              <span className="rounded bg-sunken px-2 py-0.5 font-mono text-[12px] font-bold text-ink">
                Điểm số: {curbScore} / 5
              </span>
            </div>

            <div className="space-y-2.5 text-[12px]">
              <label className="flex items-start gap-2.5 rounded-lg border border-line p-2.5 cursor-pointer hover:bg-sunken/50 transition-colors">
                <input
                  type="checkbox"
                  checked={curbC}
                  onChange={(e) => setCurbC(e.target.checked)}
                  className="mt-0.5 rounded border-line text-ink"
                />
                <div>
                  <span className="font-semibold text-ink">C - Confusion (Ý thức sa sút / Mất định hướng)</span>
                  <p className="text-ink-2 text-[11px]">Điểm viết tắt tâm thần ≤ 8 hoặc lú lẫn cấp</p>
                </div>
              </label>

              <label className="flex items-start gap-2.5 rounded-lg border border-line p-2.5 cursor-pointer hover:bg-sunken/50 transition-colors">
                <input
                  type="checkbox"
                  checked={curbU}
                  onChange={(e) => setCurbU(e.target.checked)}
                  className="mt-0.5 rounded border-line text-ink"
                />
                <div>
                  <span className="font-semibold text-ink">U - Urea (Ure máu &gt; 7 mmol/L / BUN &gt; 19 mg/dL)</span>
                  <p className="text-ink-2 text-[11px]">Chỉ số suy giảm chức năng chuyển hóa</p>
                </div>
              </label>

              <label className="flex items-start gap-2.5 rounded-lg border border-line p-2.5 cursor-pointer hover:bg-sunken/50 transition-colors">
                <input
                  type="checkbox"
                  checked={curbR}
                  onChange={(e) => setCurbR(e.target.checked)}
                  className="mt-0.5 rounded border-line text-ink"
                />
                <div>
                  <span className="font-semibold text-ink">R - Respiratory rate (Nhịp thở ≥ 30 lần/phút)</span>
                  <p className="text-ink-2 text-[11px]">Hiện tại: {encounter.intake.vitals.respiratoryRate} ck/phút</p>
                </div>
              </label>

              <label className="flex items-start gap-2.5 rounded-lg border border-line p-2.5 cursor-pointer hover:bg-sunken/50 transition-colors">
                <input
                  type="checkbox"
                  checked={curbB}
                  onChange={(e) => setCurbB(e.target.checked)}
                  className="mt-0.5 rounded border-line text-ink"
                />
                <div>
                  <span className="font-semibold text-ink">B - Blood pressure (Huyết áp tụt)</span>
                  <p className="text-ink-2 text-[11px]">Huyết áp tâm thu &lt; 90 mmHg hoặc tâm trương ≤ 60 mmHg</p>
                </div>
              </label>

              <label className="flex items-start gap-2.5 rounded-lg border border-line p-2.5 cursor-pointer hover:bg-sunken/50 transition-colors">
                <input
                  type="checkbox"
                  checked={curb65}
                  onChange={(e) => setCurb65(e.target.checked)}
                  className="mt-0.5 rounded border-line text-ink"
                />
                <div>
                  <span className="font-semibold text-ink">65 - Age (Tuổi ≥ 65 tuổi)</span>
                  <p className="text-ink-2 text-[11px]">Bệnh nhân: {patient.age} tuổi (+1 điểm)</p>
                </div>
              </label>
            </div>

            {/* CURB-65 Result Assessment */}
            <div
              className={`rounded-lg p-3 text-[12px] border ${
                curbScore >= 3
                  ? 'border-red-500/40 bg-red-500/10 text-red-800'
                  : curbScore >= 2
                  ? 'border-amber-500/40 bg-amber-500/10 text-amber-800'
                  : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-800'
              }`}
            >
              <span className="font-bold block">
                Khuyến nghị xử trí theo CURB-65 = {curbScore} điểm:
              </span>
              {curbScore >= 3 ? (
                <p className="mt-0.5">Viêm phổi nặng. Nguy cơ tử vong cao. Cần cân nhắc nhập khoa Hồi sức tích cực (ICU).</p>
              ) : curbScore >= 2 ? (
                <p className="mt-0.5">Mức độ trung bình. Khuyến cáo điều trị Nội trú tại Khoa Nội. Theo dõi sát sinh hiệu.</p>
              ) : (
                <p className="mt-0.5">Mức độ nhẹ. Có thể cân nhắc điều trị ngoại trú nếu không có biến chứng hoặc bệnh nền phối hợp.</p>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Sign Gate Dialog for GATE_3 */}
      <SignGateDialog
        isOpen={signModalOpen}
        gateCode="GATE_3"
        gateTitle="Phê duyệt Chẩn đoán & Thang điểm CURB-65"
        signerRole="DOCTOR"
        summary={[
          { label: 'Chẩn đoán xác định', value: `${encounter.diagnosis.primaryDiagnosis.icd10} - ${encounter.diagnosis.primaryDiagnosis.title}` },
          { label: 'Thang điểm CURB-65', value: `${curbScore} / 5 (Điều trị Nội trú)` },
          { label: 'Người bệnh', value: `${patient.fullName} (${patient.age}T - PID: ${patient.pid})` },
        ]}
        onClose={() => setSignModalOpen(false)}
        onSign={handleSignConfirm}
      />
    </div>
  )
}
