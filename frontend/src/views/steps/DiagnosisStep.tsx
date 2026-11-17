import {
  ArrowRight,
  Bot,
  Calculator,
  CheckCircle2,
  ExternalLink,
  FileCheck2,
  FileSignature,
  HelpCircle,
  Network,
  Sparkles,
} from 'lucide-react'
import { useContext, useState } from 'react'
import { clinicalApi, type DiagnosticAgentResult } from '../../api/client'
import { KnowledgeGraphModal } from '../../components/clinical/KnowledgeGraphModal'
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
  const [kgModalOpen, setKgModalOpen] = useState(false)

  // AI Diagnostic Agent State
  const [aiResult, setAiResult] = useState<DiagnosticAgentResult | null>(null)
  const [isAiRunning, setIsAiRunning] = useState(false)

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

  const handleRunAiDiagnosis = async () => {
    setIsAiRunning(true)
    try {
      const labMap: Record<string, number> = {}
      ;(encounter.labResults || []).forEach((item) => {
        const num = typeof item.value === 'number' ? item.value : parseFloat(item.value)
        if (!isNaN(num)) {
          labMap[item.name.toLowerCase()] = num
          labMap[item.code.toLowerCase()] = num
        }
      })

      const res = await clinicalApi.runDiagnosis({
        patient_id: patient.pid,
        encounter_id: encounter.id,
        patient_name: patient.fullName,
        age: patient.age,
        gender: patient.gender,
        chief_complaint: encounter.intake.chiefComplaint,
        symptoms: encounter.intake.symptoms.map((s) => s.label),
        vitals: encounter.intake.vitals,
        active_medications: patient.currentMedications,
        allergies: patient.allergies.map((a) => a.allergen),
        lab_results: labMap,
      })
      setAiResult(res)

      // Đồng bộ điểm CURB-65 nếu AI trả về
      if (res.data.curb65) {
        setCurb65(patient.age >= 65)
        setCurbR(encounter.intake.vitals.respiratoryRate >= 30)
      }
    } catch (err) {
      console.error('Lỗi khi kích hoạt AI Diagnostic Agent:', err)
    } finally {
      setIsAiRunning(false)
    }
  }

  const handleSignConfirm = async (doctorName: string) => {
    try {
      await clinicalApi.approveGate('GATE_3', {
        actor_role: 'attending_physician',
        actor_id: doctorName,
        payload: { encounter_id: encounter.id },
      })
    } catch (err) {
      console.warn('Lỗi Event Store ghi nhận cổng GATE_3:', err)
    }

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

      {/* Live AI Hybrid RAG Trigger Bar */}
      <div className="rounded-xl border border-violet-500/30 bg-violet-500/5 p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-violet-600 text-white shadow-xs">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-[14px] font-bold text-violet-950">AI Differential Diagnosis Engine (F0–F7 Hybrid RAG)</h3>
              <span className="rounded bg-violet-600/10 px-2 py-0.2 font-mono text-[10px] font-bold text-violet-700">
                469 Nodes | 502 Edges
              </span>
            </div>
            <p className="text-[12px] text-violet-900/80">
              Đối chiếu 204 triệu chứng Mila DDXPlus, mô hình xác suất MIT EMR 270k bệnh án và phát hiện bệnh cấp cứu nguy kịch (Must-Not-Miss)
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setKgModalOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-300 dark:border-indigo-700 bg-surface px-3 py-2 text-[12.5px] font-semibold text-indigo-700 dark:text-indigo-300 hover:bg-indigo-50 dark:hover:bg-indigo-950/40 transition-colors shadow-2xs"
            title="Trực quan hóa Đồ thị Tri thức Chẩn đoán & DDx"
          >
            <Network className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
            <span>Trực quan hóa KG</span>
          </button>

          <button
            type="button"
            onClick={handleRunAiDiagnosis}
            disabled={isAiRunning}
            className="inline-flex items-center gap-2 rounded-lg border border-violet-700 bg-violet-700 px-4 py-2 text-[12.5px] font-bold text-white hover:bg-violet-800 disabled:opacity-50 transition-colors shadow-xs"
          >
            <Bot className="h-4 w-4" />
            <span>{isAiRunning ? 'Đang suy luận Knowledge Graph...' : '🧠 Chạy Phân tầng Chẩn đoán AI'}</span>
          </button>
        </div>
      </div>

      {/* AI Inference Results Banner (if available) */}
      {aiResult && (
        <div className="space-y-4">
          {/* Active Questions from Knowledge Graph */}
          {aiResult.data.active_questions && aiResult.data.active_questions.length > 0 && (
            <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4 space-y-2">
              <div className="flex items-center gap-2 text-[13px] font-bold text-amber-900">
                <HelpCircle className="h-4 w-4 text-amber-600" />
                <span>Câu hỏi Khám bệnh Phân tách Lâm sàng (Active Questioning từ Knowledge Graph):</span>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-2 pt-1">
                {aiResult.data.active_questions.map((q, idx) => (
                  <div key={idx} className="rounded-lg border border-amber-500/20 bg-surface p-3 space-y-1">
                    <span className="font-mono text-[10px] font-bold text-amber-700">[{q.evidence_code}]</span>
                    <p className="text-[12px] font-medium text-ink leading-snug">{q.question_vi}</p>
                    <p className="text-[11px] text-ink-2 italic">{q.rationale}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* 3-Tier LOINC Workup Panel */}
          {aiResult.data.workup_panel && (
            <div className="rounded-xl border border-line bg-surface p-4 space-y-3">
              <div className="flex items-center justify-between border-b border-line pb-2">
                <span className="text-[13px] font-bold text-ink">Bộ Xét nghiệm LOINC 3 Tầng Khuyến nghị:</span>
                <span className="text-[11px] font-mono text-ink-2">Chuẩn hóa LOINC & Dual-Bounds</span>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                {/* Urgent STAT */}
                <div className="rounded-lg border border-red-500/20 bg-red-500/5 p-3 space-y-2">
                  <span className="text-[11px] font-bold text-red-700 uppercase tracking-wide">1. Khẩn cấp (STAT / Urgent):</span>
                  <div className="space-y-1.5">
                    {aiResult.data.workup_panel.urgent_stat.map((lab, i) => (
                      <div key={i} className="text-[11.5px] font-medium text-ink">
                        • {lab.name} <span className="font-mono text-[10px] text-ink-2">[{lab.loinc}]</span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Diagnostic */}
                <div className="rounded-lg border border-blue-500/20 bg-blue-500/5 p-3 space-y-2">
                  <span className="text-[11px] font-bold text-blue-700 uppercase tracking-wide">2. Chẩn đoán & Theo dõi:</span>
                  <div className="space-y-1.5">
                    {aiResult.data.workup_panel.diagnostic.map((lab, i) => (
                      <div key={i} className="text-[11.5px] font-medium text-ink">
                        • {lab.name} <span className="font-mono text-[10px] text-ink-2">[{lab.loinc}]</span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Baseline Safety */}
                <div className="rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-3 space-y-2">
                  <span className="text-[11px] font-bold text-emerald-700 uppercase tracking-wide">3. An toàn Nền:</span>
                  <div className="space-y-1.5">
                    {aiResult.data.workup_panel.baseline_safety.map((lab, i) => (
                      <div key={i} className="text-[11.5px] font-medium text-ink">
                        • {lab.name} <span className="font-mono text-[10px] text-ink-2">[{lab.loinc}]</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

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

      {/* Clinical Knowledge Graph Modal */}
      <KnowledgeGraphModal
        isOpen={kgModalOpen}
        onClose={() => setKgModalOpen(false)}
        patient={patient}
        encounter={encounter}
        initialFocusNode={encounter.diagnosis.primaryDiagnosis?.icd10 || 'J18.9'}
      />
    </div>
  )
}
