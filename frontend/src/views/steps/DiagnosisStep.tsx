import {
  ArrowRight,
  Bot,
  Calculator,
  Check,
  CheckCircle2,
  ExternalLink,
  FileCheck2,
  FileSignature,
  Flame,
  HelpCircle,
  Network,
  Plus,
  Search,
  ShieldAlert,
  Sparkles,
} from 'lucide-react'
import { useContext, useState } from 'react'
import { clinicalApi, type DiagnosticAgentResult, type KgNode } from '../../api/client'
import { KnowledgeGraphModal } from '../../components/clinical/KnowledgeGraphModal'
import { SignGateDialog } from '../../components/clinical/SignGateDialog'
import { SourceContext } from '../../components/SourceContext'
import { useClinicalStore } from '../../store/clinicalStore'
import type { Encounter, LabOrderItem, Patient } from '../../types/clinical'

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
  const { approveDiagnosisGate3, updateDiagnosisDraft, submitWorkupLabOrders, advanceStage } = useClinicalStore()
  const [signModalOpen, setSignModalOpen] = useState(false)
  const [kgModalOpen, setKgModalOpen] = useState(false)

  // AI Diagnostic Agent State
  const [aiResult, setAiResult] = useState<DiagnosticAgentResult | null>(null)
  const [isAiRunning, setIsAiRunning] = useState(false)

  // Multidimensional Risk Stratification Tabs: curb65 | psi | smart_cop | qsofa
  const [activeScoreTab, setActiveScoreTab] = useState<'curb65' | 'psi' | 'smart_cop' | 'qsofa'>('curb65')

  // Manual ICD-10 Search & Selection
  const [searchIcdQuery, setSearchIcdQuery] = useState('')
  const [isSearchingIcd, setIsSearchingIcd] = useState(false)
  const [searchedConditions, setSearchedConditions] = useState<KgNode[]>([])
  const [showIcdSearchDropdown, setShowIcdSearchDropdown] = useState(false)

  // CURB-65 criteria state - Tự động phát hiện từ Intake và Kết quả Xét nghiệm
  const hasHighUrea = (encounter.labResults || []).some(
    (l) =>
      (l.name.toLowerCase().includes('ure') ||
        l.name.toLowerCase().includes('bun') ||
        l.code.toLowerCase().includes('bun') ||
        l.code.toLowerCase().includes('ure')) &&
      parseFloat(String(l.value)) > 7
  )
  const [curbC, setCurbC] = useState(false) // Confusion
  const [curbU, setCurbU] = useState(hasHighUrea) // Urea > 7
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
        setCurbU(res.data.curb65.factors?.some((f) => f.includes('Urea') || f.includes('BUN')) || hasHighUrea)
        setCurbB(encounter.intake.vitals.bloodPressureSystolic < 90 || encounter.intake.vitals.bloodPressureDiastolic <= 60)
      }
    } catch (err) {
      console.error('Lỗi khi kích hoạt AI Diagnostic Agent:', err)
    } finally {
      setIsAiRunning(false)
    }
  }

  // 1-Click Adopt AI Primary Diagnosis
  const handleAdoptPrimary = (icd10: string, title: string, confidence: number = 0.95) => {
    updateDiagnosisDraft(encounter.id, {
      primaryDiagnosis: {
        icd10,
        title,
        confidence,
        curb65Score: curbScore,
        curb65Details: `Điểm CURB-65 = ${curbScore}/5`,
        psiScore: aiResult?.data.psi?.score,
        psiClass: aiResult?.data.psi?.psi_class,
        smartCopScore: aiResult?.data.smart_cop?.score,
        qsofaScore: aiResult?.data.qsofa?.score,
        rationale: `Chẩn đoán xác lập dựa trên triệu chứng lâm sàng, các tiêu chí đánh giá nguy cơ và hướng dẫn Bộ Y tế.`,
        sourceId: 'src-by-cap-2020',
      },
    })
  }

  // Promote Differential to Primary
  const handlePromoteDifferentialToPrimary = (diffIcd: string, diffTitle: string, diffProb: number) => {
    const oldPrimary = encounter.diagnosis.primaryDiagnosis
    const newDifferentials = encounter.diagnosis.differentials
      .filter((d) => d.icd10 !== diffIcd)
      .concat([
        {
          icd10: oldPrimary.icd10,
          title: oldPrimary.title,
          probability: oldPrimary.confidence,
          evidencePro: ['Chẩn đoán ban đầu'],
          evidenceContra: ['Bác sĩ điều chỉnh phân tầng sang ' + diffTitle],
          sourceId: oldPrimary.sourceId,
        },
      ])

    updateDiagnosisDraft(encounter.id, {
      primaryDiagnosis: {
        icd10: diffIcd,
        title: diffTitle,
        confidence: diffProb,
        curb65Score: curbScore,
        curb65Details: `Điểm CURB-65 = ${curbScore}/5`,
        psiScore: aiResult?.data.psi?.score,
        psiClass: aiResult?.data.psi?.psi_class,
        smartCopScore: aiResult?.data.smart_cop?.score,
        qsofaScore: aiResult?.data.qsofa?.score,
        rationale: `Bác sĩ chuyên khoa xác lập ${diffTitle} sau khi đối soát bằng chứng lâm sàng và đồ thị tri thức.`,
        sourceId: 'src-by-cap-2020',
      },
      differentials: newDifferentials,
    })
  }

  // Search ICD-10 in Knowledge Graph
  const handleSearchIcd = async (query: string) => {
    setSearchIcdQuery(query)
    if (!query.trim() || query.length < 2) {
      setSearchedConditions([])
      setShowIcdSearchDropdown(false)
      return
    }

    setIsSearchingIcd(true)
    try {
      const res = await clinicalApi.searchKgNodes(query, 'Condition', 20)
      setSearchedConditions(res.nodes || [])
      setShowIcdSearchDropdown(true)
    } catch (e) {
      console.warn('Lỗi tìm kiếm Condition trong KG:', e)
    } finally {
      setIsSearchingIcd(false)
    }
  }

  // Answer Active Clinical Question
  const handleAnswerQuestion = (qText: string, answer: 'YES' | 'NO') => {
    const noteEntry = answer === 'YES' ? `[+] Ghi nhận có: ${qText}` : `[-] Đã loại trừ: ${qText}`
    const updatedNotes = encounter.diagnosis.clinicalNotes
      ? `${encounter.diagnosis.clinicalNotes}\n${noteEntry}`
      : noteEntry
    updateDiagnosisDraft(encounter.id, { clinicalNotes: updatedNotes })
  }

  // 1-Click Add Lab Test to Workup Orders
  const handleAddWorkupOrder = (testName: string, loincCode: string, reason: string) => {
    const existing = encounter.workup.labOrders.map((o) => o.name.toLowerCase())
    if (existing.includes(testName.toLowerCase())) return

    const newOrder: LabOrderItem = {
      id: `LO-${Date.now()}-${Math.floor(Math.random() * 1000)}`,
      code: loincCode || 'LAB-ORD',
      name: testName,
      category: loincCode.startsWith('36') ? 'Huyết học' : 'Sinh hóa',
      urgency: 'stat',
      status: 'ordered',
      suggestedByAi: true,
      rationale: reason,
      orderedAt: new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }),
    }
    submitWorkupLabOrders(encounter.id, [...encounter.workup.labOrders, newOrder])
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
          curb65Details: `Điểm CURB-65 = ${curbScore}/5`,
          psiScore: aiResult?.data.psi?.score,
          psiClass: aiResult?.data.psi?.psi_class,
          smartCopScore: aiResult?.data.smart_cop?.score,
          qsofaScore: aiResult?.data.qsofa?.score,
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
            Xác lập chẩn đoán theo phân loại ICD-10, chấm thang điểm CURB-65 / PSI / SMART-COP / qSOFA và ký số pháp lý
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
                479 Nodes | 508 Edges
              </span>
            </div>
            <p className="text-[12px] text-violet-900/80">
              Đối chiếu 204 bằng chứng Mila DDXPlus, 64 bệnh lý ICD-10 Bộ Y tế, 4 thang điểm phân tầng và cờ đỏ nguy kịch (Must-Not-Miss)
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

      {/* Emergency Red Flag Alert Banner (If Any Detected) */}
      {aiResult?.data?.red_flags && aiResult.data.red_flags.length > 0 && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-4 space-y-2">
          <div className="flex items-center gap-2 text-[13px] font-bold text-red-900">
            <ShieldAlert className="h-5 w-5 text-red-600 animate-pulse" />
            <span>CẢNH BÁO CỜ ĐỎ NGUY KỊCH & BÁO ĐỘNG XÉT NGHIỆM (ISO 15189 PANIC LAB VALUES):</span>
          </div>
          <div className="space-y-1.5 pt-1">
            {aiResult.data.red_flags.map((rf, idx) => (
              <div key={idx} className="flex items-center gap-2 text-[12.5px] font-medium text-red-950 bg-surface/80 rounded-lg p-2.5 border border-red-300">
                <Flame className="h-4 w-4 text-red-600 shrink-0" />
                <span>{rf.message}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* AI Inference Active Questions & 3-Tier LOINC Workup */}
      {aiResult && (
        <div className="space-y-4">
          {/* Active Questions from Knowledge Graph */}
          {aiResult.data.active_questions && aiResult.data.active_questions.length > 0 && (
            <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4 space-y-2">
              <div className="flex items-center justify-between text-[13px] font-bold text-amber-900">
                <div className="flex items-center gap-2">
                  <HelpCircle className="h-4 w-4 text-amber-600" />
                  <span>Câu hỏi Khám bệnh Phân tách Lâm sàng (Active Questioning từ Knowledge Graph):</span>
                </div>
                <span className="text-[11px] font-normal text-amber-800 italic">Bấm Có/Không để ghi nhận ngay vào bệnh án</span>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5 pt-1">
                {aiResult.data.active_questions.map((q, idx) => (
                  <div key={idx} className="rounded-lg border border-amber-500/20 bg-surface p-3 space-y-2 flex flex-col justify-between">
                    <div>
                      <span className="font-mono text-[10px] font-bold text-amber-700">[{q.evidence_code}]</span>
                      <p className="text-[12px] font-medium text-ink leading-snug mt-1">{q.question_vi}</p>
                      <p className="text-[11px] text-ink-2 italic mt-1">{q.rationale}</p>
                    </div>
                    <div className="flex items-center gap-1.5 pt-2 border-t border-line">
                      <button
                        type="button"
                        onClick={() => handleAnswerQuestion(q.question_vi, 'YES')}
                        className="flex-1 inline-flex items-center justify-center gap-1 rounded bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-800 text-[11px] font-bold py-1 border border-emerald-500/20"
                      >
                        <Check className="h-3 w-3" />
                        <span>Có</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => handleAnswerQuestion(q.question_vi, 'NO')}
                        className="flex-1 inline-flex items-center justify-center gap-1 rounded bg-rose-500/10 hover:bg-rose-500/20 text-rose-800 text-[11px] font-bold py-1 border border-rose-500/20"
                      >
                        <span>Không</span>
                      </button>
                    </div>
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
                      <div key={i} className="flex items-center justify-between gap-1 text-[11.5px] font-medium text-ink bg-surface/70 rounded p-1.5 border border-red-200">
                        <div>
                          <span>• {lab.name}</span>
                          <span className="font-mono text-[10px] text-ink-2 block">[{lab.loinc}] {lab.rationale}</span>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleAddWorkupOrder(lab.name, lab.loinc, lab.rationale)}
                          className="shrink-0 p-1 rounded bg-red-600 text-white hover:bg-red-700 text-[10px] font-bold"
                          title="Thêm vào Y lệnh Cận lâm sàng"
                        >
                          <Plus className="h-3 w-3" />
                        </button>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Diagnostic */}
                <div className="rounded-lg border border-blue-500/20 bg-blue-500/5 p-3 space-y-2">
                  <span className="text-[11px] font-bold text-blue-700 uppercase tracking-wide">2. Chẩn đoán & Theo dõi:</span>
                  <div className="space-y-1.5">
                    {aiResult.data.workup_panel.diagnostic.map((lab, i) => (
                      <div key={i} className="flex items-center justify-between gap-1 text-[11.5px] font-medium text-ink bg-surface/70 rounded p-1.5 border border-blue-200">
                        <div>
                          <span>• {lab.name}</span>
                          <span className="font-mono text-[10px] text-ink-2 block">[{lab.loinc}] ({lab.frequency})</span>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleAddWorkupOrder(lab.name, lab.loinc, lab.role)}
                          className="shrink-0 p-1 rounded bg-blue-600 text-white hover:bg-blue-700 text-[10px] font-bold"
                          title="Thêm vào Y lệnh Cận lâm sàng"
                        >
                          <Plus className="h-3 w-3" />
                        </button>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Baseline Safety */}
                <div className="rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-3 space-y-2">
                  <span className="text-[11px] font-bold text-emerald-700 uppercase tracking-wide">3. An toàn Nền:</span>
                  <div className="space-y-1.5">
                    {aiResult.data.workup_panel.baseline_safety.map((lab, i) => (
                      <div key={i} className="flex items-center justify-between gap-1 text-[11.5px] font-medium text-ink bg-surface/70 rounded p-1.5 border border-emerald-200">
                        <div>
                          <span>• {lab.name}</span>
                          <span className="font-mono text-[10px] text-ink-2 block">[{lab.loinc}] {lab.rationale}</span>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleAddWorkupOrder(lab.name, lab.loinc, lab.rationale)}
                          className="shrink-0 p-1 rounded bg-emerald-600 text-white hover:bg-emerald-700 text-[10px] font-bold"
                          title="Thêm vào Y lệnh Cận lâm sàng"
                        >
                          <Plus className="h-3 w-3" />
                        </button>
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

            {/* AI Recommendation Adoption Banner if AI has a high probability suggestion */}
            {aiResult?.data?.primary_diagnosis &&
              aiResult.data.primary_diagnosis.icd10 !== encounter.diagnosis.primaryDiagnosis.icd10 && (
                <div className="rounded-lg border border-violet-500/40 bg-violet-500/10 p-3.5 flex items-center justify-between gap-3">
                  <div className="space-y-0.5">
                    <span className="text-[11px] font-bold text-violet-800 uppercase tracking-wide">
                      💡 Khuyến nghị chẩn đoán từ Knowledge Graph:
                    </span>
                    <p className="text-[13px] font-bold text-violet-950">
                      [{aiResult.data.primary_diagnosis.icd10}] {aiResult.data.primary_diagnosis.title}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      handleAdoptPrimary(
                        aiResult.data.primary_diagnosis!.icd10,
                        aiResult.data.primary_diagnosis!.title,
                        aiResult.data.primary_diagnosis!.probability
                      )
                    }
                    className="inline-flex items-center gap-1.5 rounded-lg bg-violet-700 px-3 py-1.5 text-[12px] font-bold text-white hover:bg-violet-800 transition-colors shadow-2xs shrink-0"
                  >
                    <Check className="h-3.5 w-3.5" />
                    <span>Áp dụng Chẩn đoán này</span>
                  </button>
                </div>
              )}

            <div className="rounded-lg border border-line-strong bg-sunken/40 p-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="rounded bg-ink px-2 py-0.5 font-mono text-[12px] font-bold text-surface">
                    {encounter.diagnosis.primaryDiagnosis.icd10}
                  </span>
                  <span className="text-[15px] font-bold text-ink">
                    {encounter.diagnosis.primaryDiagnosis.title}
                  </span>
                </div>
              </div>

              <p className="mt-3 text-[13px] text-ink leading-relaxed">
                {encounter.diagnosis.primaryDiagnosis.rationale}
              </p>

              {/* Clinical Notes input / display */}
              {encounter.diagnosis.clinicalNotes && (
                <div className="mt-3 pt-3 border-t border-line text-[12px] text-ink-2 bg-surface/50 rounded p-2.5">
                  <span className="font-bold text-ink block mb-1">Ghi chú lâm sàng / Kết quả hỏi bệnh:</span>
                  <pre className="whitespace-pre-wrap font-sans">{encounter.diagnosis.clinicalNotes}</pre>
                </div>
              )}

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

            {/* Manual ICD-10 Search & Selection Section */}
            <div className="rounded-lg border border-line bg-surface p-3 space-y-2">
              <div className="flex items-center justify-between text-[12px]">
                <span className="font-semibold text-ink flex items-center gap-1.5">
                  <Search className="h-3.5 w-3.5 text-ink-2" />
                  <span>Tra cứu hoặc đổi mã ICD-10 khác (64 Bệnh lý Bộ Y tế):</span>
                </span>
                {isSearchingIcd && <span className="text-[11px] text-ink-2 italic">Đang tìm...</span>}
              </div>

              <div className="relative">
                <input
                  type="text"
                  value={searchIcdQuery}
                  onChange={(e) => handleSearchIcd(e.target.value)}
                  placeholder="Gõ mã ICD-10 hoặc tên bệnh (ví dụ: J44, suy tim, sốc, viêm phổi...)"
                  className="w-full rounded-lg border border-line bg-sunken/30 px-3 py-1.5 text-[12.5px] text-ink focus:border-ink focus:outline-hidden"
                />

                {showIcdSearchDropdown && searchedConditions.length > 0 && (
                  <div className="absolute z-10 mt-1 max-h-56 w-full overflow-y-auto rounded-lg border border-line bg-surface shadow-lg">
                    {searchedConditions.map((node) => (
                      <div
                        key={node.id}
                        className="flex items-center justify-between p-2.5 hover:bg-sunken border-b border-line/50 last:border-b-0 cursor-pointer text-[12px]"
                        onClick={() => {
                          handleAdoptPrimary(node.id, node.label)
                          setShowIcdSearchDropdown(false)
                          setSearchIcdQuery('')
                        }}
                      >
                        <div className="space-y-0.5">
                          <div className="flex items-center gap-2">
                            <span className="font-mono font-bold text-ink">{node.id}</span>
                            <span className="font-semibold text-ink">{node.label}</span>
                          </div>
                          <span className="text-[11px] text-ink-2">{(node.attributes?.category as string) || node.type_label_vi || node.node_type}</span>
                        </div>
                        <button
                          type="button"
                          className="rounded bg-ink/10 hover:bg-ink hover:text-white px-2 py-1 text-[11px] font-bold text-ink transition-colors"
                        >
                          Chọn
                        </button>
                      </div>
                    ))}
                  </div>
                )}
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
              {(aiResult?.data?.differential_diagnoses || encounter.diagnosis.differentials).map((diff, idx) => {
                const isPrimary = diff.icd10 === encounter.diagnosis.primaryDiagnosis.icd10
                const isPinned = 'is_pinned_emergency' in diff && Boolean(diff.is_pinned_emergency)
                const matchingScore: number =
                  ('matching_score' in diff && typeof diff.matching_score === 'number'
                    ? diff.matching_score
                    : diff.probability) ?? 0.8

                return (
                  <div key={idx} className={`rounded-lg border p-3.5 space-y-2 ${isPrimary ? 'border-emerald-500/30 bg-emerald-500/5' : 'border-line bg-sunken/30'}`}>
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[11px] font-bold text-ink-2">{diff.icd10}</span>
                        <span className="font-semibold text-[13px] text-ink">{diff.title}</span>
                        {isPinned && (
                          <span className="rounded bg-rose-600 text-white font-mono text-[9px] font-bold px-1.5 py-0.2">
                            MUST-NOT-MISS
                          </span>
                        )}
                        {isPrimary && (
                          <span className="rounded bg-emerald-600 text-white font-mono text-[9px] font-bold px-1.5 py-0.2">
                            HIỆN LÀ CHẨN ĐOÁN CHÍNH
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[11px] text-ink-2">
                          Khớp: {(matchingScore * 100).toFixed(0)}%
                        </span>
                        {!isPrimary && (
                          <button
                            type="button"
                            onClick={() => handlePromoteDifferentialToPrimary(diff.icd10, diff.title, matchingScore)}
                            className="rounded bg-ink/10 hover:bg-ink hover:text-white px-2 py-0.5 text-[11px] font-bold text-ink transition-colors"
                          >
                            Chọn làm chính
                          </button>
                        )}
                      </div>
                    </div>

                    {'evidencePro' in diff && (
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
                    )}

                    {'matched_symptoms' in diff && diff.matched_symptoms && diff.matched_symptoms.length > 0 && (
                      <div className="text-[11px] text-ink-2 pt-1">
                        <span className="font-semibold">Triệu chứng KG khớp: </span>
                        {diff.matched_symptoms.join(', ')}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        </div>

        {/* Right Column (5 cols): Multidimensional Risk Stratification Scores */}
        <div className="lg:col-span-5 space-y-6">
          <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-2">
              <div className="flex items-center gap-2">
                <Calculator className="h-4 w-4 text-ink-2" />
                <h3 className="text-[14px] font-semibold text-ink">Thang điểm Phân tầng Nguy cơ</h3>
              </div>
              <span className="font-mono text-[11px] text-ink-2">Chuẩn Bộ Y tế</span>
            </div>

            {/* Score Switcher Tabs */}
            <div className="flex items-center gap-1 rounded-lg border border-line bg-sunken/40 p-1">
              <button
                type="button"
                onClick={() => setActiveScoreTab('curb65')}
                className={`flex-1 rounded py-1 text-[11px] font-bold transition-colors ${activeScoreTab === 'curb65' ? 'bg-surface text-ink shadow-2xs' : 'text-ink-2 hover:text-ink'}`}
              >
                CURB-65
              </button>
              <button
                type="button"
                onClick={() => setActiveScoreTab('psi')}
                className={`flex-1 rounded py-1 text-[11px] font-bold transition-colors ${activeScoreTab === 'psi' ? 'bg-surface text-ink shadow-2xs' : 'text-ink-2 hover:text-ink'}`}
              >
                PSI (Fine)
              </button>
              <button
                type="button"
                onClick={() => setActiveScoreTab('smart_cop')}
                className={`flex-1 rounded py-1 text-[11px] font-bold transition-colors ${activeScoreTab === 'smart_cop' ? 'bg-surface text-ink shadow-2xs' : 'text-ink-2 hover:text-ink'}`}
              >
                SMART-COP
              </button>
              <button
                type="button"
                onClick={() => setActiveScoreTab('qsofa')}
                className={`flex-1 rounded py-1 text-[11px] font-bold transition-colors ${activeScoreTab === 'qsofa' ? 'bg-surface text-ink shadow-2xs' : 'text-ink-2 hover:text-ink'}`}
              >
                qSOFA
              </button>
            </div>

            {/* TAB 1: CURB-65 */}
            {activeScoreTab === 'curb65' && (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <span className="text-[12px] font-semibold text-ink">CURB-65 (Quyết định 4815/QĐ-BYT)</span>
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
                      <span className="font-semibold text-ink">C - Confusion (Ý thức sa sút / Lú lẫn cấp)</span>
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
                      <p className="text-ink-2 text-[11px]">
                        {hasHighUrea ? 'Tự động phát hiện từ xét nghiệm: Urea > 7 mmol/L' : 'Chỉ số suy giảm chức năng thận/chuyển hóa'}
                      </p>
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
                    <p className="mt-0.5">Viêm phổi nặng. Nguy cơ tử vong cao (17-40%). Cần nhập viện ngay và cân nhắc Khoa Hồi sức tích cực (ICU).</p>
                  ) : curbScore >= 2 ? (
                    <p className="mt-0.5">Mức độ trung bình. Nguy cơ tử vong ~9%. Khuyến cáo điều trị Nội trú tại Khoa Nội. Theo dõi sát sinh hiệu.</p>
                  ) : (
                    <p className="mt-0.5">Mức độ nhẹ. Nguy cơ tử vong &lt; 1.5%. Có thể cân nhắc điều trị ngoại trú nếu không có biến chứng hoặc bệnh nền phối hợp.</p>
                  )}
                </div>
              </div>
            )}

            {/* TAB 2: PSI (Fine Score) */}
            {activeScoreTab === 'psi' && (
              <div className="space-y-3 text-[12px]">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-ink">Thang điểm PSI / Fine Score (20 biến số)</span>
                  <span className="rounded bg-indigo-500/10 border border-indigo-500/20 px-2 py-0.5 font-mono text-[11px] font-bold text-indigo-700">
                    {aiResult?.data.psi ? `Điểm: ${aiResult.data.psi.score} (Class ${aiResult.data.psi.psi_class})` : 'Cần chạy AI'}
                  </span>
                </div>

                {aiResult?.data.psi ? (
                  <div className="space-y-3">
                    <div className="rounded-lg border border-indigo-500/20 bg-indigo-500/5 p-3 space-y-1">
                      <div className="flex items-center justify-between font-bold text-indigo-950">
                        <span>Phân loại: Class {aiResult.data.psi.psi_class}</span>
                        <span>Tử vong 30 ngày: {aiResult.data.psi.mortality_30d}</span>
                      </div>
                      <p className="text-[11.5px] text-indigo-900/80 leading-relaxed mt-1">
                        Khuyến nghị: {aiResult.data.psi.recommendation}
                      </p>
                    </div>

                    {aiResult.data.psi.breakdown && (
                      <div className="space-y-1 pt-1">
                        <span className="text-[11px] font-bold text-ink-2 uppercase">Chi tiết cộng điểm:</span>
                        <div className="space-y-1 max-h-40 overflow-y-auto">
                          {aiResult.data.psi.breakdown.map((b, i) => (
                            <div key={i} className="flex items-center justify-between bg-sunken/40 rounded p-1.5 text-[11.5px]">
                              <span className="text-ink">{b.factor}</span>
                              <span className="font-mono font-bold text-indigo-600">+{b.points}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  <p className="text-ink-2 italic">Bấm "Chạy Phân tầng Chẩn đoán AI" để tính toán 20 biến số lâm sàng, xét nghiệm và X-quang theo thang điểm PSI.</p>
                )}
              </div>
            )}

            {/* TAB 3: SMART-COP */}
            {activeScoreTab === 'smart_cop' && (
              <div className="space-y-3 text-[12px]">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-ink">SMART-COP (Tiên lượng Thở máy / Vận mạch IRVS)</span>
                  <span className="rounded bg-rose-500/10 border border-rose-500/20 px-2 py-0.5 font-mono text-[11px] font-bold text-rose-700">
                    {aiResult?.data.smart_cop ? `Điểm: ${aiResult.data.smart_cop.score} (${aiResult.data.smart_cop.risk_tier})` : 'Cần chạy AI'}
                  </span>
                </div>

                {aiResult?.data.smart_cop ? (
                  <div className="space-y-3">
                    <div className="rounded-lg border border-rose-500/20 bg-rose-500/5 p-3 space-y-1">
                      <div className="flex items-center justify-between font-bold text-rose-950">
                        <span>Mức nguy cơ: {aiResult.data.smart_cop.risk_tier}</span>
                        <span>Nguy cơ IRVS: {aiResult.data.smart_cop.irvs_risk}</span>
                      </div>
                      <p className="text-[11.5px] text-rose-900/80 leading-relaxed mt-1">
                        Xử trí: {aiResult.data.smart_cop.recommendation}
                      </p>
                    </div>

                    {aiResult.data.smart_cop.factors && aiResult.data.smart_cop.factors.length > 0 && (
                      <div className="space-y-1 pt-1">
                        <span className="text-[11px] font-bold text-ink-2 uppercase">Yếu tố nguy cơ ghi nhận:</span>
                        <div className="space-y-1">
                          {aiResult.data.smart_cop.factors.map((f, i) => (
                            <div key={i} className="bg-sunken/40 rounded p-1.5 text-[11.5px] text-rose-900 font-medium">
                              • {f}
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  <p className="text-ink-2 italic">Bấm "Chạy Phân tầng Chẩn đoán AI" để đánh giá nguy cơ suy hô hấp cần thở máy xâm lấn hoặc sốc cần dùng thuốc vận mạch.</p>
                )}
              </div>
            )}

            {/* TAB 4: qSOFA */}
            {activeScoreTab === 'qsofa' && (
              <div className="space-y-3 text-[12px]">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-ink">qSOFA (Sàng lọc Nhiễm khuẩn huyết Sepsis)</span>
                  <span className="rounded bg-amber-500/10 border border-amber-500/20 px-2 py-0.5 font-mono text-[11px] font-bold text-amber-700">
                    {aiResult?.data.qsofa ? `Điểm: ${aiResult.data.qsofa.score} / 3` : 'Cần chạy AI'}
                  </span>
                </div>

                {aiResult?.data.qsofa ? (
                  <div className="space-y-3">
                    <div className={`rounded-lg p-3 space-y-1 border ${aiResult.data.qsofa.is_positive ? 'border-red-500/40 bg-red-500/10 text-red-900' : 'border-emerald-500/30 bg-emerald-500/10 text-emerald-900'}`}>
                      <div className="font-bold">
                        {aiResult.data.qsofa.is_positive ? '⚠️ qSOFA DƯƠNG TÍNH (≥ 2 điểm): Nguy cơ nhiễm khuẩn huyết cao' : 'qSOFA ÂM TÍNH (< 2 điểm): Nguy cơ nhiễm khuẩn huyết thấp'}
                      </div>
                      <p className="text-[11.5px] leading-relaxed mt-1">
                        {aiResult.data.qsofa.recommendation}
                      </p>
                    </div>

                    {aiResult.data.qsofa.factors && aiResult.data.qsofa.factors.length > 0 && (
                      <div className="space-y-1 pt-1">
                        <span className="text-[11px] font-bold text-ink-2 uppercase">Tiêu chí ghi nhận:</span>
                        <div className="space-y-1">
                          {aiResult.data.qsofa.factors.map((f, i) => (
                            <div key={i} className="bg-sunken/40 rounded p-1.5 text-[11.5px] font-medium text-ink">
                              • {f}
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  <p className="text-ink-2 italic">Bấm "Chạy Phân tầng Chẩn đoán AI" để sàng lọc nhanh 3 tiêu chuẩn: Nhịp thở ≥ 22, Huyết áp tâm thu ≤ 100, và Thần kinh Glasgow &lt; 15.</p>
                )}
              </div>
            )}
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
