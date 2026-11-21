// Client cho backend/app/presentation/ward_api.py: hồ sơ ca minh họa, phiếu y lệnh, kế hoạch điều dưỡng.
// Không lưu gì xuống trình duyệt: mọi trạng thái nằm ở backend (bộ nhớ, dữ liệu minh họa).
import { ApiError, type CareNote, type Diagnosis } from './api'
import type { RoleKey } from './roles'

const BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '') + '/api/v1/ward'

// known=false: mã không có trong danh mục ICD-10 của kho tri thức, title lấy từ hồ sơ
export type Dx = { icd10: string; primary?: boolean; title: string; known?: boolean }
export type OrderSummary = {
  status: SheetStatus; lines: number; blocked: number; warnings: number
  confirmed: Record<RoleKey, number>; fullyConfirmed: number
}
export type CaseHead = {
  id: string; patientId: string; dischargedAt?: string | null; label: string; room: string; bed: string; sex: string; age: number; treatmentDay: number; admittedAt: string
  allergies: string[]; diagnoses: Dx[]
}
export type CaseListItem = CaseHead & { orders: OrderSummary; mode: 'pathway' | 'manual'; plan: 'saved' | 'none'; openRequests: number }

export type Vital = { key: string; label: string; value: number; unit: string; ref: string; flag: 'normal' | 'abnormal' }
export type Lab = { loinc: string; name: string; value: number; unit: string; min: number | null; max: number | null; flag: 'high' | 'low' | 'normal'; previous: number | null; note: string }
export type Curb65 = { score: number; items: { code: string; label: string; hit: boolean }[]; sources: string[] }
export type StepDown = { met: boolean; items: { label: string; ok: boolean }[]; sources: string[] }
export type Assessment = { curb65?: Curb65; stepDown?: StepDown }
export type CaseRecord = CaseHead & {
  chiefComplaint: string; history: string; homeMeds: string[]; nursing: { braden?: number; morse?: number }
  vitals: Vital[]; vitalsSource: string; labs: Lab[]; labsSource: string; assessment: Assessment
  sources: Record<string, SourceBrief>
}

export type SheetStatus = 'draft' | 'official' | 'degraded'
export type Finding = { level: 'block' | 'warning' | 'info'; kind: string; severity: string; title: string; text: string; action: string; sources: string[] }
export type Note = { text: string; sources: string[] }
export type Comment = { role: RoleKey; text: string; rev: number; n: number; at: string }
export type LineKind = 'drug' | 'lab' | 'monitor' | 'other'
export type OrderLine = {
  id: string; kind: LineKind; origin: 'ai' | 'doctor' | 'nurse_request'; rev: number
  drug: string; ingredient: string; dose: string; route: string; frequency: string; duration: string; text: string; reason: string
  highAlert: boolean; sources: string[]; dataRead: string[]; notes: Note[]
  safety: { status: 'ok' | 'warning' | 'blocked'; findings: Finding[]; nurseNotes: Note[] }
  confirm: Record<RoleKey, string | null>; edited: boolean  // mã người dùng đã xác nhận ở từng vai
  history: { rev: number; at: string; reason: string; changes: Record<string, { from: string; to: string }> }[]
  comments: Comment[]; removed: boolean; removeReason: string; safetyChanged: boolean
}
export type SourceBrief = { id: string; title: string; ref?: string; issuer?: string; year?: number; scope?: string; access?: string; known: boolean }
export type NurseRequest = { id: string; text: string; status: 'open' | 'accepted' | 'dismissed'; at: string; lineId: string | null; authority: Authority }
export type Sheet = {
  caseId: string; version: number; status: SheetStatus; mode: 'pathway' | 'manual'; degradedReason: string
  pathway: { id: string; title: string; day: number; phase: string; goals: string[]; sources: string[] } | null
  lines: OrderLine[]; homeMedsOutside: string[]; officialAt: string | null; wasOfficial: boolean; assessment: Assessment
  summary: OrderSummary; requests: NurseRequest[]; sources: Record<string, SourceBrief>
}
export type LineFields = Pick<OrderLine, 'kind' | 'drug' | 'dose' | 'route' | 'frequency' | 'duration' | 'text' | 'reason'>

