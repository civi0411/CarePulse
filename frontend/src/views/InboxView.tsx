import {
  ArrowRight,
  CheckCircle2,
  Clock,
} from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useClinicalStore } from '../store/clinicalStore'

export function InboxView() {
  const { nurseRequests, approveNurseRequest, rejectNurseRequest, activeRole } = useClinicalStore()
  const [rejectReason, setRejectReason] = useState('')
  const [rejectingId, setRejectingId] = useState<string | null>(null)

  const pendingRequests = nurseRequests.filter((r) => r.status === 'pending')
  const resolvedRequests = nurseRequests.filter((r) => r.status !== 'pending')

  const handleApprove = (id: string) => {
    approveNurseRequest(id, activeRole === 'DOCTOR' ? 'BS. Phan Hoàng' : 'BS. Trưởng ca trực')
  }

  const handleReject = (id: string) => {
    if (!rejectReason.trim()) return
    rejectNurseRequest(id, rejectReason.trim(), activeRole === 'DOCTOR' ? 'BS. Phan Hoàng' : 'BS. Trưởng ca trực')
    setRejectingId(null)
    setRejectReason('')
  }

  return (
    <div className="p-6 max-w-5xl mx-auto w-full space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
        <div>
          <h1 className="text-[20px] font-bold text-ink">Hộp thư Phối hợp Lâm sàng (Cross-Role Inbox)</h1>
          <p className="text-[12px] text-ink-2 mt-0.5">
            Quản lý các đề xuất y lệnh bổ sung, cảnh báo cấp bách và trao đổi 2 chiều giữa Bác sĩ điều trị và Điều dưỡng
          </p>
        </div>

        <span className="rounded-md border border-line bg-surface px-2.5 py-1 text-[12px] font-mono font-medium text-ink">
          {pendingRequests.length} yêu cầu chờ xử lý
        </span>
      </div>

      {/* Pending Requests List */}
      <div className="space-y-4">
        <h2 className="text-[14px] font-semibold text-ink flex items-center gap-2">
          <Clock className="h-4 w-4 text-amber-600" />
          <span>Yêu cầu đang chờ duyệt ({pendingRequests.length})</span>
        </h2>

        {pendingRequests.map((req) => (
          <div
            key={req.id}
            className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-3"
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="rounded bg-amber-500/10 border border-amber-500/30 px-2 py-0.5 font-mono text-[10px] font-bold text-amber-800">
                    ĐỀ XUẤT Y LỆNH
                  </span>
                  <h3 className="text-[15px] font-bold text-ink">{req.title}</h3>
                </div>
                <div className="flex items-center gap-2 text-[12px] text-ink-2 mt-1">
                  <span className="font-semibold text-ink">{req.patientName}</span>
                  <span>•</span>
                  <span>PID: {req.patientId}</span>
                  <span>•</span>
                  <span className="font-medium text-ink">{req.bed}</span>
                  <span>•</span>
                  <span>Người gửi: {req.requestedBy} ({req.requestedAt})</span>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => handleApprove(req.id)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-600 bg-emerald-600 px-3.5 py-1.5 text-[12px] font-semibold text-white hover:bg-emerald-700 transition-colors shadow-2xs"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  <span>Duyệt & Tạo Y lệnh</span>
                </button>

                <button
                  type="button"
                  onClick={() => setRejectingId(rejectingId === req.id ? null : req.id)}
                  className="rounded-lg border border-line px-3 py-1.5 text-[12px] font-medium text-ink-2 hover:bg-sunken hover:text-red-600 transition-colors"
                >
                  Từ chối
                </button>

                <Link
                  to={`/app/enc/${req.encounterId}`}
                  className="rounded-lg border border-line p-1.5 text-ink-2 hover:bg-sunken hover:text-ink transition-colors"
                  title="Mở hồ sơ ca bệnh"
                >
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </div>
            </div>

            <div className="rounded-lg border border-line bg-sunken/40 p-3 text-[13px] text-ink leading-relaxed">
              <span className="font-semibold block text-[11px] text-ink-2 uppercase tracking-wider mb-0.5">
                Lý do lâm sàng đầu giường:
              </span>
              {req.detail}
            </div>

            {/* Reject reason input form if toggled */}
            {rejectingId === req.id && (
              <div className="rounded-lg border border-red-200 bg-red-50/50 p-3 flex items-center gap-2 animate-in fade-in duration-100">
                <input
                  type="text"
                  value={rejectReason}
                  onChange={(e) => setRejectReason(e.target.value)}
                  placeholder="Ghi rõ lý do từ chối (VD: Bệnh nhân có nguy cơ quá tải thể tích)..."
                  className="flex-1 rounded-md border border-line bg-surface px-3 py-1.5 text-[12px] text-ink focus:border-ink focus:outline-hidden"
                />
                <button
                  type="button"
                  onClick={() => handleReject(req.id)}
                  className="rounded-md border border-red-600 bg-red-600 px-3 py-1.5 text-[12px] font-semibold text-white hover:bg-red-700"
                >
                  Xác nhận Từ chối
                </button>
              </div>
            )}
          </div>
        ))}

        {pendingRequests.length === 0 && (
          <div className="rounded-xl border border-line bg-surface p-8 text-center text-ink-2 text-[13px]">
            Hộp thư sạch! Không có đề xuất y lệnh nào đang chờ xử lý.
          </div>
        )}
      </div>

      {/* History of Resolved Requests */}
      {resolvedRequests.length > 0 && (
        <div className="space-y-4 pt-4 border-t border-line">
          <h2 className="text-[14px] font-semibold text-ink-2">Lịch sử yêu cầu đã giải quyết</h2>
          <div className="space-y-2">
            {resolvedRequests.map((req) => (
              <div
                key={req.id}
                className="rounded-lg border border-line bg-sunken/30 p-3 flex items-center justify-between gap-3 text-[12px]"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span
                      className={`rounded px-1.5 py-0.2 font-mono text-[10px] font-bold uppercase ${
                        req.status === 'approved'
                          ? 'bg-emerald-500/10 text-emerald-700'
                          : 'bg-red-500/10 text-red-700'
                      }`}
                    >
                      {req.status === 'approved' ? 'ĐÃ PHÊ DUYỆT' : 'ĐÃ TỪ CHỐI'}
                    </span>
                    <span className="font-semibold text-ink">{req.title}</span>
                  </div>
                  <div className="text-[11px] text-ink-2 mt-0.5">
                    BN: {req.patientName} • Giải quyết bởi {req.resolvedBy} ({req.resolvedAt})
                  </div>
                </div>

                <Link
                  to={`/app/enc/${req.encounterId}`}
                  className="text-ink hover:underline font-medium text-[11px]"
                >
                  Xem hồ sơ
                </Link>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
