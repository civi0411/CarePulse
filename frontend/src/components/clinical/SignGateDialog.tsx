import { CheckCircle2, FileSignature, KeyRound, ShieldAlert, X } from 'lucide-react'
import { useState } from 'react'

export function SignGateDialog({
  isOpen,
  gateCode,
  gateTitle,
  signerRole,
  summary,
  onClose,
  onSign,
}: {
  isOpen: boolean
  gateCode: 'GATE_3' | 'GATE_4' | 'GATE_6' | 'GATE_5'
  gateTitle: string
  signerRole: 'DOCTOR' | 'NURSE'
  summary: { label: string; value: string }[]
  onClose: () => void
  onSign: (signerName: string) => void
}) {
  const [signerName, setSignerName] = useState(signerRole === 'DOCTOR' ? 'BS. Phan Hoàng' : 'ĐD. Lê Thị Hương')
  const [pinCode, setPinCode] = useState('1234')
  const [confirmedTruth, setConfirmedTruth] = useState(true)
  const [error, setError] = useState<string | null>(null)

  if (!isOpen) return null

  const handleConfirm = () => {
    if (!signerName.trim()) {
      setError('Vui lòng nhập họ tên người ký xác nhận.')
      return
    }
    if (!confirmedTruth) {
      setError('Bắt buộc xác nhận đã rà soát kỹ lưỡng hồ sơ lâm sàng.')
      return
    }
    setError(null)
    onSign(signerName)
    onClose()
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 backdrop-blur-xs p-4 animate-in fade-in duration-150">
      <div className="w-full max-w-md rounded-xl border border-line-strong bg-surface p-6 shadow-xl">
        {/* Header */}
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-ink text-surface">
              <FileSignature className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="rounded bg-line px-1.5 py-0.5 font-mono text-[11px] font-bold uppercase tracking-wider text-ink">
                  {gateCode}
                </span>
                <h3 className="text-[16px] font-semibold text-ink">{gateTitle}</h3>
              </div>
              <p className="text-[12px] text-ink-2">Ký điện tử & Ghi nhận bất biến vào Event Sourcing</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-ink-2 hover:bg-sunken hover:text-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Invariant Alert */}
        <div className="mt-4 flex items-start gap-2.5 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-[12px] text-amber-800">
          <ShieldAlert className="h-4 w-4 shrink-0 text-amber-600 mt-0.5" />
          <div>
            <span className="font-semibold">Quy chuẩn An toàn Bệnh viện: </span>
            AI chỉ đóng vai trò khuyến cáo và lập bản nháp. Chữ ký y tế của bạn mang tính pháp lý tối thượng
            và chịu trách nhiệm chuyên môn hoàn toàn trước hội đồng y khoa.
          </div>
        </div>

        {/* Summary Details */}
        <div className="mt-4 rounded-lg border border-line bg-sunken p-3 space-y-1.5">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-ink-2">Nội dung xác nhận:</span>
          {summary.map((item, idx) => (
            <div key={idx} className="flex justify-between text-[13px]">
              <span className="text-ink-2">{item.label}:</span>
              <span className="font-medium text-ink text-right max-w-[240px] truncate">{item.value}</span>
            </div>
          ))}
        </div>

        {/* Input Fields */}
        <div className="mt-4 space-y-3">
          <div>
            <label className="block text-[12px] font-medium text-ink">Họ tên nhân viên y tế ký:</label>
            <input
              type="text"
              value={signerName}
              onChange={(e) => setSignerName(e.target.value)}
              className="mt-1 w-full rounded-md border border-line bg-surface px-3 py-1.5 text-[13px] text-ink focus:border-ink focus:outline-hidden"
              placeholder="VD: BS. Phan Hoàng"
            />
          </div>

          <div>
            <label className="block text-[12px] font-medium text-ink flex items-center justify-between">
              <span>Mã PIN ký số nội bộ (Mặc định: 1234):</span>
              <span className="flex items-center gap-1 font-mono text-[11px] text-ink-2">
                <KeyRound className="h-3 w-3" /> Token HSM
              </span>
            </label>
            <input
              type="password"
              value={pinCode}
              onChange={(e) => setPinCode(e.target.value)}
              className="mt-1 w-full rounded-md border border-line bg-surface px-3 py-1.5 text-[13px] font-mono text-ink tracking-widest focus:border-ink focus:outline-hidden"
              placeholder="••••"
            />
          </div>

          <label className="flex items-start gap-2 pt-1 text-[12px] text-ink cursor-pointer">
            <input
              type="checkbox"
              checked={confirmedTruth}
              onChange={(e) => setConfirmedTruth(e.target.checked)}
              className="mt-0.5 rounded border-line text-ink focus:ring-0"
            />
            <span>
              Tôi xác nhận đã kiểm tra đối chiếu dữ liệu lâm sàng và chấp thuận đưa nội dung này vào hồ sơ bệnh án.
            </span>
          </label>
        </div>

        {error && (
          <p className="mt-3 text-[12px] text-red-600 font-medium">{error}</p>
        )}

        {/* Actions */}
        <div className="mt-6 flex items-center justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-line px-3.5 py-1.5 text-[13px] font-medium text-ink-2 hover:bg-sunken hover:text-ink"
          >
            Hủy bỏ
          </button>
          <button
            type="button"
            onClick={handleConfirm}
            className="inline-flex items-center gap-1.5 rounded-lg border border-ink bg-ink px-4 py-1.5 text-[13px] font-semibold text-surface hover:bg-ink-2 transition-colors"
          >
            <CheckCircle2 className="h-4 w-4" />
            <span>Ký xác nhận ({gateCode})</span>
          </button>
        </div>
      </div>
    </div>
  )
}

