import { AlertOctagon, AlertTriangle, CheckCircle } from 'lucide-react'
import type { MedicationWarning } from '../../types/clinical'

export function SafetyAlertBanner({
  status,
  warnings,
  onResolve,
}: {
  status: 'SAFE' | 'WARNING' | 'HARD_BLOCK'
  warnings: MedicationWarning[]
  onResolve?: () => void
}) {
  if (status === 'SAFE' && warnings.length === 0) {
    return (
      <div className="flex items-center gap-2 rounded-lg border border-emerald-500/20 bg-emerald-500/5 px-3 py-2 text-[12px] text-emerald-700">
        <CheckCircle className="h-4 w-4 shrink-0 text-emerald-600" />
        <span>Lưới an toàn Dược: Không phát hiện tương tác thuốc nguy hiểm hay chống chỉ định.</span>
      </div>
    )
  }

  if (status === 'HARD_BLOCK') {
    return (
      <div className="rounded-lg border-2 border-red-600 bg-red-500/10 p-4 shadow-sm">
        <div className="flex items-start gap-3">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-red-600 text-white">
            <AlertOctagon className="h-5 w-5" />
          </div>
          <div className="flex-1">
            <div className="flex items-center gap-2">
              <span className="rounded bg-red-600 px-2 py-0.5 font-mono text-[11px] font-bold uppercase tracking-wider text-white">
                HARD BLOCK • BẤT BIẾN AN TOÀN SỐ 1
              </span>
              <h4 className="text-[14px] font-bold text-red-900">
                Chặn Y Lệnh Tuyệt Đối — Nguy Cơ Đe Dọa Tính Mạng
              </h4>
            </div>

            <div className="mt-2 space-y-2">
              {warnings.map((w, idx) => (
                <div key={idx} className="rounded border border-red-300 bg-white/80 p-2.5 text-[13px] text-red-900">
                  <p className="font-semibold">{w.message}</p>
                  <p className="mt-1 text-[11px] text-red-700 font-mono">
                    Mã nguồn dẫn chứng: {w.sourceId} (Dược thư Quốc gia Việt Nam & Bộ Y tế)
                  </p>
                </div>
              ))}
            </div>

            <div className="mt-3 flex items-center justify-between text-[12px] text-red-800">
              <p className="italic">
                Hệ thống khóa nút duyệt (GATE_4). Bạn bắt buộc phải đổi sang nhóm kháng sinh an toàn (ví dụ: Ceftriaxone + Macrolide).
              </p>
              {onResolve && (
                <button
                  type="button"
                  onClick={onResolve}
                  className="rounded-md border border-red-600 bg-red-600 px-3 py-1 font-semibold text-white hover:bg-red-700 transition-colors"
                >
                  Đổi sang Phác đồ An toàn (Ceftriaxone)
                </button>
              )}
            </div>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-[13px] text-amber-900">
      <div className="flex items-start gap-2.5">
        <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600 mt-0.5" />
        <div className="space-y-1">
          <span className="font-semibold">Cảnh báo Theo dõi Lâm sàng: </span>
          {warnings.map((w, idx) => (
            <p key={idx} className="text-[12px]">
              {w.message}
            </p>
          ))}
        </div>
      </div>
    </div>
  )
}
