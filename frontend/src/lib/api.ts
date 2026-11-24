import { setAuth, type Finding, type SourceBrief } from './ward'
// Client cho backend (backend/app/presentation/nurse_api.py). Nhận luồng sự kiện AG-UI qua SSE.
// Không lưu câu hỏi, câu trả lời hay kế hoạch xuống trình duyệt (localStorage/sessionStorage): đóng tab là mất.
const BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '') + '/api/v1/nurse'

export type Citation = {
  n: number; chunkId: string; sourceId: string; docCode: string; docTitle: string
  version: string; effectiveFrom: string; section: string; page: number
  url?: string // nguồn ngoài CP03 (hỏi đáp y khoa): mở link gốc thay vì ngăn tài liệu
}
export type Noc = { code: string; name: string; default_target: number; default_timeframe: string }
export type Nic = { code: string; name: string; activities: string[] }
export type Diagnosis = {
  id: string; code: string; name: string; nameEn: string; relatedTo: string; process: string; processTitle: string
  page: number; priority: number; approval: string; evidence?: string; noc: Noc[]; nic: Nic[]
}
export type SourceStatus = { key: string; label: string; usedBy: string; linked: boolean; detail: string }

type Base = { messageId: string; module: number | null; moduleName: string | null }
export type Answer = Base & (
  | { kind: 'lookup'; found: true; mode: 'extractive'; groups: { cite: number; points: string[] }[]; citations: Citation[]; followUps: string[] }
  | { kind: 'lookup'; found: false; documentCount: number }
  | { kind: 'care_plan'; facts: { label: string; risk: boolean }[]; diagnoses: Diagnosis[]; related: string[] }
  | { kind: 'not_linked'; source: SourceStatus & { fallback: string } }
  | { kind: 'intro' }
  | { kind: 'out_of_scope' }
  | { kind: 'forbidden' } // hỏi đáp y khoa khi chưa đăng nhập hoặc vai không được đọc kho tri thức nào
  // Bộ định tuyến không chắc chắn: điều dưỡng tự chọn chức năng, câu hỏi (đã ẩn định danh) được gửi lại kèm lựa chọn
  | { kind: 'clarify'; question: string; options: { task: string; label: string }[] }
  | CaseAnswer
)
// Câu trả lời khi đã gắn ngữ cảnh ca: thẻ chức năng (y lệnh, soát thuốc, kế hoạch, phiếu chăm sóc, tóm tắt, chẩn đoán, cận lâm sàng).
export type CaseView = 'orders' | 'safety' | 'plan' | 'note' | 'summary' | 'diagnosis' | 'paraclinical'
export type CaseAnswer = {
  kind: 'case'; view: CaseView; caseId: string; headline: string
  case: { id: string; label: string; room: string; bed: string; sex: string; age: number; treatmentDay: number; allergies: string[]
    diagnoses: { icd10: string; primary?: boolean; title: string; known?: boolean }[] }
  findings?: (Finding & { lineId: string; order: string })[]; homeMedsOutside?: string[]; sources?: Record<string, SourceBrief>
  egfr?: number | null; allergies?: string[]
  note?: CareNote; text?: string
  disposition?: { recommendation: string; severity_tier: string; primary_justification: string }
  primary_diagnosis?: { icd10: string; name_vi: string; probability?: number }
  differential_diagnoses?: { icd10: string; condition_name_vi?: string; score?: number; matching_score?: number }[]
  prerequisite_orders?: {
    workup_orders?: { name: string; priority: string; rationale?: string; pre_medication_mandatory?: boolean }[]
    treatment_orders?: { drug_generic: string; dose?: string; route?: string; frequency?: string }[]
    nursing_orders?: Record<string, string>
  }
  blood_labs?: Record<string, any>
  urinalysis_labs?: Record<string, any>
  microbiology_ast?: {
    organism_name: string
    specimen: string
    colony_count?: string
    antibiotic_name: string
    mic_value?: number
    mic_unit?: string
    interpretation: 'S' | 'I' | 'R'
    guideline_standard?: string
  }[]
  service_requests?: {
    request_id: string
    service_name: string
    modality: string
    priority: string
    clinical_indication?: string
    specimen_source?: string
    status?: string
  }[]
  diagnostic_reports?: {
    report_id: string
    report_title: string
    modality: string
    findings: string
    impression: string
  }[]
}
export type CareNote = {
  form: { title: string; code: string; writer: string; template: string }
  patient: { gender: string; diagnosis: string | null }
  rows: { date: string; time: string; follow: string[]; do: string[]; sign: string }[]
  links: { nanda: string; name: string; nic: string[] }[]; ordersOfficial: boolean; planVersion: number | null
}
export type AgEvent = { type: string; [k: string]: unknown }

