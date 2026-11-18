// Thanh ngữ cảnh ngay trên ô nhập: ca đang gắn + lối tắt chức năng theo vai. Mọi lối tắt chỉ là một câu gửi vào chat,
// đi qua cùng đường ống (ẩn định danh → phân loại → công cụ) như khi người dùng tự gõ.
import { AlertOctagon, FileText, X } from 'lucide-react'
import type { Example, RoleKey } from '../lib/roles'
import type { CaseListItem } from '../lib/ward'

const ACTIONS: Record<RoleKey, Example[]> = {
  doctor_order: [
    { n: 3, title: 'Soạn y lệnh nháp', desc: 'Từ phác đồ, mỗi dòng có lý do, nguồn, cảnh báo.', example: 'Soạn y lệnh nháp' },
    { n: 3, title: 'Soát an toàn thuốc', desc: 'Dị ứng, tương tác, chỉnh liều theo eGFR.', example: 'Soát an toàn thuốc' },
    { n: 1, title: 'Tóm tắt ca', desc: 'Sinh hiệu, xét nghiệm, CURB-65.', example: 'Tóm tắt ca' },
  ],
  doctor_drug: [
    { n: 3, title: 'Soát an toàn thuốc', desc: 'Luật cố định, không dùng mô hình ngôn ngữ.', example: 'Soát an toàn thuốc' },
    { n: 3, title: 'Kiểm định phiếu y lệnh', desc: 'Góp ý và xác nhận từng dòng.', example: 'Mở phiếu y lệnh' },
    { n: 1, title: 'Tóm tắt ca', desc: 'Chức năng thận, dị ứng, thuốc đang dùng.', example: 'Tóm tắt ca' },
  ],
  nurse: [
    { n: 3, title: 'Phiếu y lệnh', desc: 'Góp ý khả năng thực hiện, xác nhận.', example: 'Mở phiếu y lệnh' },
    { n: 2, title: 'Lập kế hoạch chăm sóc', desc: 'NANDA-I · NOC · NIC từ y lệnh chính thức.', example: 'Lập kế hoạch chăm sóc' },
    { n: 2, title: 'Ghi phiếu chăm sóc', desc: 'Nháp theo mẫu 09/BV-01.', example: 'Ghi phiếu chăm sóc' },
    { n: 1, title: 'Tóm tắt ca', desc: 'Sinh hiệu, xét nghiệm, thang điểm.', example: 'Tóm tắt ca' },
  ],
}
export const caseActions = (r: RoleKey) => ACTIONS[r]
export const CASE_PLACEHOLDER = 'Hỏi về ca này: soạn y lệnh, soát thuốc, kế hoạch, phiếu chăm sóc… hoặc tra quy trình'

export function ContextBar({ c, role, showActions, onAsk, onClear }: {
  c: CaseListItem; role: RoleKey; showActions: boolean; onAsk: (q: string) => void; onClear: () => void
}) {
  const dx = c.diagnoses.find((d) => d.primary) ?? c.diagnoses[0]
  return (
    <div className="mb-2 grid gap-1.5">
      <div className="flex flex-wrap items-center gap-1.5 text-[13px]">
        <span className="inline-flex min-w-0 max-w-full items-center gap-1.5 rounded-full border border-line-2 bg-card py-1 pr-1 pl-2.5">
          <FileText className="size-3.5 shrink-0 text-muted" aria-hidden />
          <span className="truncate"><b>{c.label}</b> · {c.room} {c.bed} · <span className="code">{dx.icd10}</span> · N{c.treatmentDay}</span>
          {c.allergies.length > 0 && <span className="inline-flex shrink-0 items-center gap-0.5 rounded-full bg-danger-soft px-1.5 font-semibold text-danger"><AlertOctagon className="size-3" aria-hidden />{c.allergies.join(', ')}</span>}
          <button type="button" onClick={onClear} aria-label="Bỏ ngữ cảnh ca" title="Bỏ ngữ cảnh ca" className="grid size-5 shrink-0 cursor-pointer place-items-center rounded-full text-muted hover:bg-soft hover:text-ink"><X className="size-3.5" /></button>
        </span>
        <span className="text-[12px] text-muted">Ngữ cảnh đang gắn · chỉ gửi mã ca</span>
      </div>
      {showActions && (
        <div className="flex gap-1.5 overflow-x-auto pb-0.5">
          {ACTIONS[role].map((a) => <button key={a.example} type="button" className="chip flex-none !py-1 text-[13px]" data-mod={a.n} onClick={() => onAsk(a.example)}>{a.title}</button>)}
        </div>
      )}
    </div>
  )
}
