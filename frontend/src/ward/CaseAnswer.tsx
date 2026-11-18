// Thẻ chức năng trong chat khi đã gắn ngữ cảnh ca: tóm tắt · phiếu y lệnh · soát thuốc · kế hoạch · phiếu chăm sóc.
// Thẻ y lệnh / kế hoạch là bản sống (đọc trạng thái hiện tại của ca), thao tác ngay trong thẻ.
import { Check, ClipboardCopy, FileText } from 'lucide-react'
import { createContext, useContext, useMemo, useState } from 'react'
import { Button } from '../components/ui/button'
import type { CaseAnswer as CaseAnswerT, CareNote } from '../lib/api'
import type { RoleKey } from '../lib/roles'
import { FindingRow, ErrorNote } from './bits'
import { useCase } from './live'
import { NursingPlan } from './NursingPlan'
import { Orders } from './Orders'
import { Overview } from './Overview'

export const RoleCtx = createContext<RoleKey>('nurse')

function Live({ cid, children }: { cid: string; children: (x: ReturnType<typeof useCase> & { rec: NonNullable<ReturnType<typeof useCase>['rec']>; sheet: NonNullable<ReturnType<typeof useCase>['sheet']> }) => React.ReactNode }) {
  const live = useCase(cid)
  if (live.err) return <ErrorNote msg={live.err} onClose={() => {}} />
  if (!live.rec || !live.sheet) return <p className="note m-0">Đang tải hồ sơ ca…</p>
  return <>{children({ ...live, rec: live.rec, sheet: live.sheet })}</>
}

function NoteCard({ note, onToast }: { note: CareNote; onToast: (m: string) => void }) {
  const r = note.rows[0]
  const [follow, setFollow] = useState(() => r.follow.map((x) => `- ${x}`).join('\n'))
  const [doing, setDoing] = useState(() => r.do.join('\n'))
  const [reviewed, setReviewed] = useState(false)
  const text = useMemo(() => [
    `${note.form.title} (${note.form.code})`, `Ngày ${r.date} · ${r.time}`, '', 'THEO DÕI DIỄN BIẾN:', follow, '', 'THỰC HIỆN Y LỆNH/ CHĂM SÓC:', doing,
  ].join('\n'), [note, r, follow, doing])
  const copy = () => navigator.clipboard.writeText(text).then(
    () => onToast('Đã sao chép. Dán vào phiếu chăm sóc trên EMR'), () => onToast('Trình duyệt chặn sao chép, hãy bôi đen để sao chép'))
  return (
    <div className="grid gap-2">
      <div className="overflow-x-auto rounded-xl border border-line-2">
        <table className="w-full min-w-[620px] border-collapse text-[13.5px]">
          <caption className="border-b border-line-2 bg-paper px-3 py-2 text-left">
            <b className="font-display text-[15px]">{note.form.title}</b> <span className="text-muted">· {note.form.writer} · {note.form.code}</span>
            <span className="block text-[12.5px] text-muted">Họ tên: [ĐÃ CHE] · Giới: {note.patient.gender} · Giường, buồng: [ĐÃ CHE] · Chẩn đoán: {note.patient.diagnosis}</span>
          </caption>
          <thead><tr className="bg-soft text-left text-[12px]">
            <th className="w-[96px] border-r border-line px-2 py-1.5 font-semibold">Ngày</th><th className="w-[60px] border-r border-line px-2 py-1.5 font-semibold">Giờ, phút</th>
            <th className="border-r border-line px-2 py-1.5 font-semibold">Theo dõi diễn biến</th><th className="border-r border-line px-2 py-1.5 font-semibold">Thực hiện y lệnh/ chăm sóc</th>
            <th className="w-[64px] px-2 py-1.5 font-semibold">Ký tên</th>
          </tr></thead>
          <tbody><tr className="align-top">
            <td className="border-r border-line px-2 py-1.5 whitespace-nowrap">{r.date}</td><td className="border-r border-line px-2 py-1.5">{r.time}</td>
            <td className="border-r border-line p-1"><textarea aria-label="Theo dõi diễn biến" className="field h-56 w-full resize-y text-[13px] leading-snug" value={follow} onChange={(e) => { setFollow(e.target.value); setReviewed(false) }} /></td>
            <td className="border-r border-line p-1"><textarea aria-label="Thực hiện y lệnh/ chăm sóc" className="field h-56 w-full resize-y text-[13px] leading-snug" value={doing} onChange={(e) => { setDoing(e.target.value); setReviewed(false) }} /></td>
            <td className="px-2 py-1.5 text-muted">(ĐD ký)</td>
          </tr></tbody>
        </table>
      </div>
      {note.links.length > 0 && <p className="note m-0">Liên kết NANDA-I (không in trên phiếu): {note.links.map((l) => `${l.nanda} ${l.name}`).join('; ')}</p>}
      <label className="review flex cursor-pointer items-start gap-2 text-[14px] font-semibold">
        <input type="checkbox" checked={reviewed} onChange={(e) => setReviewed(e.target.checked)} />Tôi đã rà soát, chỉ ghi điều đã quan sát và thực hiện thật
      </label>
      <div><Button size="sm" disabled={!reviewed} onClick={copy}><ClipboardCopy />Sao chép vào phiếu chăm sóc</Button></div>
      <p className="note m-0">Bản nháp dựng từ hồ sơ, y lệnh chính thức và kế hoạch đã lưu; bố cục theo mẫu {note.form.code}. Điều dưỡng sửa, bổ sung giờ thực hiện và ký trước khi ghi.</p>
    </div>
  )
}

