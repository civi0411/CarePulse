// Phiếu theo dõi và chăm sóc theo Thông tư 32/2023/TT-BYT (Mẫu 37/BV2 – 38/BV2), nhiều dòng theo giờ trong ca.
// Dòng đầu dựng từ hồ sơ, y lệnh chính thức và kế hoạch đã lưu; điều dưỡng thêm dòng theo giờ, sửa, ký trước khi ghi EMR.
// Nội dung chỉ nằm trong bộ nhớ của khung này: không lưu xuống trình duyệt, không gửi lên máy chủ.
import { ClipboardCopy, Plus, Trash2 } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Button } from '../components/ui/button'
import type { CareNote } from '../lib/api'

type Row = { date: string; time: string; follow: string; doing: string }
const now = () => {
  const d = new Date()
  return { date: d.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric' }), time: d.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit', hour12: false }) }
}

export function NoteSheet({ note, onToast, compact }: { note: CareNote; onToast: (m: string) => void; compact?: boolean }) {
  const [rows, setRows] = useState<Row[]>(() => note.rows.map((r) => ({ date: r.date, time: r.time, follow: r.follow.map((x) => `- ${x}`).join('\n'), doing: r.do.join('\n') })))
  const [reviewed, setReviewed] = useState(false)
  const set = (i: number, k: keyof Row, v: string) => { setRows((xs) => xs.map((r, j) => (j === i ? { ...r, [k]: v } : r))); setReviewed(false) }
  const add = () => { setRows((xs) => [...xs, { ...now(), follow: '', doing: '' }]); setReviewed(false) }
  const remove = (i: number) => { setRows((xs) => xs.filter((_, j) => j !== i)); setReviewed(false) }
  const text = useMemo(() => [
    `${note.form.title} (${note.form.code})`, '',
    ...rows.flatMap((r) => [`Ngày ${r.date} · ${r.time}`, 'THEO DÕI DIỄN BIẾN:', r.follow, 'THỰC HIỆN Y LỆNH/ CHĂM SÓC:', r.doing, '']),
  ].join('\n'), [note, rows])
  const copy = () => navigator.clipboard.writeText(text).then(
    () => onToast('Đã sao chép. Dán vào phiếu chăm sóc trên EMR'), () => onToast('Trình duyệt chặn sao chép, hãy bôi đen để sao chép'))
  const h = compact ? 'h-32' : 'h-44'
  return (
    <div className="grid gap-2">
      <div className="overflow-x-auto rounded-xl border border-line-2">
        <table className="w-full min-w-[620px] border-collapse text-[13.5px]">
          <caption className="border-b border-line-2 bg-paper px-3 py-2 text-left">
            <b className="font-display text-[15px]">{note.form.title}</b> <span className="text-muted">· {note.form.writer} · {note.form.code}</span>
            <span className="block text-[12.5px] text-muted">Họ tên: [ĐÃ CHE] · Giới: {note.patient.gender} · Giường, buồng: [ĐÃ CHE] · Chẩn đoán: {note.patient.diagnosis}</span>
          </caption>
          <thead><tr className="bg-soft text-left text-[12px]">
            <th className="w-[104px] border-r border-line px-2 py-1.5 font-semibold">Ngày</th><th className="w-[70px] border-r border-line px-2 py-1.5 font-semibold">Giờ, phút</th>
            <th className="border-r border-line px-2 py-1.5 font-semibold">Theo dõi diễn biến</th><th className="border-r border-line px-2 py-1.5 font-semibold">Thực hiện y lệnh/ chăm sóc</th>
            <th className="w-[64px] px-2 py-1.5 font-semibold">Ký tên</th>
          </tr></thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i} className="border-t border-line align-top">
                <td className="border-r border-line p-1"><input aria-label={`Ngày, dòng ${i + 1}`} className="field w-full text-[13px]" value={r.date} onChange={(e) => set(i, 'date', e.target.value)} /></td>
                <td className="border-r border-line p-1"><input aria-label={`Giờ, dòng ${i + 1}`} className="field w-full text-[13px]" value={r.time} onChange={(e) => set(i, 'time', e.target.value)} /></td>
                <td className="border-r border-line p-1"><textarea aria-label={`Theo dõi diễn biến, dòng ${i + 1}`} className={`field ${h} w-full resize-y text-[13px] leading-snug`} value={r.follow} onChange={(e) => set(i, 'follow', e.target.value)} /></td>
                <td className="border-r border-line p-1"><textarea aria-label={`Thực hiện y lệnh, dòng ${i + 1}`} className={`field ${h} w-full resize-y text-[13px] leading-snug`} value={r.doing} onChange={(e) => set(i, 'doing', e.target.value)} /></td>
                <td className="px-2 py-1.5 text-muted">(ĐD ký)
                  {rows.length > 1 && <button type="button" className="mt-2 grid size-7 cursor-pointer place-items-center rounded-lg text-muted hover:bg-soft hover:text-danger" aria-label={`Xóa dòng ${i + 1}`} onClick={() => remove(i)}><Trash2 className="size-3.5" /></button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div><Button size="sm" variant="outline" onClick={add}><Plus />Thêm dòng theo giờ</Button></div>
      {note.links.length > 0 && <p className="note m-0">Liên kết NANDA-I (không in trên phiếu): {note.links.map((l) => `${l.nanda} ${l.name}`).join('; ')}</p>}
      <label className="review flex cursor-pointer items-start gap-2 text-[14px] font-semibold">
        <input type="checkbox" checked={reviewed} onChange={(e) => setReviewed(e.target.checked)} />Tôi đã rà soát, chỉ ghi điều đã quan sát và thực hiện thật
      </label>
      <div><Button size="sm" disabled={!reviewed} onClick={copy}><ClipboardCopy />Sao chép {rows.length} dòng vào phiếu chăm sóc</Button></div>
      <p className="note m-0">Bản nháp dòng đầu dựng từ hồ sơ, y lệnh chính thức và kế hoạch đã lưu; bố cục theo mẫu {note.form.code}. Điều dưỡng sửa, bổ sung giờ thực hiện và ký trước khi ghi. Nội dung không được lưu.</p>
    </div>
  )
}
