// Lịch sử thao tác theo hồ sơ (PRD F10).
// - Thao tác trên hồ sơ (mở hồ sơ, xác nhận, sửa, góp ý, lưu kế hoạch, xuất phiếu…) lấy từ Event Store của backend:
//   chỉ ghi thêm, payload chỉ có mã, số đếm, trạng thái. Không có nội dung góp ý hay lý do sửa.
// - Lượt hỏi trợ lý theo ca chỉ giữ trong RAM của tab (máy chủ không ghi mã ca vào nhật ký chat, Bất biến PRD 3):
//   chỉ ghi loại công cụ đã dùng, không ghi câu hỏi. Tải lại trang là mất.
import type { ActivityEvent } from './ward'

export type ActivityGroup = 'record' | 'orders' | 'plan' | 'chat' | 'system'
export type ActivityItem = { id: string; at: string; group: ActivityGroup; title: string; actor: string; session?: boolean }

export const ACTOR_LABEL: Record<string, string> = {
  attending_physician: 'Bác sĩ',
  clinical_pharmacist: 'Dược sĩ lâm sàng',
  drug_reviewing_physician: 'Dược sĩ lâm sàng',
  charge_nurse: 'Điều dưỡng',
  system: 'Hệ thống',
}
const SAFETY: Record<string, string> = { ok: 'đã soát, không vấn đề', warning: 'có cảnh báo', blocked: 'bị luật an toàn chặn' }
const KIND: Record<string, string> = { drug: 'thuốc', lab: 'xét nghiệm', monitor: 'theo dõi', other: 'khác' }

const str = (v: unknown) => (v === undefined || v === null ? '' : String(v))

export function describe(e: ActivityEvent): ActivityItem {
  const p = e.payload
  const line = str(p.lineId)
  const base = { id: e.id, at: e.at, actor: ACTOR_LABEL[e.actorRole] ?? e.actorRole }
  switch (e.type) {
    case 'case_record.viewed': return { ...base, group: 'record', title: 'Mở hồ sơ' }
    case 'case.demo_reset': return { ...base, group: 'system', title: 'Nạp lại hồ sơ gốc từ data/patients (các thao tác trước mốc này không còn hiệu lực)' }
    case 'order_line.confirmed': return { ...base, group: 'orders', title: `Xác nhận dòng ${line} (bản dòng ${str(p.rev)})` }
    case 'order_line.unconfirmed': return { ...base, group: 'orders', title: `Bỏ xác nhận dòng ${line}` }
    case 'order_line.edited': {
      const fields = Array.isArray(p.fields) ? (p.fields as string[]).join(', ') : ''
      return { ...base, group: 'orders', title: `Sửa dòng ${line} → bản ${str(p.rev)}${fields ? ` (${fields})` : ''} · ${SAFETY[str(p.safety)] ?? str(p.safety)}` }
    }
    case 'order_line.added': return { ...base, group: 'orders', title: `Thêm dòng ${line} (${KIND[str(p.kind)] ?? str(p.kind)}${p.origin === 'nurse_request' ? ', từ đề nghị điều dưỡng' : ''}) · ${SAFETY[str(p.safety)] ?? str(p.safety)}` }
    case 'order_line.removed': return { ...base, group: 'orders', title: `Bỏ dòng ${line}` }
    case 'order_line.commented': return { ...base, group: 'orders', title: `Góp ý dòng ${line} (lần ${str(p.n)}${e.actorRole === 'charge_nurse' ? '' : ', kèm xác nhận'})` }
    case 'orders.official': return { ...base, group: 'orders', title: `Y lệnh chính thức · bản ${str(p.version)}, ${str(p.lines)} dòng đủ xác nhận` }
    case 'orders.reopened': return { ...base, group: 'orders', title: `Y lệnh mở lại sau khi thay đổi · bản ${str(p.version)}` }
    case 'orders.exported': return { ...base, group: 'orders', title: p.format === 'print' ? `In phiếu y lệnh · bản ${str(p.version)}` : `Xuất FHIR · bản ${str(p.version)}, ${str(p.entries)} mục` }
    case 'care_plan.saved': {
      const n = Array.isArray(p.diagnoses) ? (p.diagnoses as string[]).length : 0
      const moved = Number(p.movedToRequests ?? 0)
      return { ...base, group: 'plan', title: `Lưu kế hoạch điều dưỡng bản ${str(p.version)} · ${n} chẩn đoán NANDA-I${Number(p.custom) ? `, ${str(p.custom)} đầu mục tự viết` : ''}${moved ? `, ${moved} mục chuyển thành đề nghị` : ''}` }
    }
    case 'care_plan.commented': return { ...base, group: 'plan', title: `Bác sĩ góp ý kế hoạch (lần ${str(p.n)})` }
    case 'nursing_request.created': return { ...base, group: 'plan', title: `Đề nghị ${str(p.requestId)} gửi bác sĩ (cần y lệnh)` }
    case 'nursing_request.resolved': return { ...base, group: 'plan', title: `Xử lý đề nghị ${str(p.requestId)}: ${p.status === 'accepted' ? `thêm thành dòng ${str(p.lineId)}` : 'không chỉ định'}` }
    default: return { ...base, group: 'system', title: e.type }
  }
}

// ---- Nhật ký trong phiên (RAM): lượt dùng trợ lý theo ca ----
const session = new Map<string, ActivityItem[]>()
const bus = new EventTarget()
let seq = 0

export function logSession(cid: string, title: string, actor: string) {
  const list = session.get(cid) ?? []
  list.unshift({ id: `s${++seq}`, at: new Date().toISOString(), group: 'chat', title, actor, session: true })
  session.set(cid, list.slice(0, 100))
  bus.dispatchEvent(new CustomEvent('change', { detail: cid }))
}
export const sessionItems = (cid: string) => session.get(cid) ?? []
export function onActivity(fn: (cid: string) => void) {
  const h = (e: Event) => fn((e as CustomEvent<string>).detail)
  bus.addEventListener('change', h)
  return () => bus.removeEventListener('change', h)
}
// Báo các khung lịch sử tải lại (sau thao tác không đi qua phiếu y lệnh, ví dụ lưu kế hoạch, in, xuất FHIR)
export const pingActivity = (cid: string) => bus.dispatchEvent(new CustomEvent('change', { detail: cid }))
export const clearSession = () => { session.clear(); bus.dispatchEvent(new CustomEvent('change', { detail: '*' })) }
