import { AlertCircle, AlertTriangle, CheckCircle2, Cpu, HeartPulse, ShieldAlert, Stethoscope, TestTube, Workflow, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Button } from '../components/ui/button'
import { ward, type ClsEventRequest, type ClsTriggerResult } from '../lib/ward'
import { cn } from '../lib/utils'

interface Scenario {
  id: string
  title: string
  subtitle: string
  tier: 'TIER_A_CERTIFIED' | 'TIER_C_AI_MODEL'
  modality: 'blood_lab' | 'ecg' | 'imaging'
  icon: typeof TestTube
  color: string
  event: ClsEventRequest
  clinicalImpact: string
}

const SCENARIOS: Scenario[] = [
  {
    id: 'k_62',
    title: 'Tăng Kali Máu Cấp (Kali = 6.2 mmol/L)',
    subtitle: 'Kết quả sinh hóa khẩn từ Khoa Xét nghiệm (LIS Certified Tier A)',
    tier: 'TIER_A_CERTIFIED',
    modality: 'blood_lab',
    icon: TestTube,
    color: 'text-danger bg-danger-soft border-danger/30',
    clinicalImpact: 'Tự động tạm hoãn cữ Spironolactone/ACEi trên MAR; tạo chỉ định ECG khẩn; mở cảnh báo Dược lâm sàng.',
    event: {
      tier: 'TIER_A_CERTIFIED',
      modality: 'blood_lab',
      code: 'K',
      name: 'Kali máu (Potassium)',
      value: 6.2,
      unit: 'mmol/L',
    },
  },
  {
    id: 'ecg_qtc_515',
    title: 'ECG: Đoạn QTc Kéo Dài 515 ms',
    subtitle: 'Thăm dò chức năng điện tim phòng hồi sức (RIS / ECG Certified Tier A)',
    tier: 'TIER_A_CERTIFIED',
    modality: 'ecg',
    icon: HeartPulse,
    color: 'text-warn bg-warn-soft border-warn/30',
    clinicalImpact: 'Phanh an toàn DDI chặn ngay kháng sinh Levofloxacin/Moxifloxacin (nguy cơ Xoắn đỉnh); gợi ý chuyển kháng sinh nhóm Beta-lactam.',
    event: {
      tier: 'TIER_A_CERTIFIED',
      modality: 'ecg',
      code: 'ECG_QTC',
      name: 'Đoạn QTc điện tim',
      value: 515,
      unit: 'ms',
    },
  },
  {
    id: 'cxr_free_air',
    title: 'X-quang Ngực: Liềm Hơi Dưới Hoành',
    subtitle: 'Chẩn đoán hình ảnh khẩn phát hiện biến cố thủng tạng rỗng (Tier A)',
    tier: 'TIER_A_CERTIFIED',
    modality: 'imaging',
    icon: AlertTriangle,
    color: 'text-danger bg-danger-soft border-danger/30',
    clinicalImpact: 'PIVOT Chẩn đoán sang Thủng tạng rỗng cấp cứu Ngoại khoa; rút lại (Retract) phác đồ nội khoa cũ; yêu cầu hội chẩn khẩn Ngoại.',
    event: {
      tier: 'TIER_A_CERTIFIED',
      modality: 'imaging',
      code: 'RAD-CXR-01',
      name: 'X-quang ngực thẳng',
      text_value: 'Hình ảnh liềm hơi tự do dưới vòm hoành 2 bên, nghi thủng tạng rỗng',
    },
  },
  {
    id: 'ai_vision_cxr',
    title: 'AI Vision X-quang: Đông Đặc Nhu Mô Phổi',
    subtitle: 'Mô hình AI thị giác phân tích ảnh X-quang tại giường (Tier C Model)',
    tier: 'TIER_C_AI_MODEL',
    modality: 'imaging',
    icon: Cpu,
    color: 'text-clinical-ai bg-clinical-ai-soft border-clinical-ai/30',
    clinicalImpact: 'Gợi ý từ AI (độ tin cậy 88%): đang chờ Bác sĩ xác nhận trước khi áp dụng chính thức.',
    event: {
      tier: 'TIER_C_AI_MODEL',
      modality: 'imaging',
      code: 'FIND_LUNG_CONSOLIDATION_RIGHT',
      name: 'AI Vision X-quang Phổi',
      data_payload: { probability: 0.88, predicted_finding: 'Đông đặc thùy dưới phổi phải' },
    },
  },
]

