// Hướng dẫn sử dụng: nút vịt "?" → hộp hướng dẫn ngắn. Không bắt đọc: bấm vào bước nào thì app tự làm bước đó
// ngay trong chat (gõ câu hỏi, mở nguồn, gắn ca), kèm một dòng chú thích trên ô nhập.
import { BookOpenCheck, ClipboardList, FileText, Keyboard, Link2, Play, UserRoundPlus, X } from 'lucide-react'
import { useEffect, useRef } from 'react'
import { Duck } from '../components/Decor'
import { Button } from '../components/ui/button'
import { cn } from '../lib/utils'

export type Demo = { key: string; title: string; desc: string; question: string; caseId?: string; icon: typeof FileText; mod: 1 | 2 | 3; after: string }
export type TourKey = 'ask' | 'source' | 'case'
export type CoachState = { mod: 1 | 2 | 3; title: string; text: string; n?: number; total?: number; done?: boolean }

export const DEMOS: Demo[] = [
  { key: 'lookup', mod: 1, icon: BookOpenCheck, title: 'Tra cứu quy trình', desc: 'Câu trả lời trích từ tài liệu, có số nguồn.',
    question: 'Thứ tự mặc đồ phòng hộ khi vào buồng cách ly không khí là gì?',
    after: 'Bấm số nguồn để mở đúng mục tài liệu gốc.' },
  { key: 'plan', mod: 2, icon: ClipboardList, title: 'Gợi ý kế hoạch chăm sóc', desc: 'Mô tả tình trạng, nhận đầu mục NANDA-I · NOC · NIC.',
    question: 'Lập kế hoạch chăm sóc: nữ 70 tuổi, COPD đợt cấp, ho khạc đờm nhiều, khó thở, SpO2 89, lo lắng',
    after: 'Bỏ tích chẩn đoán không phù hợp rồi bấm "Tạo kế hoạch chăm sóc".' },
  { key: 'case', mod: 3, icon: FileText, title: 'Làm việc theo người bệnh', caseId: 'ca-01', desc: 'Chọn người bệnh, soát thuốc, mở phiếu y lệnh trong hồ sơ.',
    question: 'Soát an toàn thuốc',
    after: 'Bấm "Mở phiếu y lệnh" để góp ý, xác nhận từng dòng ở khung hồ sơ.' },
]

export const TOUR: { key: TourKey; icon: typeof FileText; t: string; d: string }[] = [
  { key: 'ask', icon: Keyboard, t: 'Gõ câu hỏi', d: 'Lời thường, Enter để gửi' },
  { key: 'source', icon: Link2, t: 'Mở nguồn', d: 'Bấm số [1] xem tài liệu' },
  { key: 'case', icon: UserRoundPlus, t: 'Chọn người bệnh', d: 'Hồ sơ + trợ lý theo ca' },
]

export function HelpButton({ onClick, pulse }: { onClick: () => void; pulse?: boolean }) {
  return (
    <button type="button" onClick={onClick} aria-label="Hướng dẫn sử dụng" title="Hướng dẫn sử dụng" className={cn('help-duck', pulse && 'is-new')}>
      <Duck size={30} />
      <span className="help-q" aria-hidden>?</span>
    </button>
  )
}

export function HelpDialog({ open, onClose, onDemo, onTour }: {
  open: boolean; onClose: () => void; onDemo: (d: Demo) => void; onTour: (keys: TourKey[]) => void
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current
    if (!d) return
    if (open && !d.open) d.showModal()
    if (!open && d.open) d.close()
  }, [open])
  return (
    <dialog ref={ref} className="help-sheet" onClose={onClose} onClick={(e) => { if (e.target === ref.current) onClose() }} aria-labelledby="help-title">
      <div className="flex items-center gap-3">
        <span className="brand-mark flex-none"><Duck size={28} /></span>
        <div className="min-w-0 flex-1">
          <h2 id="help-title" className="m-0 font-display text-[20px] font-bold leading-tight">Cách dùng</h2>
          <p className="m-0 text-[13.5px] text-muted">Bấm một bước, app tự làm cho bạn xem.</p>
        </div>
        <Button variant="ghost" size="icon-sm" aria-label="Đóng hướng dẫn" onClick={onClose}><X /></Button>
      </div>

      <ol className="m-0 mt-4 grid list-none grid-cols-3 gap-2 p-0">
        {TOUR.map((s, i) => (
          <li key={s.key}>
            <button type="button" className="tour-step" onClick={() => onTour([s.key])}>
              <span className="tour-n">{i + 1}</span>
              <s.icon className="size-5 text-ink-2" aria-hidden />
              <b className="text-[14px] leading-tight">{s.t}</b>
              <span className="text-[12.5px] leading-snug text-muted">{s.d}</span>
            </button>
          </li>
        ))}
      </ol>
      <Button className="mt-2 w-full" onClick={() => onTour(TOUR.map((s) => s.key))}><Play className="fill-current" />Xem cả 3 bước</Button>

      <h3 className="mt-5 mb-2 text-[12.5px] font-semibold tracking-wide text-muted uppercase">Thử việc trợ lý làm được</h3>
      <div className="grid gap-1.5">
        {DEMOS.map((d) => (
          <button key={d.key} type="button" className="demo-card" data-mod={d.mod} onClick={() => onDemo(d)}>
            <span className="demo-ico"><d.icon className="size-[18px]" aria-hidden /></span>
            <span className="min-w-0 flex-1 text-left">
              <b className="block text-[14.5px]">{d.title}</b>
              <span className="block truncate text-[13px] text-muted">{d.desc}</span>
            </span>
            <span className="demo-play"><Play className="size-3.5 fill-current" aria-hidden />Xem mẫu</span>
          </button>
        ))}
      </div>
    </dialog>
  )
}

// Một dòng chú thích khi app đang tự làm mẫu, nằm ngay trên ô nhập
export function Coach({ c, onClose }: { c: CoachState; onClose: () => void }) {
  return (
    <div role="status" aria-live="polite" className="coach" data-mod={c.mod}>
      {c.total && c.total > 1 && <span className="coach-n">{c.n}/{c.total}</span>}
      <span className="min-w-0 flex-1"><b>{c.title}:</b> {c.text}</span>
      <button type="button" className="link-btn shrink-0" onClick={onClose}>{c.done ? 'Đã hiểu' : 'Dừng'}</button>
    </div>
  )
}
