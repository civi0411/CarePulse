// Client cho chatbox trợ lý dược sĩ (core/pharmacist): POST /api/v1/pharmacist/chat/ask. Dùng ở vai "Bác sĩ · kiểm định thuốc".
// Chép từ Vinmec_AI_assistant/FE/src/lib/aiService.ts. Nội dung chỉ đi trong thân request, không lưu hội thoại.
import { ApiError } from './api'

const BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '') + '/api/v1/pharmacist'

export type PharmSource = {
  n: number; source_id: string; title: string; section: string; page: number | null; url: string
  license?: string | null; retrieved_at?: string | null; published_date?: string | null
  // Câu trong đoạn nguồn khớp nhất với ý trích nguồn này (reranker, không dùng LLM)
  evidence?: { sentence: string; score: number; weak: boolean; url?: string }[]
  // Link trang gốc kèm text fragment để trình duyệt tô sáng câu căn cứ (PDF: mở đúng trang)
  evidence_url?: string
}
export type PharmPassage = PharmSource & { excerpt: string; score: number; lang: string }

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
  drugs: { key: string; vi: string }[]
  contraindications?: { source_id: string; doc_title: string; url: string; note: string; pairs: ContraPair[] } | null
  interactions: Interaction[]
  renal: {
    url: string; doc_title: string; note: string; kidney: { kind: 'clcr' | 'egfr'; value: number } | null
    band: 'clcr_50_90' | 'clcr_10_50' | 'clcr_lt10' | null; band_label: string | null; rows: RenalRow[]
  } | null
  bhyt?: {
    doc_title: string; url: string; pdf_url?: string; note: string; tiers: string[]
    rows: BhytRow[]; not_found: { key: string; vi: string }[]
  } | null
  sources: PharmSource[]
  passages: PharmPassage[]
  unverified: { segment: string; values: string[] }[]
  verify_with: { source_id: string; title: string; sections: string; url: string }[]
}

// Dòng cuối là câu hỏi, các dòng trước là y lệnh dán vào (Shift+Enter để xuống dòng).
export function splitOrderAndQuestion(text: string): { question: string; order: string } {
  const lines = text.split('\n').map((l) => l.trim()).filter(Boolean)
  return { question: lines.at(-1) ?? '', order: lines.slice(0, -1).join('\n') }
}

export async function askPharmacist(question: string, order: string, signal?: AbortSignal): Promise<PharmReply> {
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
