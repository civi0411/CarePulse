import {
  Activity,
  AlertOctagon,
  Check,
  CheckCircle2,
  ChevronRight,
  ClipboardCheck,
  FileCheck,
  FlaskConical,
  Pencil,
  PlusCircle,
  RotateCcw,
  Sparkles,
  Stethoscope,
  Trash2,
  Zap,
} from 'lucide-react'
import { useState, type Dispatch } from 'react'
import { EvidenceChip } from '../components/EvidenceChip'
import { StatusLabel, type StatusKind } from '../components/StatusLabel'
import {
  confirmedCount,
  isFinal,
  type LineState,
  type ReviewAction,
  type ReviewState,
} from '../lib/review'
import { orderLines } from '../mock/orders'
import type { OrderLine, Severity } from '../types'
import { ClinicalChatPane } from './ClinicalChatPane'
import { PatientPanel } from './PatientPanel'

const sevKind: Record<Severity, StatusKind> = { danger: 'danger', watch: 'watch', info: 'info' }

const btn =
  'inline-flex items-center gap-1.5 rounded border border-line-strong bg-surface px-2.5 py-1 text-[13px] font-medium text-ink hover:border-ink disabled:opacity-50'

export interface NurseRequest {
  id: string
  title: string
  detail: string
  time: string
  status: 'pending' | 'approved' | 'rejected'
  doctorNote?: string
}

interface DoctorWorkstationProps {
  visitId: string
  pid: string
  state: ReviewState
  dispatch: Dispatch<ReviewAction>
  gate3Approved: boolean
  onApproveGate3: () => void
  gate6Approved: boolean
  onApproveGate6: () => void
  gate5Approved: boolean
  onApproveGate5: () => void
  nurseRequests: NurseRequest[]
  onApproveNurseRequest: (id: string) => void
  onRejectNurseRequest: (id: string) => void
  onOpenVisit: (id: string) => void
  onSwitchToNurse: () => void
}

