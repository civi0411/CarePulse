// Client cho chatbox trợ lý dược sĩ (core/pharmacist): POST /api/v1/pharmacist/chat/ask. Dùng ở vai "Bác sĩ · kiểm định thuốc".
// Chép từ Vinmec_AI_assistant/FE/src/lib/aiService.ts. Nội dung chỉ đi trong thân request, không lưu hội thoại.
import { ApiError } from './api'

const ROOT = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '')
const BASE = ROOT + '/api/v1/pharmacist'

// Link máy chủ trả về dạng tương đối "/api/..." (vd bản lưu PDF mở theo trang): ghép gốc API như các request khác
export const apiHref = (url: string) => (url.startsWith('/api/') ? ROOT + url : url)

export type PharmSource = {
  n: number; source_id: string; title: string; section: string; page: number | null; url: string
  license?: string | null; retrieved_at?: string | null; published_date?: string | null
  // Câu trong đoạn nguồn khớp nhất với ý trích nguồn này (reranker, không dùng LLM)
  evidence?: { sentence: string; score: number; weak: boolean; url?: string }[]
  // Link trang gốc kèm text fragment để trình duyệt tô sáng câu căn cứ (PDF: mở đúng trang)
  evidence_url?: string
}
export type PharmPassage = PharmSource & { excerpt: string; score: number; lang: string }

// Câu căn cứ cho một lần trích [n] trong câu trả lời, theo đúng thứ tự xuất hiện. passage: câu khớp nhất trong đoạn
// nguồn với chính ý đứng trước [n] (reranker); table: dòng tra bảng (luật cố định); null: không tìm được câu nào.
export type Citation = {
  n: number; claim: string; kind: 'passage' | 'table' | null; sentence: string | null
  score: number | null; weak: boolean; url: string | null
}

// Một cặp trong danh mục tương tác thuốc chống chỉ định (QĐ 5948/QĐ-BYT, Bảng 3.1)
export type ContraPair = { stt: number; a: string; b: string; mechanism: string; consequence: string; management: string }
export type Interaction = { part_a: string; part_b: string; level: 'Major' | 'Moderate' | 'Minor' | 'Unknown'; level_vi: string; url: string }
export type RenalRow = { name: string; route: string; usual: string; clcr_50_90: string; clcr_10_50: string; clcr_lt10: string; page: number }
export type BhytRow = {
  stt: number; name: string; group: string; page: number; routes: { route: string; tiers: boolean[] | null }[]
  has_condition: boolean; tier_uncertain: boolean
}

export type PharmReply = {
  answer: string | null; ok: boolean; llm_used: boolean
  // Vì sao câu trả lời của LLM bị bỏ (ok=false): sai trích dẫn, bị cắt, từ chối, có chữ ngoài tiếng Việt
  reason?: 'citations' | 'truncated' | 'refusal' | 'foreign_script' | null
  citations?: Citation[]
  drugs: { key: string; vi: string }[]
  contraindications?: { source_id: string; doc_title: string; url: string; note: string; pairs: ContraPair[] } | null
  interactions: Interaction[]
  renal: {
    url: string; doc_title: string; note: string; kidney: { kind: 'clcr' | 'egfr'; value: number } | null
    band: 'clcr_50_90' | 'clcr_10_50' | 'clcr_lt10' | null; band_label: string | null; rows: RenalRow[]
  } | null
  bhyt?: {
    // view_url: bản PDF lưu trên máy chủ, mở được tới trang bằng "#page=N" (null nếu máy chủ chưa có tệp)
    doc_title: string; url: string; pdf_url?: string; view_url?: string | null; note: string; tiers: string[]
    rows: BhytRow[]; not_found: { key: string; vi: string }[]
  } | null
  sources: PharmSource[]
  passages: PharmPassage[]
  unverified: { segment: string; values: string[] }[]
  verify_with: { source_id: string; title: string; sections: string; url: string }[]
}

// Dòng cuối là câu hỏi, các dòng trước là y lệnh dán vào (Shift+Enter để xuống dòng).
// Bản chép từ HIS gần như không xuống dòng (các thuốc nối bằng dấu cách, mỗi thuốc kết thúc bằng giờ dùng "08:00" hoặc
// ngày ngưng "19/11/2026"), nên câu hỏi gõ tiếp ở cuối dính vào y lệnh. Dòng cuối dài hơn một câu hỏi thì lấy phần sau
// mốc giờ/ngày cuối cùng làm câu hỏi.
const QUESTION_GUESS_MAX = 500
const AFTER_LAST_TIME = /^(.*(?:\b\d{1,2}:\d{2}|\b\d{1,2}\/\d{1,2}\/\d{4}))\s+(\S.*)$/s

export function splitOrderAndQuestion(text: string): { question: string; order: string } {
  const lines = text.split('\n').map((l) => l.trim()).filter(Boolean)
  const last = lines.at(-1) ?? ''
  const m = last.length > QUESTION_GUESS_MAX ? AFTER_LAST_TIME.exec(last) : null
  if (m && m[2].length <= QUESTION_GUESS_MAX && /\p{L}/u.test(m[2])) {
    return { question: m[2], order: [...lines.slice(0, -1), m[1]].join('\n') }
  }
  return { question: last, order: lines.slice(0, -1).join('\n') }
}

// Giới hạn của pharmacist_router.py. Kiểm trước khi gửi: lỗi 422 của FastAPI chỉ hiện được "HTTP 422".
const MAX_QUESTION = 2000, MAX_ORDER = 8000
const n = (x: number) => x.toLocaleString('vi-VN')

export async function askPharmacist(question: string, order: string, signal?: AbortSignal): Promise<PharmReply> {
  if (question.length > MAX_QUESTION) {
    throw new ApiError(422, `Dòng cuối được hiểu là câu hỏi nhưng dài ${n(question.length)} ký tự (tối đa ${n(MAX_QUESTION)}). `
      + 'Dán y lệnh xong, bấm Shift+Enter xuống dòng rồi mới gõ câu hỏi.')
  }
  if (order.length > MAX_ORDER) {
    throw new ApiError(422, `Y lệnh dài ${n(order.length)} ký tự (tối đa ${n(MAX_ORDER)}). Bỏ bớt dòng không cần soát rồi gửi lại.`)
  }
  const res = await fetch(`${BASE}/chat/ask`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question, order }),
    cache: 'no-store', credentials: 'omit', signal,
  })
  if (!res.ok) {
    // 503: kho tri thức chưa sẵn sàng (detail là object, Safe Mode); 502: lỗi xử lý (detail là chuỗi)
    const detail = await res.json().then((j) => (typeof j.detail === 'string' ? j.detail : j.detail?.detail)).catch(() => null)
    throw new ApiError(res.status, detail || `HTTP ${res.status}`)
  }
  return res.json() as Promise<PharmReply>
}