// Minh chứng của văn bản (PRD F9): link, bản quyền, ghi chú kiểm tra link. Trường trống là null, không tự điền.
export type DocReference = { id: string; known: boolean; title: string; license: string | null; url: string | null; checked: string | null; year: string | null }
export type DocDetail = {
  code: string; title: string; version: string; effectiveFrom: string; owner: string; approval: string
  provenance?: { link: string | null; scope: string | null; note: string | null; references: DocReference[] }
  sections: { chunkId: string; sourceId: string; heading: string; page: number; text: string }[]
}

export type FeedbackReason = 'wrong_source' | 'missing' | 'outdated' | 'wrong_content' | 'unclear'
export const FEEDBACK_REASONS: { code: FeedbackReason; label: string }[] = [
  { code: 'wrong_source', label: 'Sai nguồn' }, { code: 'missing', label: 'Thiếu ý' }, { code: 'outdated', label: 'Tài liệu cũ' },
  { code: 'wrong_content', label: 'Nội dung sai' }, { code: 'unclear', label: 'Khó hiểu' },
]

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

async function call(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers)
  if (init.body) headers.set('Content-Type', 'application/json')
  setAuth(headers)
  const res = await fetch(`${BASE}${path}`, { ...init, headers, cache: 'no-store', credentials: 'omit' })
  if (!res.ok) {
    const detail = await res.json().then((j) => (typeof j.detail === 'string' ? j.detail : 'Yêu cầu không hợp lệ')).catch(() => res.statusText)
    throw new ApiError(res.status, detail)
  }
  return res
}
const getJSON = async <T,>(path: string) => (await call(path)).json() as Promise<T>

// caseId: ngữ cảnh ca đã gắn (chỉ mã ca, máy chủ tự tra hồ sơ). Không gửi dữ liệu hồ sơ từ trình duyệt.
export async function streamChat(message: string, threadId: string | null, onEvent: (e: AgEvent) => void, signal?: AbortSignal, caseId?: string | null, task?: string) {
  const res = await call('/chat', { method: 'POST', body: JSON.stringify({ message, threadId, caseId: caseId ?? null, task: task ?? null }), signal })
  if (!res.body) throw new ApiError(500, 'Không nhận được luồng trả lời')
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader()
  let buf = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buf += value
    let i: number
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const frame = buf.slice(0, i)
      buf = buf.slice(i + 2)
      const data = frame.split('\n').filter((l) => l.startsWith('data: ')).map((l) => l.slice(6)).join('\n')
      if (data) onEvent(JSON.parse(data) as AgEvent)
    }
  }
}

export const api = {
  status: () => getJSON<{ sources: SourceStatus[] }>('/status'),
  document: (code: string) => getJSON<DocDetail>(`/documents/${encodeURIComponent(code)}`),
  library: () => getJSON<Diagnosis[]>('/library'),
  feedback: (messageId: string, rating: 'up' | 'down', reason?: FeedbackReason) =>
    call('/feedback', { method: 'POST', body: JSON.stringify({ messageId, rating, reason }) }),
}

// Soát an toàn thuốc bằng luật cố định (PRD F5) — backend/app/presentation/main.py POST /api/v1/safety/check.
// Không dùng mô hình ngôn ngữ để quyết định; bác sĩ quyết định cuối.
export type SafetyIssue = {
  type: string; severity?: string; drug_pair?: string[]; mechanism?: string; management?: string
  metric?: string; current_value?: number; threshold?: number; action?: string; recommended_dose?: string
  allergy?: string; message?: string; nursing_task?: string
}
export type SafetyResult = {
  drug_safety: { hard_blocks: SafetyIssue[]; warnings: SafetyIssue[]; safe: boolean }
  allergy_safety: { blocks: SafetyIssue[]; warnings: SafetyIssue[]; safe: boolean }
  is_safe_to_prescribe: boolean
}
export async function checkSafety(body: { proposed_drug: string; active_meds: string[]; egfr: number | null; allergies: string[] }) {
  const base = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '')
  const res = await fetch(`${base}/api/v1/safety/check`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), cache: 'no-store', credentials: 'omit',
  })
  if (!res.ok) throw new ApiError(res.status, 'Không soát được, kiểm tra lại dữ liệu nhập')
  return res.json() as Promise<SafetyResult>
}
