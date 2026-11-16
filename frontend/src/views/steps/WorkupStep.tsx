import {
  ArrowRight,
  Bot,
  Check,
  CheckCircle2,
  Clock,
  ExternalLink,
  FlaskConical,
  Send,
  Sparkles,
} from 'lucide-react'
import { useContext, useState } from 'react'
import { SourceContext } from '../../components/SourceContext'
import { useClinicalStore } from '../../store/clinicalStore'
import type { Encounter, LabOrderItem, Patient } from '../../types/clinical'

const STANDARD_AI_SUGGESTIONS: Omit<LabOrderItem, 'id' | 'status'>[] = [
  {
    code: 'CBC',
    name: 'Tổng phân tích tế bào máu ngoại vi bằng máy đếm laser',
    category: 'Huyết học',
    urgency: 'stat',
    suggestedByAi: true,
    rationale: 'Đánh giá mức độ tăng bạch cầu toàn thân và tỷ lệ bạch cầu đa nhân trung tính (Neutrophil).',
    sourceId: 'src-by-cap-2020',
  },
  {
    code: 'CRP',
    name: 'Định lượng C-Reactive Protein (CRP) huyết thanh',
    category: 'Sinh hóa',
    urgency: 'stat',
    suggestedByAi: true,
    rationale: 'Chỉ số viêm cấp tính đặc hiệu để chẩn đoán mức độ viêm phổi và theo dõi đáp ứng điều trị.',
    sourceId: 'src-by-cap-2020',
  },
  {
    code: 'PCT',
    name: 'Định lượng Procalcitonin (PCT) máu',
    category: 'Sinh hóa',
    urgency: 'stat',
    suggestedByAi: true,
    rationale: 'Phân biệt nguyên nhân nhiễm khuẩn vi khuẩn và hỗ trợ quyết định khởi động kháng sinh.',
    sourceId: 'src-by-cap-2020',
  },
  {
    code: 'INR',
    name: 'Đo tỷ lệ chuẩn hóa quốc tế Prothrombin (INR/PT)',
    category: 'Huyết học',
    urgency: 'stat',
    suggestedByAi: true,
    rationale: 'Đặc thù an toàn: Người bệnh đang điều trị thuốc chống đông Warfarin mạn tính.',
    sourceId: 'src-vn-warfarin-guide',
  },
  {
    code: 'CREAT',
    name: 'Định lượng Creatinine huyết thanh & tính eGFR',
    category: 'Sinh hóa',
    urgency: 'routine',
    suggestedByAi: true,
    rationale: 'Đánh giá chức năng lọc của thận để hiệu chỉnh liều lượng kháng sinh an toàn.',
    sourceId: 'src-renal-adjust-2022',
  },
]