export function CaseAnswer({ a, onAsk, onToast }: { a: CaseAnswerT; onAsk: (q: string) => void; onToast: (m: string) => void }) {
  const role = useContext(RoleCtx)
  const c = a.case
  return (
    <div className="answer" data-mod={a.view === 'summary' ? 1 : a.view === 'plan' || a.view === 'note' ? 2 : 3}>
      <div className="mod"><b>{a.view === 'summary' ? 1 : a.view === 'plan' || a.view === 'note' ? 2 : 3}</b>{(a as { moduleName?: string }).moduleName}</div>
      <p className="m-0 mb-1 text-[13px] text-muted"><FileText className="mr-1 inline size-3.5" aria-hidden />Ngữ cảnh: {c.label} · {c.room} {c.bed} · {c.sex}, {c.age} tuổi · N{c.treatmentDay}</p>
      <p className="m-0 mb-3 font-medium">{a.headline}</p>

      {a.view === 'summary' && <Live cid={a.caseId}>{({ rec }) => <Overview rec={rec} />}</Live>}
      {a.view === 'orders' && <Live cid={a.caseId}>{({ rec, sheet, update }) => <Orders cid={a.caseId} role={role} sheet={sheet} rec={rec} onSheet={update} onToast={onToast} />}</Live>}
      {a.view === 'plan' && <Live cid={a.caseId}>{({ sheet, reload }) => <NursingPlan cid={a.caseId} role={role} version={sheet.version} onToast={onToast} onChanged={reload} />}</Live>}
      {a.view === 'note' && a.note && <NoteCard note={a.note} onToast={onToast} />}
      {a.view === 'safety' && (
        <div className="grid gap-2">
          {a.findings?.length ? (
            <ul className="m-0 grid list-none gap-1.5 p-0">
              {a.findings.map((f, i) => (
                <li key={i}><p className="m-0 mb-0.5 text-[12.5px] text-muted"><span className="code">{f.lineId}</span> {f.order}</p>
                  <ul className="m-0 list-none p-0"><FindingRow f={f} all={a.sources ?? {}} /></ul></li>
              ))}
            </ul>
          ) : <p className="m-0 flex items-center gap-1.5 text-ok"><Check className="size-4" aria-hidden />Không phát hiện vấn đề theo các bảng luật hiện có.</p>}
          {!!a.homeMedsOutside?.length && <p className="m-0 rounded-lg bg-paper px-3 py-2 text-[13.5px]"><b>Thuốc đang dùng chưa có trong phiếu:</b> {a.homeMedsOutside.join('; ')}. Bác sĩ quyết định tiếp tục hay tạm ngưng.</p>}
          <p className="note m-0">Soát bằng luật cố định từ bảng tương tác, chỉnh liều theo eGFR{a.egfr != null ? ` (eGFR ${a.egfr})` : ''}, phả hệ dị ứng, thuốc nguy cơ cao, thuốc dễ nhầm. Không dùng mô hình ngôn ngữ để quyết định.</p>
          <div className="chips"><button type="button" className="chip" data-mod={3} onClick={() => onAsk('Mở phiếu y lệnh')}>Mở phiếu y lệnh để sửa, xác nhận</button></div>
        </div>
      )}
    </div>
  )
}
