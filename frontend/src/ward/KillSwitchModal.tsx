import { History, Power, ShieldAlert, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Button } from '../components/ui/button'
import { ward } from '../lib/ward'
import { cn } from '../lib/utils'

const SWITCH_METADATA: Record<string, { title: string; desc: string; danger?: boolean }> = {
  enable_llm_lane2: {
    title: 'Làn 2: Mô hình Ngôn ngữ Sinh Narrative (LLM Lane 2)',
    desc: 'Khi tắt: Toàn bộ tóm tắt bệnh án, phiếu dặn dò và phiếu chăm sóc chuyển sang 100% bản nháp tiền định Làn 1 (Zero Hallucination).',
  },
  enable_mar_soft_hold: {
    title: 'Phanh Tạm Giữ Liều MAR (MAR Soft-Hold)',
    desc: 'Khi bật: Cho phép điều dưỡng hoãn cữ y lệnh có ghi nhận lý do lâm sàng khi người bệnh có biến cố sinh hiệu hoặc chờ xét nghiệm.',
  },
  enable_tier_c_vision: {
    title: 'Mô hình AI Thị Giác Tier C (Vision AI Model)',
    desc: 'Khi tắt: TurnEngine bỏ qua hoàn toàn các phân tích tự động từ mô hình AI thị giác, chỉ xử lý cận lâm sàng Tier A từ LIS/RIS.',
  },
  enable_two_lane_orders: {
    title: 'Quy trình Ký Y lệnh 2 Làn (Two-Lane Flow)',
    desc: 'Khi bật: Bác sĩ điều trị ký là Y lệnh Chính thức ngay và mở MAR tức thì. Khi tắt: Chuyển sang mô hình 3 bên xác nhận cổ điển (Three-Sign Legacy).',
  },
  global_maintenance_bypass: {
    title: 'Chế độ Bảo trì Khẩn cấp Toàn viện (Global Maintenance Bypass)',
    desc: 'Khi bật: Khóa toàn bộ các thao tác chỉnh sửa phác đồ từ phía AI, chỉ duy trì chế độ đọc và ghi nhật ký EMR thủ công.',
    danger: true,
  },
}

type NormalizedSwitch = { enabled: boolean; description?: string }