export function WorkupStep({
  patient: _patient,
  encounter,
  onProceed,
}: {
  patient: Patient
  encounter: Encounter
  onProceed: () => void
}) {
  const { openSource } = useContext(SourceContext)
  const { submitWorkupLabOrders, simulateReceiveLabResults, advanceStage } = useClinicalStore()

  // Selection state
  const existingOrders = encounter.workup.labOrders
  const [selectedCodes, setSelectedCodes] = useState<string[]>(
    existingOrders.length > 0 ? existingOrders.map((o) => o.code) : STANDARD_AI_SUGGESTIONS.map((s) => s.code)
  )

  const isAlreadyOrdered = existingOrders.some((o) => o.status === 'ordered')
  const isCompleted = existingOrders.some((o) => o.status === 'completed')

  const toggleSelect = (code: string) => {
    if (isAlreadyOrdered || isCompleted) return
    if (selectedCodes.includes(code)) {
      setSelectedCodes(selectedCodes.filter((c) => c !== code))
    } else {
      setSelectedCodes([...selectedCodes, code])
    }
  }

  const handleSelectAll = () => {
    if (isAlreadyOrdered || isCompleted) return
    setSelectedCodes(STANDARD_AI_SUGGESTIONS.map((s) => s.code))
  }

  const handleDeselectAll = () => {
    if (isAlreadyOrdered || isCompleted) return
    setSelectedCodes([])
  }

  const handleSendOrders = () => {
    const ordersToSubmit: LabOrderItem[] = STANDARD_AI_SUGGESTIONS.filter((s) =>
      selectedCodes.includes(s.code)
    ).map((s) => ({
      ...s,
      id: `lo-${s.code.toLowerCase()}-${Date.now()}`,
      status: 'ordered',
    }))

    submitWorkupLabOrders(encounter.id, ordersToSubmit)
  }

  const handleReceiveResults = () => {
    simulateReceiveLabResults(encounter.id)
    advanceStage(encounter.id, 'results')
    onProceed()
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
        <div>
          <h2 className="text-[18px] font-bold text-ink">Giai đoạn 2: Chỉ định Cận lâm sàng (Diagnostic Workup)</h2>
          <p className="text-[12px] text-ink-2">
            AI đối chiếu triệu chứng, sinh hiệu và tiền sử dùng thuốc Warfarin để đề xuất danh mục xét nghiệm phù hợp
          </p>
        </div>

        <div className="flex items-center gap-2">
          {!isAlreadyOrdered && !isCompleted && (
            <button
              type="button"
              disabled={selectedCodes.length === 0}
              onClick={handleSendOrders}
              className="inline-flex items-center gap-2 rounded-lg border border-ink bg-ink px-4 py-2 text-[13px] font-semibold text-surface hover:bg-ink-2 disabled:opacity-40 transition-colors shadow-xs"
            >
              <Send className="h-4 w-4" />
              <span>Gửi chỉ định phòng Lab ({selectedCodes.length} xét nghiệm)</span>
            </button>
          )}

          {isAlreadyOrdered && !isCompleted && (
            <button
              type="button"
              onClick={handleReceiveResults}
              className="inline-flex items-center gap-2 rounded-lg border border-emerald-600 bg-emerald-600 px-4 py-2 text-[13px] font-semibold text-white hover:bg-emerald-700 transition-colors shadow-xs animate-pulse"
            >
              <FlaskConical className="h-4 w-4" />
              <span>Mô phỏng: Phòng Lab trả kết quả ngay</span>
              <ArrowRight className="h-4 w-4" />
            </button>
          )}

          {isCompleted && (
            <button
              type="button"
              onClick={() => {
                advanceStage(encounter.id, 'results')
                onProceed()
              }}
              className="inline-flex items-center gap-2 rounded-lg border border-ink bg-ink px-4 py-2 text-[13px] font-semibold text-surface hover:bg-ink-2 transition-colors shadow-xs"
            >
              <span>Xem Bảng Kết quả Xét nghiệm</span>
              <ArrowRight className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {/* AI Recommendation Banner */}
      <div className="rounded-xl border border-violet-500/20 bg-violet-500/5 p-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-violet-600 text-white shadow-xs">
              <Bot className="h-4 w-4" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="font-semibold text-ink text-[14px]">Khuyến nghị từ CarePulse Clinical AI</span>
                <span className="flex items-center gap-1 rounded bg-violet-500/10 px-1.5 py-0.2 font-mono text-[10px] font-bold text-violet-700">
                  <Sparkles className="h-3 w-3" /> GRAPH-RAG BYT
                </span>
              </div>
              <p className="text-[12px] text-ink-2 mt-0.5">
                Dựa trên triệu chứng sốt cao, ho đờm mủ, SpO₂ 93% và tiền sử điều trị Warfarin, hệ thống đề xuất 5 xét nghiệm thiết yếu.
              </p>
            </div>
          </div>

          {!isAlreadyOrdered && !isCompleted && (
            <div className="flex items-center gap-2 text-[12px]">
              <button
                type="button"
                onClick={handleSelectAll}
                className="font-medium text-ink hover:underline"
              >
                Chọn tất cả
              </button>
              <span>•</span>
              <button
                type="button"
                onClick={handleDeselectAll}
                className="font-medium text-ink-2 hover:underline"
              >
                Bỏ chọn
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Diagnostic Lab Tests List */}
      <div className="rounded-xl border border-line bg-surface overflow-hidden shadow-2xs">
        <div className="divide-y divide-line">
          {STANDARD_AI_SUGGESTIONS.map((lab) => {
            const isSelected = selectedCodes.includes(lab.code)

            return (
              <div
                key={lab.code}
                onClick={() => toggleSelect(lab.code)}
                className={`p-4 transition-colors flex items-start justify-between gap-4 ${
                  isAlreadyOrdered || isCompleted
                    ? 'bg-surface'
                    : isSelected
                    ? 'bg-sunken/40 cursor-pointer'
                    : 'bg-surface opacity-70 hover:opacity-100 cursor-pointer'
                }`}
              >
                <div className="flex items-start gap-3">
                  {/* Checkbox indicator */}
                  <div
                    className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded border transition-colors ${
                      isSelected
                        ? 'border-ink bg-ink text-surface'
                        : 'border-line bg-surface'
                    }`}
                  >
                    {isSelected && <Check className="h-3.5 w-3.5" />}
                  </div>

                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono font-bold text-[13px] text-ink">{lab.code}</span>
                      <span className="font-semibold text-[13px] text-ink">{lab.name}</span>
                      <span className="rounded bg-line px-1.5 py-0.2 text-[10px] text-ink-2 font-medium">
                        {lab.category}
                      </span>
                      {lab.urgency === 'stat' && (
                        <span className="rounded bg-red-500/10 border border-red-500/20 px-1.5 py-0.2 text-[10px] font-bold text-red-700">
                          STAT (Khẩn)
                        </span>
                      )}
                    </div>

                    <p className="mt-1 text-[12px] text-ink-2 leading-relaxed">
                      {lab.rationale}
                    </p>

                    {lab.sourceId && (
                      <div className="mt-2 flex items-center gap-1.5 text-[11px] text-ink-2">
                        <span className="font-medium">Căn cứ: {lab.sourceId}</span>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation()
                            openSource(lab.sourceId!)
                          }}
                          className="inline-flex items-center gap-0.5 text-ink hover:underline font-medium"
                        >
                          <span>Xem tài liệu</span>
                          <ExternalLink className="h-2.5 w-2.5" />
                        </button>
                      </div>
                    )}
                  </div>
                </div>

                {/* Status indicator */}
                <div className="shrink-0 text-right">
                  {isCompleted ? (
                    <span className="inline-flex items-center gap-1 rounded bg-emerald-500/10 px-2 py-0.5 text-[11px] font-bold text-emerald-700">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      <span>Đã có kết quả</span>
                    </span>
                  ) : isAlreadyOrdered ? (
                    <span className="inline-flex items-center gap-1 rounded bg-amber-500/10 px-2 py-0.5 text-[11px] font-bold text-amber-700">
                      <Clock className="h-3.5 w-3.5 animate-spin" />
                      <span>Đang phân tích LIS</span>
                    </span>
                  ) : (
                    <span className="text-[11px] font-mono text-ink-2">
                      {isSelected ? 'Đã chọn' : 'Chưa chọn'}
                    </span>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
