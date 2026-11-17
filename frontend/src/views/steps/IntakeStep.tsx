import {
  AlertTriangle,
  ArrowRight,
  HeartPulse,
  Plus,
  ShieldCheck,
  Sparkles,
  Stethoscope,
  Trash2,
} from 'lucide-react'
import { useState } from 'react'
import { clinicalApi, type NLPResult } from '../../api/client'
import { useClinicalStore } from '../../store/clinicalStore'
import type { Encounter, Patient, SymptomItem, VitalsMeasurement } from '../../types/clinical'

export function IntakeStep({
  patient: _patient,
  encounter,
  onProceed,
}: {
  patient: Patient
  encounter: Encounter
  onProceed: () => void
}) {
  const { updateIntake, advanceStage } = useClinicalStore()

  // Form local state initialized from encounter
  const [chiefComplaint, setChiefComplaint] = useState(encounter.intake.chiefComplaint)
  const [notes, setNotes] = useState(encounter.intake.notes)
  const [vitals, setVitals] = useState<VitalsMeasurement>(encounter.intake.vitals)
  const [symptoms, setSymptoms] = useState<SymptomItem[]>(encounter.intake.symptoms)

  // Physical exam state
  const [exam, setExam] = useState(encounter.intake.physicalExam)

  // New symptom input
  const [newSymptomLabel, setNewSymptomLabel] = useState('')
  const [newSymptomOnset, setNewSymptomOnset] = useState(2)
  const [newSymptomSeverity, setNewSymptomSeverity] = useState<'mild' | 'moderate' | 'severe'>('moderate')

  // Clinical NLP state
  const [isNlpLoading, setIsNlpLoading] = useState(false)
  const [nlpResult, setNlpResult] = useState<NLPResult | null>(null)
  const [nlpError, setNlpError] = useState<string | null>(null)

  const handleRunNlp = async () => {
    const textToAnalyze = `${chiefComplaint} ${notes}`.trim()
    if (!textToAnalyze) return

    setIsNlpLoading(true)
    setNlpError(null)
    try {
      const res = await clinicalApi.extractNLP(textToAnalyze)
      setNlpResult(res)

      // Tự động bổ sung các triệu chứng dương tính chưa có vào danh sách
      const existingLabels = new Set(symptoms.map((s) => s.label.toLowerCase()))
      const newItems: SymptomItem[] = []

      res.entities.forEach((ent) => {
        if (!ent.is_negated && !existingLabels.has(ent.raw_term.toLowerCase())) {
          existingLabels.add(ent.raw_term.toLowerCase())
          newItems.push({
            id: `sym-nlp-${Date.now()}-${ent.evidence_code}`,
            code: ent.evidence_code,
            label: ent.raw_term,
            onsetDays: ent.duration ? parseInt(ent.duration) || 2 : 2,
            severity: ent.severity === 'dữ dội' ? 'severe' : 'moderate',
          })
        }
      })

      if (newItems.length > 0) {
        setSymptoms((prev) => [...prev, ...newItems])
      }
    } catch (err: unknown) {
      setNlpError(err instanceof Error ? err.message : 'Không thể kết nối đến NLP Backend')
    } finally {
      setIsNlpLoading(false)
    }
  }

  const handleAddSymptom = () => {
    if (!newSymptomLabel.trim()) return
    const newSym: SymptomItem = {
      id: `sym-${Date.now()}`,
      code: 'R09',
      label: newSymptomLabel.trim(),
      onsetDays: Number(newSymptomOnset) || 1,
      severity: newSymptomSeverity,
    }
    const updated = [...symptoms, newSym]
    setSymptoms(updated)
    setNewSymptomLabel('')
  }

  const handleRemoveSymptom = (id: string) => {
    setSymptoms(symptoms.filter((s) => s.id !== id))
  }

  const handleSaveAndProceed = () => {
    updateIntake(encounter.id, {
      chiefComplaint,
      notes,
      vitals,
      symptoms,
      physicalExam: exam,
    })
    advanceStage(encounter.id, 'workup')
    onProceed()
  }

  // Quick vital range validations
  const isHrHigh = vitals.heartRate > 100
  const isTempHigh = vitals.temperature >= 38.0
  const isSpo2Low = vitals.spO2 < 95
  const isRrHigh = vitals.respiratoryRate >= 24

  return (
    <div className="space-y-6">
      {/* Step Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
        <div>
          <h2 className="text-[18px] font-bold text-ink">Giai đoạn 1: Đón tiếp & Khám Lâm sàng Sơ bộ</h2>
          <p className="text-[12px] text-ink-2">
            Ghi nhận lý do khám, phân tích triệu chứng khởi phát, đo lường bộ sinh hiệu và thăm khám cơ quan
          </p>
        </div>

        <button
          type="button"
          onClick={handleSaveAndProceed}
          className="inline-flex items-center gap-2 rounded-lg border border-ink bg-ink px-4 py-2 text-[13px] font-semibold text-surface hover:bg-ink-2 transition-colors shadow-xs"
        >
          <span>Lưu & Sang Chỉ định Cận lâm sàng</span>
          <ArrowRight className="h-4 w-4" />
        </button>
      </div>

      {/* Grid: Symptoms & Chief Complaint (Left) + Vitals & Red Flags (Right) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column (7 cols): Chief Complaint & Symptoms */}
        <div className="lg:col-span-7 space-y-6">
          {/* Chief Complaint */}
          <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-3">
            <label className="block text-[13px] font-semibold text-ink">Lý do khám bệnh chính (Chief Complaint):</label>
            <input
              type="text"
              value={chiefComplaint}
              onChange={(e) => setChiefComplaint(e.target.value)}
              placeholder="VD: Sốt cao, ho có đờm rỉ sắt, khó thở khi gắng sức..."
              className="w-full rounded-md border border-line bg-sunken px-3 py-2 text-[13px] text-ink focus:border-ink focus:bg-surface focus:outline-hidden"
            />

            <label className="block text-[12px] font-medium text-ink-2 pt-1">Bệnh sử chi tiết (HPI):</label>
            <textarea
              rows={3}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Ghi nhận diễn tiến sốt, tính chất ho, thời điểm xuất hiện các triệu chứng..."
              className="w-full rounded-md border border-line bg-sunken px-3 py-2 text-[13px] text-ink focus:border-ink focus:bg-surface focus:outline-hidden"
            />

            {/* Clinical NLP Assistant Button & Badges */}
            <div className="pt-2">
              <button
                type="button"
                onClick={handleRunNlp}
                disabled={isNlpLoading || (!chiefComplaint && !notes)}
                className="inline-flex items-center gap-2 rounded-lg border border-purple-500/30 bg-purple-500/10 px-3 py-1.5 text-[12px] font-semibold text-purple-700 hover:bg-purple-500/20 disabled:opacity-50 transition-colors"
              >
                <Sparkles className="h-3.5 w-3.5" />
                <span>{isNlpLoading ? 'Đang phân tích NLP Y khoa...' : '⚡ Bóc tách Triệu chứng & Phủ định (Medical NegEx)'}</span>
              </button>

              {nlpError && (
                <p className="mt-2 text-[11px] text-red-600 font-medium">{nlpError}</p>
              )}

              {nlpResult && (
                <div className="mt-3 rounded-lg border border-purple-500/20 bg-purple-500/5 p-3 space-y-2">
                  <div className="flex items-center gap-2 text-[12px] font-bold text-purple-800">
                    <Sparkles className="h-4 w-4" />
                    <span>Kết quả bóc tách NLP & Liên kết Knowledge Graph</span>
                  </div>

                  {/* Positive Symptoms */}
                  <div>
                    <span className="text-[11px] font-semibold text-ink-2">Triệu chứng Dương tính:</span>
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      {nlpResult.entities
                        .filter((e) => !e.is_negated)
                        .map((e, idx) => (
                          <span
                            key={idx}
                            className="inline-flex items-center gap-1 rounded bg-purple-500/10 border border-purple-500/30 px-2 py-0.5 text-[11px] font-medium text-purple-900"
                          >
                            <span>{e.raw_term}</span>
                            <span className="font-mono text-[9px] text-purple-600">[{e.evidence_code}]</span>
                          </span>
                        ))}
                    </div>
                  </div>

                  {/* Negated Symptoms (Medical NegEx) */}
                  {nlpResult.negated_symptoms.length > 0 && (
                    <div className="pt-1 border-t border-purple-500/10">
                      <div className="flex items-center gap-1.5 text-[11px] font-semibold text-emerald-800">
                        <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" />
                        <span>Phủ định An toàn (Medical NegEx - Loại trừ khỏi Chẩn đoán):</span>
                      </div>
                      <div className="mt-1 flex flex-wrap gap-1.5">
                        {nlpResult.entities
                          .filter((e) => e.is_negated)
                          .map((e, idx) => (
                            <span
                              key={idx}
                              className="inline-flex items-center gap-1 rounded bg-emerald-500/10 border border-emerald-500/30 px-2 py-0.5 text-[11px] font-medium text-emerald-800"
                            >
                              <span>Không {e.raw_term}</span>
                              <span className="font-mono text-[9px] text-emerald-600">[{e.evidence_code}]</span>
                            </span>
                          ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>

          {/* Structured Symptoms Checklist */}
          <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-2">
              <h3 className="text-[14px] font-semibold text-ink">Danh mục Triệu chứng cơ năng</h3>
              <span className="text-[11px] font-mono text-ink-2">{symptoms.length} triệu chứng ghi nhận</span>
            </div>

            {/* List */}
            <div className="space-y-2">
              {symptoms.map((s) => (
                <div
                  key={s.id}
                  className="flex items-center justify-between rounded-lg border border-line bg-sunken/60 px-3.5 py-2 text-[13px]"
                >
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-ink">{s.label}</span>
                    <span className="rounded bg-line px-1.5 py-0.2 font-mono text-[11px] text-ink-2">
                      Khởi phát {s.onsetDays} ngày
                    </span>
                    <span
                      className={`rounded px-1.5 py-0.2 text-[10px] font-semibold uppercase ${
                        s.severity === 'severe'
                          ? 'bg-red-500/10 text-red-700'
                          : s.severity === 'moderate'
                          ? 'bg-amber-500/10 text-amber-700'
                          : 'bg-blue-500/10 text-blue-700'
                      }`}
                    >
                      Mức độ: {s.severity === 'severe' ? 'Nặng' : s.severity === 'moderate' ? 'Vừa' : 'Nhẹ'}
                    </span>
                  </div>

                  <button
                    type="button"
                    onClick={() => handleRemoveSymptom(s.id)}
                    className="text-ink-2 hover:text-red-600 p-1 rounded"
                    title="Xóa triệu chứng"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>

            {/* Add New Symptom Input Row */}
            <div className="pt-2 border-t border-line flex flex-wrap items-center gap-2">
              <input
                type="text"
                value={newSymptomLabel}
                onChange={(e) => setNewSymptomLabel(e.target.value)}
                placeholder="Thêm triệu chứng (VD: Đau ngực, rét run)..."
                className="flex-1 min-w-[200px] rounded-md border border-line bg-surface px-3 py-1.5 text-[12px] text-ink focus:border-ink focus:outline-hidden"
              />
              <div className="flex items-center gap-1 text-[12px] text-ink-2">
                <span>Khởi phát:</span>
                <input
                  type="number"
                  value={newSymptomOnset}
                  onChange={(e) => setNewSymptomOnset(Number(e.target.value))}
                  className="w-14 rounded-md border border-line bg-surface px-2 py-1 text-[12px] font-mono text-ink"
                />
                <span>ngày</span>
              </div>
              <select
                value={newSymptomSeverity}
                onChange={(e) => setNewSymptomSeverity(e.target.value as any)}
                className="rounded-md border border-line bg-surface px-2 py-1 text-[12px] text-ink"
              >
                <option value="mild">Nhẹ</option>
                <option value="moderate">Vừa</option>
                <option value="severe">Nặng</option>
              </select>
              <button
                type="button"
                onClick={handleAddSymptom}
                className="inline-flex items-center gap-1 rounded-md border border-line bg-surface px-3 py-1 text-[12px] font-semibold text-ink hover:bg-sunken"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>Thêm</span>
              </button>
            </div>
          </div>
        </div>

        {/* Right Column (5 cols): Vitals & Physical Examination */}
        <div className="lg:col-span-5 space-y-6">
          {/* Vitals Form with Out-of-Range Highlights */}
          <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-2">
              <div className="flex items-center gap-2">
                <HeartPulse className="h-4 w-4 text-red-500" />
                <h3 className="text-[14px] font-semibold text-ink">Bảng Sinh hiệu (Vitals)</h3>
              </div>
              <span className="font-mono text-[11px] text-ink-2">Chuẩn Quốc tế</span>
            </div>

            <div className="grid grid-cols-2 gap-3 text-[13px]">
              <div>
                <label className="block text-[11px] font-medium text-ink-2">Huyết áp Tâm thu (mmHg):</label>
                <input
                  type="number"
                  value={vitals.bloodPressureSystolic}
                  onChange={(e) => setVitals({ ...vitals, bloodPressureSystolic: Number(e.target.value) })}
                  className="mt-1 w-full rounded-md border border-line bg-sunken px-2.5 py-1.5 font-mono text-ink"
                />
              </div>

              <div>
                <label className="block text-[11px] font-medium text-ink-2">Huyết áp Tâm trương (mmHg):</label>
                <input
                  type="number"
                  value={vitals.bloodPressureDiastolic}
                  onChange={(e) => setVitals({ ...vitals, bloodPressureDiastolic: Number(e.target.value) })}
                  className="mt-1 w-full rounded-md border border-line bg-sunken px-2.5 py-1.5 font-mono text-ink"
                />
              </div>

              <div>
                <label className="block text-[11px] font-medium text-ink-2">
                  Nhịp tim (ck/phút): {isHrHigh && <span className="text-red-600 font-bold">⚠ Nhanh</span>}
                </label>
                <input
                  type="number"
                  value={vitals.heartRate}
                  onChange={(e) => setVitals({ ...vitals, heartRate: Number(e.target.value) })}
                  className={`mt-1 w-full rounded-md border px-2.5 py-1.5 font-mono text-ink ${
                    isHrHigh ? 'border-red-400 bg-red-50/50' : 'border-line bg-sunken'
                  }`}
                />
              </div>

              <div>
                <label className="block text-[11px] font-medium text-ink-2">
                  Nhiệt độ (°C): {isTempHigh && <span className="text-red-600 font-bold">⚠ Sốt cao</span>}
                </label>
                <input
                  type="number"
                  step="0.1"
                  value={vitals.temperature}
                  onChange={(e) => setVitals({ ...vitals, temperature: Number(e.target.value) })}
                  className={`mt-1 w-full rounded-md border px-2.5 py-1.5 font-mono text-ink ${
                    isTempHigh ? 'border-red-400 bg-red-50/50' : 'border-line bg-sunken'
                  }`}
                />
              </div>

              <div>
                <label className="block text-[11px] font-medium text-ink-2">
                  Nhịp thở (lần/phút): {isRrHigh && <span className="text-amber-600 font-bold">⚠ Nhanh</span>}
                </label>
                <input
                  type="number"
                  value={vitals.respiratoryRate}
                  onChange={(e) => setVitals({ ...vitals, respiratoryRate: Number(e.target.value) })}
                  className={`mt-1 w-full rounded-md border px-2.5 py-1.5 font-mono text-ink ${
                    isRrHigh ? 'border-amber-400 bg-amber-50/50' : 'border-line bg-sunken'
                  }`}
                />
              </div>

              <div>
                <label className="block text-[11px] font-medium text-ink-2">
                  SpO₂ (%): {isSpo2Low && <span className="text-red-600 font-bold">⚠ Giảm oxy máu</span>}
                </label>
                <input
                  type="number"
                  value={vitals.spO2}
                  onChange={(e) => setVitals({ ...vitals, spO2: Number(e.target.value) })}
                  className={`mt-1 w-full rounded-md border px-2.5 py-1.5 font-mono text-ink ${
                    isSpo2Low ? 'border-red-400 bg-red-50/50 font-bold text-red-700' : 'border-line bg-sunken'
                  }`}
                />
              </div>
            </div>

            {/* Red Flag Warning Alert */}
            {(isSpo2Low || isTempHigh || isHrHigh) && (
              <div className="flex items-start gap-2 rounded-lg border border-red-500/30 bg-red-500/10 p-2.5 text-[12px] text-red-800">
                <AlertTriangle className="h-4 w-4 shrink-0 text-red-600 mt-0.5" />
                <div>
                  <span className="font-semibold">Cảnh báo Sinh hiệu Bất thường: </span>
                  {isSpo2Low && 'SpO₂ < 95% có biểu hiện suy hô hấp. '}
                  {isTempHigh && 'Sốt cao cần kiểm tra nguồn nhiễm khuẩn hô hấp/toàn thân. '}
                  {isHrHigh && 'Nhịp tim nhanh trên nền Rung nhĩ cần theo dõi đáp ứng tần số thất.'}
                </div>
              </div>
            )}
          </div>

          {/* Physical Exam Notes */}
          <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-3">
            <div className="flex items-center gap-2 border-b border-line pb-2">
              <Stethoscope className="h-4 w-4 text-ink-2" />
              <h3 className="text-[14px] font-semibold text-ink">Thăm khám Cơ quan Lâm sàng</h3>
            </div>

            <div className="space-y-3 text-[12px]">
              <div>
                <label className="block font-medium text-ink">Hô hấp (Phổi):</label>
                <textarea
                  rows={2}
                  value={exam.respiratory}
                  onChange={(e) => setExam({ ...exam, respiratory: e.target.value })}
                  placeholder="Ran nổ, gõ đục, rì rào phế nang..."
                  className="mt-1 w-full rounded-md border border-line bg-sunken px-2.5 py-1.5 text-[12px] text-ink focus:border-ink focus:bg-surface focus:outline-hidden"
                />
              </div>

              <div>
                <label className="block font-medium text-ink">Tim mạch:</label>
                <textarea
                  rows={2}
                  value={exam.cardiovascular}
                  onChange={(e) => setExam({ ...exam, cardiovascular: e.target.value })}
                  placeholder="Nhịp tim, tiếng tim T1 T2, tiếng thổi..."
                  className="mt-1 w-full rounded-md border border-line bg-sunken px-2.5 py-1.5 text-[12px] text-ink focus:border-ink focus:bg-surface focus:outline-hidden"
                />
              </div>

              <div>
                <label className="block font-medium text-ink">Toàn trạng & Khác:</label>
                <textarea
                  rows={2}
                  value={exam.general}
                  onChange={(e) => setExam({ ...exam, general: e.target.value })}
                  placeholder="Tri giác, niêm mạc, phù..."
                  className="mt-1 w-full rounded-md border border-line bg-sunken px-2.5 py-1.5 text-[12px] text-ink focus:border-ink focus:bg-surface focus:outline-hidden"
                />
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
