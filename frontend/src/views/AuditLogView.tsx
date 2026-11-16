import {
  ChevronDown,
  ChevronRight,
  Lock,
  ShieldCheck,
  User,
} from 'lucide-react'
import { useState } from 'react'
import { useClinicalStore } from '../store/clinicalStore'

export function AuditLogView() {
  const { domainEvents } = useClinicalStore()
  const [filterType, setFilterType] = useState<string>('ALL')
  const [expandedId, setExpandedId] = useState<string | null>(null)

  const filteredEvents = domainEvents.filter((e) => {
    if (filterType === 'ALL') return true
    return e.eventType === filterType
  })

  const eventBadge = (type: string) => {
    if (type.includes('APPROVED') || type.includes('SIGNED')) {
      return (
        <span className="rounded bg-emerald-500/10 border border-emerald-500/30 px-2 py-0.5 font-mono text-[10px] font-bold text-emerald-700">
          {type}
        </span>
      )
    }
    if (type.includes('REQUESTED') || type.includes('ADMITTED')) {
      return (
        <span className="rounded bg-blue-500/10 border border-blue-500/30 px-2 py-0.5 font-mono text-[10px] font-bold text-blue-700">
          {type}
        </span>
      )
    }
    return (
      <span className="rounded bg-line px-2 py-0.5 font-mono text-[10px] text-ink font-semibold">
        {type}
      </span>
    )
  }

  return (
    <div className="p-6 max-w-5xl mx-auto w-full space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-[20px] font-bold text-ink">Nhật ký Lâm sàng Bất biến (Append-Only Event Store)</h1>
            <span className="inline-flex items-center gap-1 rounded bg-emerald-500/10 px-2 py-0.5 font-mono text-[10px] font-bold text-emerald-700">
              <Lock className="h-3 w-3" /> BẤT BIẾN SỐ 5
            </span>
          </div>
          <p className="text-[12px] text-ink-2 mt-0.5">
            Ghi nhận tuần tự và bất biến mọi quyết định lâm sàng, kết quả xét nghiệm và chữ ký của nhân viên y tế
          </p>
        </div>

        <div className="flex items-center gap-2 text-[12px]">
          <span className="font-mono text-ink-2">Tổng sự kiện:</span>
          <span className="font-mono font-bold text-ink">{domainEvents.length}</span>
        </div>
      </div>

      {/* Compliance Note */}
      <div className="flex items-start gap-2.5 rounded-xl border border-line bg-surface p-4 text-[12px] text-ink">
        <ShieldCheck className="h-5 w-5 text-emerald-600 shrink-0 mt-0.5" />
        <div className="space-y-1">
          <span className="font-semibold block">Quy chuẩn Pháp lý & An toàn Y tế (Invariant #5):</span>
          <p className="text-ink-2 leading-relaxed">
            Mọi sự kiện trong hệ thống CarePulse được ghi nhận một chiều (append-only), lưu trữ có chữ ký số và tem thời gian. Cấm tuyệt đối thao tác chỉnh sửa (UPDATE) hoặc xóa bỏ (DELETE) nhằm phục vụ công tác thanh tra y tế và hội chẩn hồi cứu.
          </p>
        </div>
      </div>

      {/* Filter Tabs */}
      <div className="flex flex-wrap items-center gap-1.5 border-b border-line pb-2 text-[12px]">
        <button
          type="button"
          onClick={() => setFilterType('ALL')}
          className={`rounded-lg px-3 py-1 font-medium transition-colors ${
            filterType === 'ALL' ? 'bg-ink text-surface font-semibold' : 'text-ink-2 hover:bg-sunken'
          }`}
        >
          Tất cả sự kiện ({domainEvents.length})
        </button>
        <button
          type="button"
          onClick={() => setFilterType('GATE_3_DIAGNOSIS_APPROVED')}
          className={`rounded-lg px-3 py-1 font-medium transition-colors ${
            filterType === 'GATE_3_DIAGNOSIS_APPROVED' ? 'bg-ink text-surface font-semibold' : 'text-ink-2 hover:bg-sunken'
          }`}
        >
          GATE 3 (Chẩn đoán)
        </button>
        <button
          type="button"
          onClick={() => setFilterType('GATE_4_ORDERS_APPROVED')}
          className={`rounded-lg px-3 py-1 font-medium transition-colors ${
            filterType === 'GATE_4_ORDERS_APPROVED' ? 'bg-ink text-surface font-semibold' : 'text-ink-2 hover:bg-sunken'
          }`}
        >
          GATE 4 (Y lệnh thuốc)
        </button>
        <button
          type="button"
          onClick={() => setFilterType('EMAR_ADMINISTERED')}
          className={`rounded-lg px-3 py-1 font-medium transition-colors ${
            filterType === 'EMAR_ADMINISTERED' ? 'bg-ink text-surface font-semibold' : 'text-ink-2 hover:bg-sunken'
          }`}
        >
          eMAR (Cho thuốc)
        </button>
        <button
          type="button"
          onClick={() => setFilterType('NURSE_ORDER_REQUESTED')}
          className={`rounded-lg px-3 py-1 font-medium transition-colors ${
            filterType === 'NURSE_ORDER_REQUESTED' ? 'bg-ink text-surface font-semibold' : 'text-ink-2 hover:bg-sunken'
          }`}
        >
          Đề xuất Y lệnh
        </button>
      </div>

      {/* Events Timeline List */}
      <div className="space-y-3">
        {filteredEvents.map((evt) => {
          const isExpanded = expandedId === evt.eventId

          return (
            <div
              key={evt.eventId}
              className="rounded-xl border border-line bg-surface p-4 shadow-2xs space-y-2"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  {eventBadge(evt.eventType)}
                  <span className="font-mono text-[12px] font-bold text-ink">
                    ID: {evt.eventId}
                  </span>
                  <span className="text-[11px] font-mono text-ink-2">
                    Đối tượng: {evt.aggregateId}
                  </span>
                </div>

                <div className="flex items-center gap-2 text-[12px]">
                  <span className="text-ink-2 font-mono">{evt.timestamp}</span>
                  <button
                    type="button"
                    onClick={() => setExpandedId(isExpanded ? null : evt.eventId)}
                    className="p-1 rounded text-ink-2 hover:bg-sunken hover:text-ink transition-colors"
                  >
                    {isExpanded ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              {/* Actor & Brief */}
              <div className="flex items-center gap-2 text-[12px] text-ink-2">
                <User className="h-3.5 w-3.5 text-ink-2" />
                <span>
                  Thực hiện bởi: <strong className="text-ink">{evt.actor.name}</strong> ({evt.actor.role})
                </span>
                {evt.provenanceSourceId && (
                  <>
                    <span>•</span>
                    <span className="font-mono text-emerald-700 font-medium">
                      Nguồn: {evt.provenanceSourceId}
                    </span>
                  </>
                )}
              </div>

              {/* Payload Details */}
              {isExpanded && (
                <div className="mt-2 rounded-lg border border-line bg-sunken/60 p-3 font-mono text-[11px] text-ink overflow-x-auto animate-in fade-in duration-100">
                  <div className="font-bold text-ink-2 mb-1 uppercase tracking-wider text-[10px]">
                    Payload Event Data:
                  </div>
                  <pre>{JSON.stringify(evt.payload, null, 2)}</pre>
                </div>
              )}
            </div>
          )
        })}

        {filteredEvents.length === 0 && (
          <div className="rounded-xl border border-line bg-surface p-8 text-center text-ink-2 text-[13px]">
            Không tìm thấy sự kiện nào trong bộ lọc này.
          </div>
        )}
      </div>
    </div>
  )
}