export function ClsSimulationModal({
  open,
  onClose,
  cid,
  onSuccess,
  onToast,
}: {
  open: boolean
  onClose: () => void
  cid: string
  onSuccess: (res: ClsTriggerResult) => void
  onToast: (m: string) => void
}) {
  const [selectedId, setSelectedId] = useState<string>('cxr_free_air')
  const [loading, setLoading] = useState<boolean>(false)
  const [err, setErr] = useState<string | null>(null)
  const [result, setResult] = useState<ClsTriggerResult | null>(null)

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape' && !loading) onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, loading, onClose])

  if (!open) return null

  const selected = SCENARIOS.find((s) => s.id === selectedId) || SCENARIOS[0]

  const handleSimulate = async () => {
    setLoading(true)
    setErr(null)
    setResult(null)
    try {
      const res = await ward.postClsEvent(cid, selected.event)
      setResult(res)
      onSuccess(res)
      onToast(`Đã kích hoạt sự kiện: ${selected.event.name} (${res.status})`)
    } catch (e: unknown) {
      setErr((e instanceof Error ? e.message : String(e)) || 'Lỗi khi mô phỏng sự kiện cận lâm sàng')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 animate-in fade-in-50" onClick={(e) => { if (e.target === e.currentTarget && !loading) onClose() }}>
      <div className="w-full max-w-3xl max-h-[90vh] flex flex-col rounded-2xl border border-line bg-card shadow-2xl overflow-hidden">
        {/* Modal Header */}
        <div className="flex items-start justify-between border-b border-line px-5 py-3.5 bg-paper">
          <div>
            <div className="flex items-center gap-2">
              <span className="flex size-7 items-center justify-center rounded-lg bg-indigo-100 text-indigo-700">
                <Workflow className="size-4" />
              </span>
              <h3 className="m-0 font-display text-[17px] font-bold text-ink">
                Giả lập Kết quả Cận lâm sàng Mới (Chế độ Huấn luyện)
              </h3>
            </div>
            <p className="m-0 mt-1 text-[12.5px] text-muted">
              Mô phỏng khi Khoa XN/CĐHA trả kết quả mới: hệ thống tự động cập nhật chẩn đoán, y lệnh, lịch MAR và cảnh báo an toàn.
            </p>
          </div>
          <button type="button" onClick={onClose} className="ghost p-1 text-muted hover:text-ink" aria-label="Đóng">
            <X className="size-4" />
          </button>
        </div>

        {/* Modal Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {err && (
            <div className="rounded-xl border border-danger/40 bg-danger-soft p-3 text-[13px] text-danger flex items-start gap-2">
              <AlertCircle className="size-4 shrink-0 mt-0.5" />
              <span>{err}</span>
            </div>
          )}

          {/* Scenario Picker */}
          <div>
            <label className="text-[13px] font-semibold text-ink block mb-2">
              Chọn kịch bản cận lâm sàng trả về từ hệ thống bệnh viện:
            </label>
            <div className="grid gap-2.5 sm:grid-cols-2">
              {SCENARIOS.map((s) => {
                const Icon = s.icon
                const isPicked = s.id === selectedId
                return (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => { setSelectedId(s.id); setResult(null) }}
                    className={cn(
                      'flex items-start gap-3 p-3 rounded-xl border text-left transition-all',
                      isPicked
                        ? 'border-indigo-500 bg-indigo-50/50 ring-2 ring-indigo-500/20 shadow-sm'
                        : 'border-line bg-paper hover:border-line-2'
                    )}
                  >
                    <span className={cn('flex size-8 shrink-0 items-center justify-center rounded-lg border', s.color)}>
                      <Icon className="size-4.5" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <b className="text-[13.5px] text-ink block truncate">{s.title}</b>
                      <span className="text-[11.5px] text-muted block line-clamp-1 mt-0.5">{s.subtitle}</span>
                      <span className="inline-block mt-1 font-mono text-[10.5px] px-1.5 py-0.2 rounded bg-card border border-line text-muted">
                        {s.tier === 'TIER_A_CERTIFIED' ? 'Kết quả chính thức Khoa XN/CĐHA' : 'Gợi ý AI hỗ trợ đọc ảnh'}
                      </span>
                    </div>
                  </button>
                )
              })}
            </div>
          </div>

          {/* Scenario Details Box */}
          <div className="rounded-xl border border-clinical-ai/30 bg-clinical-ai-soft/50 p-3.5 text-[13px]">
            <b className="text-clinical-ai flex items-center gap-1.5 font-bold mb-1">
              <Stethoscope className="size-4 text-clinical-ai" /> Tác động phân bổ lâm sàng (Deterministic 5-Way Fan-Out):
            </b>
            <p className="m-0 text-ink leading-relaxed">
              {selected.clinicalImpact}
            </p>
          </div>

          {/* Results Display */}
          {result && (
            <div className="rounded-xl border border-line bg-card p-4 space-y-3 shadow-xs">
              <div className="flex items-center justify-between border-b border-line pb-2">
                <span className="font-bold text-[13.5px] text-ink flex items-center gap-1.5">
                  <CheckCircle2 className="size-4 text-ok" /> Kết quả xử lý sự kiện:
                </span>
                <span className={cn(
                  'rounded-full px-2 py-0.5 text-[11px] font-bold font-mono',
                  result.status === 'SUCCESS_COMMITTED' ? 'bg-ok-soft text-ok' :
                  result.status === 'PENDING_CLINICIAN_CONFIRM' ? 'bg-warn-soft text-warn' : 'bg-soft text-ink'
                )}>
                  {result.status}
                </span>
              </div>

              {result.safety_alerts && result.safety_alerts.length > 0 && (
                <div className="space-y-1.5">
                  <span className="text-[12px] font-semibold text-danger block">Cảnh báo an toàn kích hoạt:</span>
                  {result.safety_alerts.map((al: { message?: string; title?: string }, i: number) => (
                    <div key={i} className="text-[12.5px] bg-danger-soft text-danger p-2 rounded-lg border border-danger/30 flex items-start gap-1.5">
                      <ShieldAlert className="size-3.5 shrink-0 mt-0.5 text-danger" />
                      <span>{al.message || al.title}</span>
                    </div>
                  ))}
                </div>
              )}

              {result.order_diffs && result.order_diffs.length > 0 && (
                <div>
                  <span className="text-[12px] font-semibold text-ink block mb-1">Thay đổi phác đồ đề xuất (Order Diffs):</span>
                  <ul className="m-0 pl-4 text-[12.5px] text-ink-2 space-y-0.5">
                    {result.order_diffs.map((od: { action?: string; drug?: string; proposed_change?: string; reason?: string }, i: number) => (
                      <li key={i}>
                        <b>{od.action}</b>: {od.drug} {od.proposed_change && `(${od.proposed_change})`} — <span className="text-muted">{od.reason}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {result.nursing_mar_diffs && result.nursing_mar_diffs.length > 0 && (
                <div className="rounded-lg bg-warn-soft/70 border border-warn/30 p-2.5 text-[12.5px] text-ink">
                  <b className="block text-warn mb-1">Chỉ thị Điều dưỡng MAR (Đích 2):</b>
                  {result.nursing_mar_diffs.map((md: { instruction_type?: string; reason?: string }, i: number) => (
                    <p key={i} className="m-0 leading-snug">
                      • <b>{md.instruction_type}</b>: {md.reason}
                    </p>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Modal Footer */}
        <div className="flex items-center justify-between border-t border-line px-5 py-3 bg-paper">
          <Button variant="outline" size="sm" onClick={onClose}>
            Đóng
          </Button>
          <Button
            size="sm"
            className="bg-clinical-ai hover:opacity-90 text-white font-medium"
            disabled={loading}
            onClick={handleSimulate}
          >
            {loading ? 'Đang phân tích...' : 'Kích Hoạt Sự Kiện Này ▸'}
          </Button>
        </div>
      </div>
    </div>
  )
}