export type Authority = { authority: 'AUTONOMOUS' | 'ORDER_REQUIRED'; matched: string[] }
export type PlanItem = {
  id: string; code: string; name: string; nameEn: string; evidence: string
  noc: { code: string; name: string; target: number; time: string }[]
  nic: { code: string; name: string; acts: { text: string; custom: boolean }[] }[]
}
export type Plan = { diagnoses: PlanItem[]; custom: string[]; reviewed: boolean; version: number; savedAt: string; orderVersion: number }
export type CarePlanState = {
  locked: boolean; lockReason: string; plan: Plan | null; stale: boolean; approval: string
  suggestions: { facts: { label: string; risk: boolean }[]; diagnoses: Diagnosis[]; contexts: string[]
    fromOrders: { lineId: string; order: string; text: string; sources: string[] }[]; sources: string[] } | null
  requests: NurseRequest[]; comments: { role: RoleKey; text: string; at: string; planVersion: number | null }[]
  moved?: string[]
}
// Lịch sử thao tác (PRD F10): sự kiện từ Event Store chỉ ghi thêm. Payload chỉ có mã, số đếm, trạng thái.
export type ActivityEvent = { id: string; at: string; type: string; aggregate: string; actorRole: string; payload: Record<string, unknown> }

// Cây kế hoạch chăm sóc CP03 (/api/v1/care-plans): tham khảo, chưa đối chiếu với sách
export type Cp03Procedure = { id: string; ten: string; chuyen_khoa: string; so_hoa: string; thu_muc: string; trang_tu: string; trang_den: string; tai_lieu: string }
export type Cp03Tree = {
  quy_trinh: Cp03Procedure; chan_doan_count: number
  chan_doan: { id: string; ten_chan_doan: string; lien_quan: string; ma_nanda: string; ten_nanda_en: string; trang: string
    muc_tieu: { id: string; muc_tieu: string; trang: string
      nhom_can_thiep: { id: string; ten_nhom: string; ma_nic: string; hanh_dong: { id: string; hanh_dong: string; ly_do: string; trang: string }[] }[]
      luong_gia: { id: string; ket_qua: string; ma_noc: string; trang: string }[] }[] }[]
}

export type PlanPayload = {
  diagnoses: { id: string; evidence?: string; noc: { code: string; target: number; time: string }[]; nic: { code: string; acts: string[] }[] }[]
  custom: string[]; reviewed: boolean
}

// Vai đang thao tác chỉ dùng để chọn token. Backend lấy danh tính và vai từ token đã ký, không từ body.
// Token cấp bằng scripts/security/issue_dev_token.py, đặt trong frontend/.env.local (VITE_WARD_TOKEN_<VAI>),
// chỉ dùng khi SSO chưa liên kết; giữ trong bộ nhớ trang, không lưu xuống trình duyệt.
let actingRole: RoleKey = 'nurse'
export const getActingRole = () => actingRole
export const setActingRole = (role: RoleKey) => { actingRole = role }
const tokenFor = (role: RoleKey): string | undefined => import.meta.env[`VITE_WARD_TOKEN_${role.toUpperCase()}`]
// Token của vai đang thao tác (nếu có), dùng chung cho mọi API cần biết vai: ward, chatbox điều dưỡng (RBAC kho tri thức)
export const setAuth = (headers: Headers) => { const t = tokenFor(actingRole); if (t) headers.set('Authorization', `Bearer ${t}`) }

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (init.body) headers.set('Content-Type', 'application/json')
  setAuth(headers)
  const res = await fetch(`${BASE}${path}`, { ...init, headers, cache: 'no-store', credentials: 'omit' })
  if (!res.ok) {
    const detail = await res.json().then((j) => (typeof j.detail === 'string' ? j.detail : 'Yêu cầu không hợp lệ')).catch(() => res.statusText)
    throw new ApiError(res.status, detail)
  }
  return res.json() as Promise<T>
}
const post = <T,>(path: string, body: unknown) => call<T>(path, { method: 'POST', body: JSON.stringify(body) })
const p = (cid: string) => `/patients/${encodeURIComponent(cid)}`