export function DoctorWorkstation({
  visitId,
  pid,
  state,
  dispatch,
  gate3Approved,
  onApproveGate3,
  gate6Approved,
  onApproveGate6,
  gate5Approved,
  onApproveGate5,
  nurseRequests,
  onApproveNurseRequest,
  onRejectNurseRequest,
  onOpenVisit,
  onSwitchToNurse,
}: DoctorWorkstationProps) {
  const [activeTab, setActiveTab] = useState<'admission' | 'cpoe' | 'requests' | 'evolution'>('admission')
  const [showLevofloxacinSim, setShowLevofloxacinSim] = useState(false)
  const [editingLineId, setEditingLineId] = useState<string | null>(null)
  const [editDraft, setEditDraft] = useState('')
  const [editReason, setEditReason] = useState('')
  const [isChatOpen, setIsChatOpen] = useState(true)

  // Intake & Diagnostic Progression Sub-flow
  const [intakeStage, setIntakeStage] = useState<'exam' | 'lab_ordered' | 'lab_ready'>('lab_ready')
  const [symptomsInput, setSymptomsInput] = useState(
    'Sốt cao 38.6°C rét run, ho nhiều khạc đờm vàng đặc 3 ngày, khó thở khi vận động, SpO₂ 92% khí phòng.'
  )
  const [heartExam, setHeartExam] = useState('Loạn nhịp hoàn toàn (rung nhĩ nền), T1 T2 nghe rõ, không âm thổi bệnh lý.')
  const [lungExam, setLungExam] = useState('Thông khí giảm nhẹ đáy phổi phải, nghe ran nổ rải rác thì hít vào.')

  const pendingRequestsCount = nurseRequests.filter((r) => r.status === 'pending').length
  const totalLines = orderLines.length
  const docConfirmedCount = confirmedCount(state, 'doctor')
  const nurseConfirmedCount = confirmedCount(state, 'nurse')
  const final = isFinal(state)

  const startEdit = (line: OrderLine, lineState: LineState) => {
    setEditingLineId(line.id)
    setEditDraft(lineState.detail)
    setEditReason('')
  }

  const saveEdit = (lineId: string) => {
    if (!editDraft.trim()) return
    dispatch({ type: 'edit', lineId, detail: editDraft.trim(), reason: editReason.trim() })
    setEditingLineId(null)
  }

  const handleResetToIntake = () => {
    setIntakeStage('exam')
    setActiveTab('admission')
  }

  const handleLoadFullSample = () => {
    setIntakeStage('lab_ready')
    setActiveTab('admission')
  }

  return (
    <div className="flex gap-4 items-start">
      {/* 1. Left Sticky Panel: Patient EMR Summary (260px) */}
      <div className="w-[260px] shrink-0 sticky top-14 self-start hidden xl:block">
        <PatientPanel visitId={visitId} pid={pid} onOpenVisit={onOpenVisit} />
      </div>

      {/* 2. Main Workstation Center Workspace (Flexible) */}
      <div className="min-w-0 flex-1 space-y-3">
        {/* Navigation Bar */}
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line bg-surface p-1.5">
          <div className="flex flex-wrap items-center gap-1">
            <button
              type="button"
              onClick={() => setActiveTab('admission')}
              className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-[13px] font-semibold transition-colors ${
                activeTab === 'admission' ? 'bg-ink text-surface' : 'text-ink-2 hover:bg-sunken'
              }`}
            >
              <span>1. Khám, Cận Lâm Sàng &amp; Chẩn Đoán</span>
              {gate3Approved && <CheckCircle2 size={13} className="text-ok" />}
            </button>

            <button
              type="button"
              onClick={() => setActiveTab('cpoe')}
              className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-[13px] font-semibold transition-colors ${
                activeTab === 'cpoe' ? 'bg-ink text-surface' : 'text-ink-2 hover:bg-sunken'
              }`}
            >
              <span>2. Kê Đơn CPOE &amp; Phanh An Toàn</span>
              <span className="font-mono text-xs opacity-75">({docConfirmedCount}/{totalLines})</span>
            </button>

            <button
              type="button"
              onClick={() => setActiveTab('requests')}
              className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-[13px] font-semibold transition-colors ${
                activeTab === 'requests' ? 'bg-ink text-surface' : 'text-ink-2 hover:bg-sunken'
              }`}
            >
              <span>3. Đề Xuất từ Điều Dưỡng</span>
              {pendingRequestsCount > 0 && (
                <span className="rounded-full bg-danger px-1.5 py-0.2 font-mono text-[10px] text-surface font-bold">
                  {pendingRequestsCount}
                </span>
              )}
            </button>

            <button
              type="button"
              onClick={() => setActiveTab('evolution')}
              className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-[13px] font-semibold transition-colors ${
                activeTab === 'evolution' ? 'bg-ink text-surface' : 'text-ink-2 hover:bg-sunken'
              }`}
            >
              <span>4. Đi Buồng N3 &amp; Ra Viện</span>
              {gate5Approved && <CheckCircle2 size={13} className="text-ok" />}
            </button>
          </div>

          {/* Action Bar: Toggle Chat Pane & Demo Fast Controls */}
          <div className="flex items-center gap-1.5">
            {intakeStage !== 'exam' && (
              <button
                type="button"
                onClick={handleResetToIntake}
                className="inline-flex items-center gap-1 rounded border border-line px-2 py-1 text-[11px] text-ink-3 hover:text-ink hover:border-ink"
                title="Mô phỏng lại từ lúc bệnh nhân mới vào khám"
              >
                <RotateCcw size={12} /> Khám từ đầu
              </button>
            )}

            <button
              type="button"
              onClick={() => setIsChatOpen(!isChatOpen)}
              className={`inline-flex items-center gap-1.5 rounded px-2.5 py-1 text-[12px] font-medium border ${
                isChatOpen ? 'border-ink bg-sunken text-ink' : 'border-line text-ink-2 hover:border-ink'
              }`}
            >
              <Sparkles size={13} />
              <span>{isChatOpen ? 'Thu gọn AI Co-Pilot' : 'Mở AI Co-Pilot'}</span>
            </button>
          </div>
        </div>

        {/* TAB 1: INTAKE, DIAGNOSTIC WORKUP & CURB-65 DIAGNOSIS */}
        {activeTab === 'admission' && (
          <div className="space-y-3 fade-in">
            {/* SUB-STEP 1: INITIAL CLINICAL EXAMINATION (BỆNH NHÂN MỚI VÀO KHÁM) */}
            <div className="rounded-lg border border-line bg-surface p-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-2 mb-2.5">
                <div className="flex items-center gap-2">
                  <Stethoscope size={16} className="text-ink" />
                  <span className="text-[13px] font-bold text-ink uppercase tracking-wider">
                    BƯỚC 1: TIẾP NHẬN BỆNH NHÂN &amp; KHÁM LÂM SÀNG BAN ĐẦU
                  </span>
                </div>
                {intakeStage === 'exam' ? (
                  <button
                    type="button"
                    onClick={handleLoadFullSample}
                    className="inline-flex items-center gap-1 text-[11px] font-medium text-ink underline"
                  >
                    <Zap size={12} /> Nạp kết quả xét nghiệm mẫu
                  </button>
                ) : (
                  <StatusLabel kind="confirmed" label="Đã hoàn tất khám ban đầu" />
                )}
              </div>

              {/* Patient Basic Context Bar */}
              <div className="flex flex-wrap items-center gap-3 p-2 rounded bg-sunken text-[12px] text-ink">
                <span>BN: <strong>Nguyễn Văn An</strong> (Nam, 67 tuổi · 62 kg)</span>
                <span>·</span>
                <span>Lý do vào viện: <strong>Sốt, ho đờm vàng, khó thở</strong></span>
                <span>·</span>
                <span>Tiền sử: <strong>Rung nhĩ (Warfarin 3mg, INR 2.4) · Dị ứng Penicillin · eGFR 48</strong></span>
              </div>

              {/* Physical Examination Details */}
              <div className="mt-3 grid sm:grid-cols-2 gap-3 text-[13px]">
                <div>
                  <label className="block text-xs font-semibold text-ink-3 mb-1">
                    Bệnh sử &amp; Triệu chứng cơ năng
                  </label>
                  <textarea
                    rows={2}
                    value={symptomsInput}
                    onChange={(e) => setSymptomsInput(e.target.value)}
                    className="w-full rounded border border-line bg-surface p-2 text-xs text-ink"
                  />
                </div>

                <div className="space-y-1.5">
                  <div>
                    <label className="block text-xs font-semibold text-ink-3 mb-0.5">
                      Khám tim mạch (Nghe tim &amp; Mạch)
                    </label>
                    <input
                      type="text"
                      value={heartExam}
                      onChange={(e) => setHeartExam(e.target.value)}
                      className="w-full rounded border border-line bg-surface px-2 py-1 text-xs text-ink"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-ink-3 mb-0.5">
                      Khám hô hấp (Nghe phổi &amp; Nhịp thở)
                    </label>
                    <input
                      type="text"
                      value={lungExam}
                      onChange={(e) => setLungExam(e.target.value)}
                      className="w-full rounded border border-line bg-surface px-2 py-1 text-xs text-ink"
                    />
                  </div>
                </div>
              </div>

              {/* Action Button: AI Suggests Diagnostics */}
              {intakeStage === 'exam' && (
                <div className="mt-3 pt-2.5 border-t border-line flex items-center justify-between">
                  <span className="text-[12px] text-ink-3">
                    Bác sĩ khám sơ bộ xong, yêu cầu AI phân tích triệu chứng để đề xuất chỉ định cận lâm sàng phù hợp.
                  </span>
                  <button
                    type="button"
                    onClick={() => setIntakeStage('lab_ordered')}
                    className="inline-flex items-center gap-1.5 rounded bg-ink px-3 py-1.5 text-xs font-semibold text-surface hover:bg-ink-2"
                  >
                    <Sparkles size={14} /> AI Co-Pilot: Đề xuất Chỉ Định Cận Lâm Sàng →
                  </button>
                </div>
              )}
            </div>

            {/* SUB-STEP 2: DIAGNOSTIC LAB ORDERS & RESULTS WORKUP */}
            {intakeStage !== 'exam' && (
              <div className="rounded-lg border border-line bg-surface p-3.5 space-y-3 fade-in">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-2">
                  <div className="flex items-center gap-2">
                    <FlaskConical size={16} className="text-ink" />
                    <span className="text-[13px] font-bold text-ink uppercase tracking-wider">
                      BƯỚC 2: CHỈ ĐỊNH CẬN LÂM SÀNG &amp; KẾT QUẢ XÉT NGHIỆM TRẢ VỀ
                    </span>
                  </div>
                  <StatusLabel
                    kind={intakeStage === 'lab_ready' ? 'confirmed' : 'pending'}
                    label={intakeStage === 'lab_ready' ? 'Kết quả Lab đã sẵn sàng' : 'Chờ gửi mẫu xét nghiệm'}
                  />
                </div>

                {/* 5 Diagnostic Tests List */}
                <div className="grid sm:grid-cols-5 gap-2 text-[12px]">
                  <div className="rounded border border-line bg-sunken/40 p-2">
                    <strong className="text-ink block">1. CBC (Công thức máu)</strong>
                    <span className="text-ink-3 text-[11px]">Đánh giá nhiễm trùng</span>
                    {intakeStage === 'lab_ready' && (
                      <p className="mt-1 font-bold text-danger">WBC: 14.2 ×10⁹/L ↑</p>
                    )}
                  </div>
                  <div className="rounded border border-line bg-sunken/40 p-2">
                    <strong className="text-ink block">2. Định lượng CRP</strong>
                    <span className="text-ink-3 text-[11px]">Đo phản ứng viêm cấp</span>
                    {intakeStage === 'lab_ready' && (
                      <p className="mt-1 font-bold text-danger">CRP: 86.0 mg/L ↑</p>
                    )}
                  </div>
                  <div className="rounded border border-line bg-sunken/40 p-2">
                    <strong className="text-ink block">3. Sinh hóa Thận (Urea/Cr)</strong>
                    <span className="text-ink-3 text-[11px]">Đánh giá eGFR &amp; CURB</span>
                    {intakeStage === 'lab_ready' && (
                      <p className="mt-1 font-bold text-danger">Urea 8.1 · eGFR 48 ↓</p>
                    )}
                  </div>
                  <div className="rounded border border-line bg-sunken/40 p-2">
                    <strong className="text-ink block">4. Đông máu (PT/INR)</strong>
                    <span className="text-ink-3 text-[11px]">Theo dõi do dùng Warfarin</span>
                    {intakeStage === 'lab_ready' && (
                      <p className="mt-1 font-bold text-ok">INR: 2.4 (Mục tiêu)</p>
                    )}
                  </div>
                  <div className="rounded border border-line bg-sunken/40 p-2">
                    <strong className="text-ink block">5. X-Quang Ngực Thẳng</strong>
                    <span className="text-ink-3 text-[11px]">Khảo sát nhu mô phổi</span>
                    {intakeStage === 'lab_ready' && (
                      <p className="mt-1 font-bold text-ink">Đông đặc đáy phổi (P)</p>
                    )}
                  </div>
                </div>

                {intakeStage === 'lab_ordered' ? (
                  <div className="flex items-center justify-between pt-2 border-t border-line">
                    <span className="text-[12px] text-ink-3">
                      Đã phát lệnh xét nghiệm sang LIS/Khoa Xét nghiệm. Bấm để giả lập nhận kết quả trả về.
                    </span>
                    <button
                      type="button"
                      onClick={() => setIntakeStage('lab_ready')}
                      className="inline-flex items-center gap-1.5 rounded bg-ink px-3 py-1.5 text-xs font-semibold text-surface hover:bg-ink-2"
                    >
                      <FlaskConical size={14} /> Nhận kết quả xét nghiệm trả về (Lab Ready) →
                    </button>
                  </div>
                ) : (
                  <div className="rounded bg-ok-bg/30 border border-ok/40 p-2 text-[12px] text-ink flex items-center justify-between">
                    <span>
                      ✓ Kết quả cận lâm sàng đã trả về đầy đủ. AI đã liên kết tự động dữ liệu vào thang điểm tiên lượng.
                    </span>
                    <EvidenceChip id="S-OH-LAB" />
                  </div>
                )}
              </div>
            )}

            {/* SUB-STEP 3: AI DIAGNOSIS INTEGRATION & CURB-65 (GATE 3) */}
            {intakeStage === 'lab_ready' && (
              <div className="space-y-3 fade-in">
                <div className="grid sm:grid-cols-2 gap-3">
                  {/* CURB-65 Score Card */}
                  <div className="rounded-lg border border-line bg-surface p-3.5 flex flex-col justify-between">
                    <div>
                      <div className="flex items-center justify-between border-b border-line pb-2 mb-2">
                        <div className="flex items-center gap-1.5">
                          <Activity size={15} className="text-ink" />
                          <h3 className="text-[13px] font-bold text-ink">Thang Điểm Tiên Lượng CURB-65</h3>
                        </div>
                        <span className="tnum rounded bg-ink px-2 py-0.5 text-xs font-bold text-surface">
                          2 / 5 Điểm
                        </span>
                      </div>
                      <ul className="space-y-1.5 text-[12px] text-ink">
                        <li className="flex justify-between py-1 border-b border-line/40">
                          <span>C (Ý thức): Tỉnh táo (Glasgow 15)</span>
                          <strong className="font-mono text-ink-3">0</strong>
                        </li>
                        <li className="flex justify-between py-1 border-b border-line/40 bg-sunken/40 px-1">
                          <span>U (Urea máu &gt; 7.0): <strong>8.1 mmol/L</strong></span>
                          <strong className="font-mono text-danger">+1</strong>
                        </li>
                        <li className="flex justify-between py-1 border-b border-line/40">
                          <span>R (Nhịp thở &ge; 30): 24 l/p</span>
                          <strong className="font-mono text-ink-3">0</strong>
                        </li>
                        <li className="flex justify-between py-1 border-b border-line/40">
                          <span>B (Huyết áp &lt; 90/60): 125/75 mmHg</span>
                          <strong className="font-mono text-ink-3">0</strong>
                        </li>
                        <li className="flex justify-between py-1 bg-sunken/40 px-1">
                          <span>65 (Tuổi &ge; 65): <strong>67 tuổi</strong></span>
                          <strong className="font-mono text-danger">+1</strong>
                        </li>
                      </ul>
                    </div>

                    <div className="mt-2.5 pt-2 border-t border-line text-[11px] text-ink-2">
                      Nguy cơ tử vong 30 ngày: <strong>9.2%</strong>. Khuyến cáo điều trị nội trú tại Khoa Nội tổng hợp.
                    </div>
                  </div>

                  {/* Differential Diagnosis Ranking & GATE 3 */}
                  <div className="rounded-lg border border-line bg-surface p-3.5 flex flex-col justify-between">
                    <div>
                      <div className="flex items-center justify-between border-b border-line pb-2 mb-2">
                        <h3 className="text-[13px] font-bold text-ink">Chẩn Đoán Xác Định (GATE_3)</h3>
                        <StatusLabel
                          kind={gate3Approved ? 'confirmed' : 'pending'}
                          label={gate3Approved ? 'GATE 3 Đã chốt' : 'Chờ bác sĩ chốt'}
                        />
                      </div>

                      <div className={`rounded border p-2.5 ${gate3Approved ? 'border-ok bg-ok-bg/30' : 'border-line-strong bg-sunken/40'}`}>
                        <div className="flex items-center justify-between">
                          <span className="text-[10px] font-bold font-mono text-ink bg-surface border border-line px-1.5 py-0.2 rounded">
                            ƯU TIÊN 1
                          </span>
                          <span className="tnum font-bold text-xs text-ink">78% xác suất</span>
                        </div>
                        <p className="mt-1 text-[13px] font-bold text-ink">
                          J18.9 — Viêm phổi mắc phải cộng đồng (CAP)
                        </p>
                        <p className="text-[11px] text-ink-2 mt-0.5">
                          Mức độ trung bình · CURB-65 = 2 · Phổi đông đặc thùy dưới phải
                        </p>
                      </div>

                      <div className="mt-2 space-y-1 text-[11px] text-ink-3">
                        <div className="flex justify-between">
                          <span>2. J44.1 Đợt cấp BPTNMT (AE-COPD)</span>
                          <span>14%</span>
                        </div>
                        <div className="flex justify-between">
                          <span>3. A15.0 Lao phổi thâm nhiễm</span>
                          <span>8%</span>
                        </div>
                      </div>
                    </div>

                    {/* GATE 3 Action Button */}
                    <div className="mt-3 pt-2.5 border-t border-line">
                      {!gate3Approved ? (
                        <button
                          type="button"
                          onClick={onApproveGate3}
                          className="w-full inline-flex items-center justify-center gap-1.5 rounded bg-ink px-3 py-2 text-xs font-semibold text-surface hover:bg-ink-2"
                        >
                          <Check size={14} /> Bác sĩ chốt chẩn đoán J18.9 (GATE 3)
                        </button>
                      ) : (
                        <button
                          type="button"
                          onClick={() => setActiveTab('cpoe')}
                          className="w-full inline-flex items-center justify-center gap-1.5 rounded bg-ink px-3 py-2 text-xs font-semibold text-surface hover:bg-ink-2"
                        >
                          Chuyển sang ra Y Lệnh CPOE (Bước 2) <ChevronRight size={14} />
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB 2: CPOE ORDERS & SAFETY SHIELD (STRUCTURED & VISUAL) */}
        {activeTab === 'cpoe' && (
          <div className="space-y-3 fade-in">
            {/* Top Bar with GATE 4 Counter & Simulator */}
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line bg-surface p-3">
              <div className="flex items-center gap-3 text-[13px]">
                <span className="font-semibold text-ink">Trạng thái Y lệnh (GATE 4):</span>
                <span>
                  Bác sĩ: <strong className="tnum font-bold text-ink">{docConfirmedCount}/{totalLines}</strong>
                </span>
                <span>·</span>
                <span>
                  Điều dưỡng: <strong className="tnum font-bold text-ink">{nurseConfirmedCount}/{totalLines}</strong>
                </span>
                <StatusLabel
                  kind={final ? 'confirmed' : 'pending'}
                  label={final ? 'Đã chính thức' : 'Chờ đủ duyệt 2 bên'}
                />
              </div>

              <div className="flex items-center gap-2">
                {!showLevofloxacinSim ? (
                  <button
                    type="button"
                    onClick={() => setShowLevofloxacinSim(true)}
                    className="inline-flex items-center gap-1 rounded border border-line-strong bg-sunken px-2.5 py-1 text-[12px] font-medium text-ink hover:border-ink hover:bg-surface"
                  >
                    <PlusCircle size={13} />
                    + Thử kê Levofloxacin 500mg IV (Test phanh an toàn)
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => setShowLevofloxacinSim(false)}
                    className="inline-flex items-center gap-1 rounded border border-danger bg-surface px-2.5 py-1 text-[12px] font-medium text-danger hover:bg-danger-bg/20"
                  >
                    <Trash2 size={13} /> Gỡ bỏ Levofloxacin
                  </button>
                )}

                <button
                  type="button"
                  onClick={() => dispatch({ type: 'confirmAll', role: 'doctor' })}
                  className={btn}
                >
                  <Check size={13} /> Duyệt tất cả
                </button>
              </div>
            </div>

            {/* HARD BLOCK DANGER ALERT (HIGH CONTRAST & CONCISE) */}
            {showLevofloxacinSim && (
              <div className="fade-in rounded-lg border-2 border-danger bg-danger-bg/25 p-3.5 space-y-2">
                <div className="flex items-center justify-between border-b border-danger/30 pb-2">
                  <div className="flex items-center gap-2">
                    <AlertOctagon size={18} className="text-danger" />
                    <h4 className="text-[14px] font-bold text-ink">
                      CHẶN CỨNG (HARD BLOCK): Levofloxacin 500mg/100ml x 1 chai TTM 60 phút / 24h
                    </h4>
                  </div>
                  <span className="rounded bg-danger px-2 py-0.5 text-[11px] font-bold text-surface">
                    CRITICAL VIOLATION
                  </span>
                </div>

                <div className="grid sm:grid-cols-2 gap-2 text-[13px] text-ink">
                  <div className="rounded bg-surface p-2 border border-danger/30">
                    <strong className="text-danger">1. Tương tác chết người (Warfarin + Fluoroquinolon):</strong>
                    <p className="mt-0.5 text-ink-2 text-[12px]">
                      Ức chế enzym gan <strong>CYP2C9</strong> $\rightarrow$ nồng độ Warfarin tự do tăng vọt $\rightarrow$ nguy cơ xuất huyết não, xuất huyết nội tạng ồ ạt.
                    </p>
                  </div>
                  <div className="rounded bg-surface p-2 border border-danger/30">
                    <strong className="text-danger">2. Suy giảm chức năng thận (eGFR 48 mL/min):</strong>
                    <p className="mt-0.5 text-ink-2 text-[12px]">
                      Liều 500mg/24h vượt ngưỡng thanh thải của thận, tích lũy độc tính toàn thân.
                    </p>
                  </div>
                </div>

                <div className="flex items-center justify-between pt-1 text-[12px]">
                  <span className="text-danger font-semibold">
                    Khóa phanh an toàn: AI cấm phê duyệt dòng này (Bất biến #1).
                  </span>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled
                      className="cursor-not-allowed rounded border border-line bg-sunken px-2.5 py-1 text-ink-3 opacity-60 text-xs font-medium"
                    >
                      Xác nhận dòng này (Bị khóa)
                    </button>
                    <button
                      type="button"
                      onClick={() => setShowLevofloxacinSim(false)}
                      className="rounded bg-ink px-2.5 py-1 text-surface text-xs font-medium hover:bg-ink-2"
                    >
                      Gỡ bỏ &amp; Giữ phác đồ Ceftriaxone an toàn
                    </button>
                  </div>
                </div>
              </div>
            )}

            {/* 5 Standard Order Lines - Structured Medical Table */}
            <div className="rounded-lg border border-line bg-surface overflow-hidden">
              <table className="w-full text-left text-[13px]">
                <thead>
                  <tr className="border-b border-line bg-sunken/40 text-ink-3 text-[12px]">
                    <th className="py-2.5 px-3 font-semibold">Mã</th>
                    <th className="py-2.5 px-3 font-semibold">Tên thuốc &amp; Chỉ định</th>
                    <th className="py-2.5 px-3 font-semibold">Liều dùng &amp; Cách dùng</th>
                    <th className="py-2.5 px-3 font-semibold">Cảnh báo / Lưu ý</th>
                    <th className="py-2.5 px-3 font-semibold text-center">Đồng thuận</th>
                    <th className="py-2.5 px-3 text-right font-semibold">Thao tác</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line text-ink">
                  {orderLines.map((l) => {
                    const lineState = state.lines[l.id]
                    const docConf = lineState?.conf.doctor === 'confirmed'
                    const nurseConf = lineState?.conf.nurse === 'confirmed'
                    const isEditing = editingLineId === l.id

                    return (
                      <tr key={l.id} className="hover:bg-sunken/20 transition-colors">
                        <td className="py-3 px-3 align-top font-mono font-bold text-ink-3 text-xs">
                          {l.id}
                        </td>

                        <td className="py-3 px-3 align-top">
                          <p className="font-bold text-ink leading-snug">{l.title}</p>
                          <span className="text-[11px] text-ink-3">{l.category}</span>
                        </td>

                        <td className="py-3 px-3 align-top">
                          {!isEditing ? (
                            <p className="font-medium text-ink-2">{lineState?.detail}</p>
                          ) : (
                            <div className="space-y-1.5">
                              <input
                                type="text"
                                value={editDraft}
                                onChange={(e) => setEditDraft(e.target.value)}
                                className="w-full rounded border border-line bg-surface p-1.5 text-xs"
                              />
                              <input
                                type="text"
                                value={editReason}
                                onChange={(e) => setEditReason(e.target.value)}
                                placeholder="Lý do sửa lâm sàng..."
                                className="w-full rounded border border-line bg-surface p-1 text-xs"
                              />
                              <div className="flex gap-1.5">
                                <button
                                  type="button"
                                  onClick={() => saveEdit(l.id)}
                                  className="rounded bg-ink px-2 py-0.5 text-surface text-xs"
                                >
                                  Lưu
                                </button>
                                <button
                                  type="button"
                                  onClick={() => setEditingLineId(null)}
                                  className="rounded border border-line px-2 py-0.5 text-xs"
                                >
                                  Hủy
                                </button>
                              </div>
                            </div>
                          )}
                        </td>

                        <td className="py-3 px-3 align-top text-[12px]">
                          {l.warnings.length > 0 ? (
                            <div className="space-y-1">
                              {l.warnings.map((w) => (
                                <div key={w.id} className="flex items-center gap-1.5">
                                  <StatusLabel kind={sevKind[w.severity]} />
                                  <span className="text-ink-2 truncate max-w-[200px]" title={w.text}>
                                    {w.text}
                                  </span>
                                </div>
                              ))}
                            </div>
                          ) : (
                            <span className="text-ink-3">Không có cảnh báo</span>
                          )}
                        </td>

                        <td className="py-3 px-3 align-top text-center">
                          <div className="inline-flex flex-col gap-1 items-center">
                            <span
                              className={`rounded px-1.5 py-0.2 text-[11px] font-medium ${
                                docConf ? 'bg-ok-bg text-ok border border-ok/30' : 'bg-sunken text-ink-3'
                              }`}
                            >
                              BS: {docConf ? 'Đã duyệt' : 'Chờ'}
                            </span>
                            <span
                              className={`rounded px-1.5 py-0.2 text-[11px] font-medium ${
                                nurseConf ? 'bg-ok-bg text-ok border border-ok/30' : 'bg-sunken text-ink-3'
                              }`}
                            >
                              ĐD: {nurseConf ? 'Đã ký' : 'Chờ'}
                            </span>
                          </div>
                        </td>

                        <td className="py-3 px-3 align-top text-right">
                          {!isEditing && (
                            <div className="flex items-center justify-end gap-1.5">
                              <button
                                type="button"
                                onClick={() => startEdit(l, lineState)}
                                className="p-1 text-ink-3 hover:text-ink rounded hover:bg-sunken"
                                title="Sửa dòng y lệnh"
                              >
                                <Pencil size={13} />
                              </button>
                              <button
                                type="button"
                                onClick={() => dispatch({ type: 'confirm', lineId: l.id, role: 'doctor' })}
                                disabled={docConf}
                                className={`rounded px-2.5 py-1 text-xs font-semibold ${
                                  docConf
                                    ? 'bg-sunken text-ink-3 border border-line opacity-60'
                                    : 'bg-ink text-surface hover:bg-ink-2'
                                }`}
                              >
                                {docConf ? 'Đã duyệt' : 'Duyệt'}
                              </button>
                            </div>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>

            {final && (
              <div className="flex items-center justify-between rounded-lg border border-ok bg-ok-bg/30 p-3">
                <span className="text-xs font-semibold text-ok flex items-center gap-1.5">
                  <CheckCircle2 size={15} /> Toàn bộ y lệnh đã được Bác sĩ và Điều dưỡng đồng thuận (GATE 4 Đạt).
                </span>
                <button
                  type="button"
                  onClick={onSwitchToNurse}
                  className="rounded bg-ink px-3 py-1.5 text-xs font-semibold text-surface hover:bg-ink-2"
                >
                  Bàn giao ca cho Điều dưỡng →
                </button>
              </div>
            )}
          </div>
        )}

        {/* TAB 3: NURSE ORDER REQUESTS (CLEAN INBOX) */}
        {activeTab === 'requests' && (
          <div className="space-y-3 fade-in">
            <div className="rounded-lg border border-line bg-surface p-3.5">
              <div className="flex items-center justify-between border-b border-line pb-2 mb-3">
                <div>
                  <h3 className="text-[14px] font-bold text-ink">Đề Xuất Y Khoa Từ Điều Dưỡng Đầu Giường</h3>
                  <p className="text-[12px] text-ink-3">Can thiệp vượt thẩm quyền cần chỉ định của Bác sĩ (Bất biến #6)</p>
                </div>
                <span className="text-xs font-semibold text-ink-2">
                  {nurseRequests.length} đề xuất ghi nhận
                </span>
              </div>

              {nurseRequests.length === 0 ? (
                <div className="py-6 text-center text-ink-3 text-xs">
                  <ClipboardCheck size={24} className="mx-auto mb-1.5 opacity-50" />
                  Chưa có đề xuất can thiệp nào từ Điều dưỡng.
                </div>
              ) : (
                <div className="space-y-2.5">
                  {nurseRequests.map((req) => (
                    <div
                      key={req.id}
                      className="rounded border border-line bg-sunken/30 p-3 flex flex-wrap items-center justify-between gap-2"
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-xs text-ink-3">[{req.time}]</span>
                          <h4 className="text-[13px] font-bold text-ink">{req.title}</h4>
                          <StatusLabel
                            kind={req.status === 'approved' ? 'confirmed' : req.status === 'rejected' ? 'danger' : 'watch'}
                            label={req.status === 'approved' ? 'Đã duyệt' : req.status === 'rejected' ? 'Đã từ chối' : 'Chờ duyệt'}
                          />
                        </div>
                        <p className="text-[12px] text-ink-2 mt-0.5">{req.detail}</p>
                      </div>

                      {req.status === 'pending' && (
                        <div className="flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => onRejectNurseRequest(req.id)}
                            className="rounded border border-line px-2.5 py-1 text-xs text-danger hover:border-danger"
                          >
                            Từ chối
                          </button>
                          <button
                            type="button"
                            onClick={() => onApproveNurseRequest(req.id)}
                            className="rounded bg-ink px-2.5 py-1 text-xs text-surface font-medium hover:bg-ink-2 flex items-center gap-1"
                          >
                            <Check size={12} /> Duyệt chỉ định này
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* TAB 4: DAY 3 ROUNDS & DISCHARGE (HIGH DENSITY) */}
        {activeTab === 'evolution' && (
          <div className="space-y-3 fade-in">
            {/* Day 3 Vitals & Rounds */}
            <div className="rounded-lg border border-line bg-surface p-3">
              <div className="flex items-center justify-between border-b border-line pb-2 mb-2">
                <span className="text-[12px] font-bold uppercase tracking-wider text-ink-3">ĐI BUỒNG SÁNG NGÀY 3 (MORNING ROUNDS)</span>
                <StatusLabel kind="confirmed" label="Đáp ứng lâm sàng xuất sắc" />
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center text-[12px]">
                <div className="rounded border border-line bg-sunken p-2">
                  <span className="text-ink-3">Nhiệt độ 24h qua</span>
                  <p className="tnum text-base font-bold text-ok">36.8 °C</p>
                  <span className="text-[11px] text-ink-2">Hết sốt &gt; 24h</span>
                </div>
                <div className="rounded border border-line bg-sunken p-2">
                  <span className="text-ink-3">Khí phòng</span>
                  <p className="tnum text-base font-bold text-ok">SpO₂ 97%</p>
                  <span className="text-[11px] text-ink-2">Đã cai oxy kính</span>
                </div>
                <div className="rounded border border-line bg-sunken p-2">
                  <span className="text-ink-3">Huyết động</span>
                  <p className="tnum text-base font-bold text-ink">120/75</p>
                  <span className="text-[11px] text-ink-2">Mạch 76 l/p</span>
                </div>
                <div className="rounded border border-line bg-sunken p-2">
                  <span className="text-ink-3">Phổi nghe</span>
                  <p className="text-base font-bold text-ink">Ran giảm</p>
                  <span className="text-[11px] text-ink-2">Ăn ngủ tốt</span>
                </div>
              </div>
            </div>

            {/* Delta Lab Table */}
            <div className="rounded-lg border border-line bg-surface p-3">
              <div className="flex items-center justify-between border-b border-line pb-2 mb-2">
                <h3 className="text-[13px] font-bold text-ink">Bảng Đối Chiếu Xét Nghiệm Động (ΔLab)</h3>
                <span className="text-[11px] text-ink-3">Mẫu máu 08:00 Ngày 3</span>
              </div>

              <table className="w-full text-left text-[12px]">
                <thead>
                  <tr className="border-b border-line text-ink-3">
                    <th className="pb-1.5 font-semibold">Chỉ số</th>
                    <th className="pb-1.5 font-semibold">Ngày 1 (Vào viện)</th>
                    <th className="pb-1.5 font-semibold">Ngày 3 (Hiện tại)</th>
                    <th className="pb-1.5 font-semibold">Mức biến thiên (ΔLab)</th>
                    <th className="pb-1.5 text-right font-semibold">Đánh giá an toàn</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line text-ink">
                  <tr className="bg-ok-bg/30">
                    <td className="py-2 font-semibold">CRP (Định lượng)</td>
                    <td className="tnum py-2 text-danger">86.0 mg/L</td>
                    <td className="tnum py-2 font-bold text-ok">18.2 mg/L</td>
                    <td className="tnum py-2 font-bold text-ok">-78.8%</td>
                    <td className="py-2 text-right"><StatusLabel kind="confirmed" label="Đáp ứng rất tốt" /></td>
                  </tr>
                  <tr>
                    <td className="py-2 font-semibold">Bạch cầu (WBC)</td>
                    <td className="tnum py-2 text-danger">14.2 × 10⁹/L</td>
                    <td className="tnum py-2 font-bold text-ok">8.6 × 10⁹/L</td>
                    <td className="tnum py-2 font-bold text-ok">-39.4%</td>
                    <td className="py-2 text-right"><StatusLabel kind="confirmed" label="Về bình thường" /></td>
                  </tr>
                  <tr>
                    <td className="py-2 font-semibold">Creatinine &amp; eGFR</td>
                    <td className="tnum py-2">118 µmol/L (48)</td>
                    <td className="tnum py-2">112 µmol/L (51)</td>
                    <td className="tnum py-2">+6.2%</td>
                    <td className="py-2 text-right"><StatusLabel kind="info" label="Thận ổn định" /></td>
                  </tr>
                  <tr className="bg-sunken/40">
                    <td className="py-2 font-semibold">INR (Đông máu Warfarin)</td>
                    <td className="tnum py-2">2.4</td>
                    <td className="tnum py-2 font-bold text-ok">2.3</td>
                    <td className="tnum py-2">-4.1%</td>
                    <td className="py-2 text-right"><StatusLabel kind="confirmed" label="Đạt mục tiêu (2.0–3.0)" /></td>
                  </tr>
                </tbody>
              </table>
            </div>

            {/* IV to Oral Switch (GATE 6) & Discharge (GATE 5) Grid */}
            <div className="grid sm:grid-cols-2 gap-3">
              {/* GATE 6 Switch */}
              <div className="rounded-lg border border-line bg-surface p-3 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between border-b border-line pb-1.5 mb-2">
                    <h4 className="text-[13px] font-bold text-ink">Xuống Thang Kháng Sinh (GATE_6)</h4>
                    <StatusLabel kind={gate6Approved ? 'confirmed' : 'pending'} label={gate6Approved ? 'Đã duyệt' : 'Chờ'} />
                  </div>
                  <div className="text-[12px] text-ink-2 space-y-1">
                    <p>Đủ tiêu chuẩn chuyển sang kháng sinh uống:</p>
                    <div className="rounded bg-sunken p-2 font-medium text-ink">
                      Ceftriaxone 1g IV $\rightarrow$ <strong>Cefuroxime axetil 500mg (1v x 2 lần/ngày)</strong>
                    </div>
                  </div>
                </div>

                <div className="mt-3 pt-2 border-t border-line">
                  <button
                    type="button"
                    onClick={onApproveGate6}
                    disabled={gate6Approved}
                    className="w-full inline-flex items-center justify-center gap-1.5 rounded bg-ink px-3 py-1.5 text-xs font-semibold text-surface hover:bg-ink-2 disabled:opacity-60"
                  >
                    <Check size={13} /> {gate6Approved ? 'Đã duyệt xuống thang (GATE 6)' : 'Duyệt chuyển kháng sinh uống (GATE 6)'}
                  </button>
                </div>
              </div>

              {/* GATE 5 Discharge */}
              <div className="rounded-lg border border-line bg-surface p-3 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between border-b border-line pb-1.5 mb-2">
                    <h4 className="text-[13px] font-bold text-ink">Ký Duyệt Xuất Viện (GATE_5)</h4>
                    <StatusLabel kind={gate5Approved ? 'confirmed' : 'pending'} label={gate5Approved ? 'Đã ký' : 'Chờ'} />
                  </div>
                  <div className="text-[12px] text-ink-2 space-y-1">
                    <p>Toa thuốc ngoại trú 5 ngày + Cảnh báo dấu hiệu xuất huyết:</p>
                    <p className="rounded bg-sunken p-1.5 text-[11px] font-medium text-ink">
                      1. Cefuroxime 500mg x 10v · 2. Warfarin 3mg duy trì · 3. Tái khám sau 7 ngày.
                    </p>
                  </div>
                </div>

                <div className="mt-3 pt-2 border-t border-line">
                  <button
                    type="button"
                    onClick={onApproveGate5}
                    disabled={gate5Approved}
                    className="w-full inline-flex items-center justify-center gap-1.5 rounded bg-ink px-3 py-1.5 text-xs font-semibold text-surface hover:bg-ink-2 disabled:opacity-60"
                  >
                    <FileCheck size={13} /> {gate5Approved ? 'Đã ký duyệt xuất viện (GATE 5)' : 'Bác sĩ ký số xuất viện (GATE 5)'}
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* 3. Right Docked AI Co-Pilot Pane (340px) */}
      {isChatOpen && (
        <div className="w-[340px] shrink-0 sticky top-14 self-start hidden lg:block">
          <ClinicalChatPane
            visitId={visitId}
            final={final}
            onClose={() => setIsChatOpen(false)}
          />
        </div>
      )}
    </div>
  )
}