export function KillSwitchModal({
  open,
  onClose,
  onToast,
}: {
  open: boolean
  onClose: () => void
  onToast: (m: string) => void
}) {
  const [switches, setSwitches] = useState<Record<string, NormalizedSwitch>>({})
  const [auditTrail, setAuditTrail] = useState<{ timestamp: string; action: string; feature_name: string; updated_by: string; reason: string }[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [err, setErr] = useState<string | null>(null)
  const [updating, setUpdating] = useState<string | null>(null)
  const [pendingToggle, setPendingToggle] = useState<{ key: string; nextVal: boolean; reason: string } | null>(null)

  const load = async () => {
    setLoading(true)
    setErr(null)
    try {
      const res = await ward.killSwitches()
      const normalized: Record<string, NormalizedSwitch> = {}
      for (const [k, v] of Object.entries(res.switches || {})) {
        normalized[k] = typeof v === 'object' && v !== null
          ? { enabled: Boolean(v.enabled), description: v.description }
          : { enabled: Boolean(v) }
      }
      setSwitches(normalized)
      setAuditTrail(res.audit_trail || [])
    } catch (e: unknown) {
      setErr((e instanceof Error ? e.message : String(e)) || 'Không thể tải trạng thái Công tắc an toàn')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (open) void load()
  }, [open])

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])

  if (!open) return null

  const startToggle = (key: string, currentVal: boolean) => {
    const nextVal = !currentVal
    setPendingToggle({
      key,
      nextVal,
      reason: `Quản trị vận hành lâm sàng lúc ${new Date().toLocaleTimeString('vi-VN')}`,
    })
  }

  const confirmToggle = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!pendingToggle) return
    const { key, nextVal, reason } = pendingToggle
    setUpdating(key)
    try {
      await ward.setKillSwitch(key, nextVal, reason.trim() || undefined)
      setSwitches((prev) => ({ ...prev, [key]: { ...prev[key], enabled: nextVal } }))
      setPendingToggle(null)
      onToast(`Đã ${nextVal ? 'bật' : 'tắt'} thành công: ${key}`)
      void load()
    } catch (errVal: unknown) {
      onToast(`Lỗi: ${(errVal instanceof Error ? errVal.message : String(errVal))}`)
    } finally {
      setUpdating(null)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 animate-in fade-in-50" onClick={(e) => { if (e.target === e.currentTarget) onClose() }}>
      <div className="w-full max-w-2xl max-h-[88vh] flex flex-col rounded-2xl border border-line bg-card shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-line px-5 py-3.5 bg-paper">
          <div>
            <div className="flex items-center gap-2">
              <span className="flex size-7 items-center justify-center rounded-lg bg-rose-100 text-rose-700">
                <ShieldAlert className="size-4" />
              </span>
              <h3 className="m-0 font-display text-[17px] font-bold text-ink">
                Bảng Quản Trị Chốt An Toàn Lâm Sàng (Feature Kill Switches)
              </h3>
            </div>
            <p className="m-0 mt-0.5 text-[12.5px] text-muted">
              Cơ chế Hot-Reloading ngắt tức thì các tính năng rủi ro mà không cần khởi động lại tiến trình máy chủ.
            </p>
          </div>
          <button type="button" onClick={onClose} className="ghost p-1 text-muted hover:text-ink" aria-label="Đóng">
            <X className="size-4" />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-5 space-y-4 text-[13px]">
          {err && (
            <div className="rounded-xl border border-danger/40 bg-danger-soft p-3 text-danger">
              {err}
            </div>
          )}

          {loading ? (
            <p className="note m-0">Đang kiểm tra trạng thái chốt an toàn...</p>
          ) : (
            <div className="grid gap-3">
              {Object.entries(switches).map(([key, sw]) => {
                const enabled = sw.enabled
                const meta = SWITCH_METADATA[key] || { title: key, desc: sw.description || 'Tính năng an toàn hệ thống' }
                const isWorking = updating === key

                return (
                  <div
                    key={key}
                    className={cn(
                      'flex flex-col gap-2.5 p-3.5 rounded-xl border transition-colors',
                      enabled ? 'border-line bg-card' : 'border-amber-300 bg-amber-50/30'
                    )}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className={cn('size-2 rounded-full', enabled ? 'bg-ok' : 'bg-line-2')} />
                          <b className="text-[14px] text-ink">{meta.title}</b>
                          <span className="font-mono text-[11px] text-muted px-1.5 py-0.2 bg-soft rounded border border-line">
                            {key}
                          </span>
                        </div>
                        <p className="m-0 mt-1 text-[12.5px] text-muted leading-relaxed">
                          {sw.description || meta.desc}
                        </p>
                      </div>

                      <button
                        type="button"
                        disabled={isWorking}
                        onClick={() => startToggle(key, enabled)}
                        className={cn(
                          'shrink-0 flex items-center gap-1.5 px-3 py-1.5 rounded-lg font-semibold text-[12px] transition-all cursor-pointer border',
                          enabled
                            ? 'bg-ok-soft text-ok border-ok/40 hover:bg-ok/20'
                            : 'bg-soft text-muted border-line hover:text-ink hover:bg-soft-2'
                        )}
                      >
                        <Power className="size-3.5" />
                        {isWorking ? 'Đang đổi...' : enabled ? 'Đang BẬT' : 'Đang TẮT'}
                      </button>
                    </div>

                    {pendingToggle?.key === key && (
                      <form onSubmit={confirmToggle} className="grid gap-2 border-t border-line pt-2.5">
                        <label className="grid gap-1 text-[12px] font-medium text-ink">
                          Lý do {pendingToggle.nextVal ? 'BẬT' : 'TẮT'} chốt an toàn (lưu kiểm toán bất biến):
                          <input
                            className="field text-[12.5px]"
                            value={pendingToggle.reason}
                            onChange={(e) => setPendingToggle({ ...pendingToggle, reason: e.target.value })}
                            required
                            autoFocus
                          />
                        </label>
                        <div className="flex justify-end gap-2">
                          <Button type="button" size="sm" variant="outline" onClick={() => setPendingToggle(null)}>Hủy</Button>
                          <Button type="submit" size="sm" disabled={isWorking}>
                            Xác nhận {pendingToggle.nextVal ? 'BẬT' : 'TẮT'}
                          </Button>
                        </div>
                      </form>
                    )}
                  </div>
                )
              })}
            </div>
          )}

          {/* Audit Trail Accordion */}
          {auditTrail.length > 0 && (
            <div className="rounded-xl border border-line bg-paper p-3 mt-4">
              <span className="font-semibold text-ink text-[12.5px] flex items-center gap-1.5 mb-2">
                <History className="size-3.5 text-muted" /> Nhật ký kiểm toán chốt an toàn gần nhất (Append-Only Audit Trail):
              </span>
              <div className="space-y-1.5 max-h-36 overflow-y-auto pr-1">
                {auditTrail.slice(-5).reverse().map((at, i) => (
                  <div key={i} className="text-[11.5px] font-mono text-muted bg-card p-1.5 rounded border border-line flex items-center justify-between">
                    <span>
                      <b>{at.action}</b> [{at.feature_name}] bởi <i>{at.updated_by}</i>: "{at.reason}"
                    </span>
                    <span className="text-[10.5px] text-muted/70 shrink-0 ml-2">
                      {new Date(at.timestamp).toLocaleTimeString('vi-VN')}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end border-t border-line px-5 py-3 bg-paper">
          <Button size="sm" variant="outline" onClick={onClose}>
            Đóng
          </Button>
        </div>
      </div>
    </div>
  )
}