export const ward = {
  patients: () => call<CaseListItem[]>('/patients'),
  record: (cid: string) => call<CaseRecord>(p(cid)),
  orders: (cid: string) => call<Sheet>(`${p(cid)}/orders`),
  addLine: (cid: string, line: LineFields) => post<Sheet>(`${p(cid)}/orders/lines`, { line }),
  editLine: (cid: string, lid: string, changes: Partial<LineFields>, reason: string) =>
    post<Sheet>(`${p(cid)}/orders/lines/${lid}/edit`, { changes, reason }),
  removeLine: (cid: string, lid: string, reason: string) => post<Sheet>(`${p(cid)}/orders/lines/${lid}/remove`, { reason }),
  confirm: (cid: string, lid: string, value = true) => post<Sheet>(`${p(cid)}/orders/lines/${lid}/confirm`, { value }),
  comment: (cid: string, lid: string, text: string) => post<Sheet>(`${p(cid)}/orders/lines/${lid}/comment`, { text }),
  fhir: (cid: string) => call<Record<string, unknown>>(`${p(cid)}/orders/export/fhir`),
  printed: (cid: string) => post<{ ok: boolean }>(`${p(cid)}/orders/export/print`, {}),
  careplan: (cid: string) => call<CarePlanState>(`${p(cid)}/careplan`),
  savePlan: (cid: string, plan: PlanPayload) => post<CarePlanState>(`${p(cid)}/careplan`, { plan }),
  commentPlan: (cid: string, text: string) => post<CarePlanState>(`${p(cid)}/careplan/comment`, { text }),
  request: (cid: string, text: string) => post<CarePlanState>(`${p(cid)}/requests`, { text }),
  resolve: (cid: string, rid: string, accept: boolean) => post<Sheet>(`${p(cid)}/requests/${rid}/resolve`, { accept }),
  classify: (text: string) => post<Authority>('/classify', { text }),
  viewed: (cid: string) => post<{ ok: boolean }>(`${p(cid)}/viewed`, {}),
  activity: (cid: string) => call<ActivityEvent[]>(`${p(cid)}/activity`),
  note: (cid: string) => call<{ note: CareNote; headline: string }>(`${p(cid)}/note`),
  reset: () => post<{ ok: boolean }>('/reset', {}),
}

export const ROLE_ORDER: RoleKey[] = ['doctor_order', 'doctor_drug', 'nurse']
export const STATUS_LABEL: Record<SheetStatus, string> = { draft: 'Bản nháp', official: 'Chính thức', degraded: 'Bác sĩ tự kê' }
export const KIND_LABEL: Record<LineKind, string> = { drug: 'Thuốc', lab: 'Xét nghiệm', monitor: 'Theo dõi', other: 'Khác' }

// Cây NANDA-I · NOC · NIC của CP03 (backend/app/presentation/api_v1/routers/care_plans_router.py)
const CP_BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '') + '/api/v1/care-plans'
async function cp<T>(path: string): Promise<T> {
  const res = await fetch(`${CP_BASE}${path}`, { cache: 'no-store', credentials: 'omit' })
  if (!res.ok) throw new ApiError(res.status, 'Không tải được quy trình CP03')
  return res.json() as Promise<T>
}
export const cp03 = {
  list: () => cp<{ procedures: Cp03Procedure[] }>('').then((r) => r.procedures.filter((x) => x.so_hoa !== 'chua' && x.thu_muc)),
  tree: (id: string) => cp<Cp03Tree>(`/${encodeURIComponent(id)}`),
}
// Gợi ý quy trình CP03 gần nhất theo mã ICD-10 chính. Điều dưỡng tự chọn lại nếu không phù hợp.
export const CP03_BY_ICD: Record<string, string> = { 'J44.1': 'qt01', 'I50.9': 'qt03', 'I21.9': 'qt03', 'I20.0': 'qt04' }
