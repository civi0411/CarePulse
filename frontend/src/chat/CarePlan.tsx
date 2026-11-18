import { Check, Plus, X } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Button } from '../components/ui/button'
import { api, type Diagnosis } from '../lib/api'

// Gợi ý có căn cứ → điều dưỡng chọn, sửa NOC/NIC, thêm/bỏ hoạt động, thêm chẩn đoán từ thư viện
// → xác nhận đã rà soát → mới sao chép được. Sửa gì cũng bỏ tích rà soát. Bản nháp chỉ nằm trong bộ nhớ trang.
const TIMEFRAMES = ['24 giờ', '48 giờ', '72 giờ', 'thời gian nằm viện']
type Act = { text: string; on: boolean }
type Item = { dx: Diagnosis; noc: { code: string; name: string; target: number; time: string }[]; nic: { code: string; name: string; acts: Act[] }[] }

const toItem = (dx: Diagnosis): Item => ({
  dx,
  noc: dx.noc.map((n) => ({ code: n.code, name: n.name, target: n.default_target, time: n.default_timeframe })),
  nic: dx.nic.map((n) => ({ code: n.code, name: n.name, acts: n.activities.map((text) => ({ text, on: true })) })),
})

type Props = { facts: { label: string; risk: boolean }[]; diagnoses: Diagnosis[]; related: string[]; onToast: (m: string) => void; onAsk: (q: string) => void }

export function CarePlan({ facts, diagnoses, related, onToast, onAsk }: Props) {
  const [picked, setPicked] = useState<Set<string>>(() => new Set(diagnoses.map((d) => d.id)))
  const [items, setItems] = useState<Item[] | null>(null)
  const [library, setLibrary] = useState<Diagnosis[]>([])
  const [addId, setAddId] = useState('')
  const [drafts, setDrafts] = useState<Record<string, string>>({})
  const [reviewed, setReviewed] = useState(false)

  useEffect(() => { if (items && !library.length) api.library().then(setLibrary).catch(() => {}) }, [items, library.length])

  const edit = (f: (xs: Item[]) => Item[]) => { setItems((xs) => (xs ? f(structuredClone(xs)) : xs)); setReviewed(false) }

  const text = useMemo(() => {
    if (!items) return ''
    const L = ['KẾ HOẠCH CHĂM SÓC (bản nháp, không chứa thông tin định danh)']
    items.forEach((it, i) => {
      L.push(`${i + 1}. ${it.dx.name} (NANDA-I ${it.dx.code})`)
      if (it.dx.evidence) L.push(`   Căn cứ: ${it.dx.evidence}`)
      it.noc.forEach((n) => L.push(`   NOC ${n.code} ${n.name}: mục tiêu ${n.target}/5 trong ${n.time}`))
      it.nic.forEach((n) => { L.push(`   NIC ${n.code ? n.code + ' ' : ''}${n.name}:`); n.acts.filter((a) => a.on).forEach((a) => L.push(`     - ${a.text}`)) })
    })
    L.push('', `Nguồn: thư viện NANDA-I · NOC · NIC (CP03), ${items[0]?.dx.approval ?? ''}`)
    return L.join('\n')
  }, [items])

  if (!facts.length || !diagnoses.length) {
    return <p className="m-0">Chưa đủ dữ kiện để gợi ý chẩn đoán. Chị mô tả thêm: tuổi, bệnh chính (vd. COPD, suy tim, sau can thiệp mạch vành), SpO₂, Braden, triệu chứng chính (khó thở, ho đờm, phù, lo lắng…).</p>
  }

  const copy = () => navigator.clipboard.writeText(text).then(
    () => onToast('Đã sao chép. Dán vào mục Kế hoạch chăm sóc trên EMR'),
    () => onToast('Trình duyệt chặn sao chép, hãy bôi đen để sao chép'))
  const remaining = library.filter((d) => !items?.some((it) => it.dx.code === d.code))
  const toggle = (id: string) => setPicked((p) => { const n = new Set(p); if (n.has(id)) n.delete(id); else n.add(id); return n })

  return (
    <div>
      <p className="mb-1">Dữ kiện ghi nhận:</p>
      <div className="mb-3 flex flex-wrap gap-1.5">{facts.map((f) => <span key={f.label} className={`fact${f.risk ? ' risk' : ''}`}>{f.label}</span>)}</div>

      {!items ? (
        <>
          <p className="mb-2">Chẩn đoán gợi ý theo ưu tiên. Bỏ tích nếu không phù hợp:</p>
          <div className="grid gap-2">
            {diagnoses.map((d, i) => (
              <label key={d.id} className="dxopt">
                <input type="checkbox" checked={picked.has(d.id)} onChange={() => toggle(d.id)} />
                <span className="min-w-0 flex-1">
                  <b>{d.name}</b> <span className="code">NANDA-I {d.code}</span>
                  <span className="block text-[13px] text-muted">Căn cứ: {d.evidence}</span>
                  <span className="block text-[12px] text-muted">{d.processTitle}{d.page ? `, tr.${d.page}` : ''}</span>
                </span>
                <span className="text-[12px] whitespace-nowrap text-muted">Ưu tiên {i + 1}</span>
              </label>
            ))}
          </div>
          <div className="mt-3"><Button disabled={!picked.size} onClick={() => setItems(diagnoses.filter((d) => picked.has(d.id)).map(toItem))}>Tạo kế hoạch chăm sóc</Button></div>
        </>
      ) : (
        <div className="grid gap-2">
          <p className="note m-0">Chọn lại mục tiêu, thời hạn · bỏ tích để loại hoạt động · thêm hoạt động riêng của ca</p>
          {items.map((it, i) => (
            <section key={it.dx.id} className="dxcard">
              <div className="flex items-start justify-between gap-2">
                <div><div className="code">NANDA-I {it.dx.code} · {it.dx.nameEn}</div><b>{i + 1}. {it.dx.name}</b></div>
                <button type="button" className="ghost inline-flex items-center gap-1" onClick={() => edit((xs) => xs.filter((_, k) => k !== i))}><X className="size-3.5" />Bỏ</button>
              </div>
              {it.noc.map((n, ni) => (
                <div key={n.code} className="mt-2 text-[14px]">
                  <span className="code">NOC {n.code}</span> {n.name}: mục tiêu{' '}
                  <select className="field" aria-label={`Điểm mục tiêu ${n.name}`} value={n.target} onChange={(e) => edit((xs) => { xs[i].noc[ni].target = +e.target.value; return xs })}>
                    {[1, 2, 3, 4, 5].map((v) => <option key={v} value={v}>{v}/5</option>)}
                  </select>{' '}trong{' '}
                  <select className="field" aria-label={`Thời hạn ${n.name}`} value={n.time} onChange={(e) => edit((xs) => { xs[i].noc[ni].time = e.target.value; return xs })}>
                    {TIMEFRAMES.map((t) => <option key={t}>{t}</option>)}
                  </select>
                </div>
              ))}
              {it.nic.map((n, ki) => {
                const key = `${it.dx.id}-${ki}`
                const add = () => {
                  const v = (drafts[key] || '').trim()
                  if (!v) return
                  edit((xs) => { xs[i].nic[ki].acts.push({ text: v.slice(0, 300), on: true }); return xs })
                  setDrafts((d) => ({ ...d, [key]: '' }))
                }
                return (
                  <div key={key} className="mt-3 text-[14px]">
                    <div className="font-semibold">{n.code && <span className="code mr-1">NIC {n.code}</span>}{n.name}</div>
                    {n.acts.map((a, ai) => (
                      <label key={ai} className={`act${a.on ? '' : ' off'}`}>
                        <input type="checkbox" checked={a.on} onChange={() => edit((xs) => { xs[i].nic[ki].acts[ai].on = !a.on; return xs })} /> {a.text}
                      </label>
                    ))}
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      <input className="field min-w-[160px] flex-1" value={drafts[key] || ''} maxLength={300} placeholder="Thêm hoạt động…" aria-label={`Thêm hoạt động cho ${n.name}`}
                        onChange={(e) => setDrafts((d) => ({ ...d, [key]: e.target.value }))} onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); add() } }} />
                      <button type="button" className="ghost inline-flex items-center gap-1" onClick={add}><Plus className="size-3.5" />Thêm</button>
                    </div>
                  </div>
                )
              })}
            </section>
          ))}
          {remaining.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              <select className="field min-w-0 flex-1" value={addId} onChange={(e) => setAddId(e.target.value)} aria-label="Thêm chẩn đoán từ thư viện">
                <option value="">Thêm chẩn đoán từ thư viện…</option>
                {remaining.map((d) => <option key={d.id} value={d.id}>{d.code} · {d.name} ({d.process.toUpperCase()})</option>)}
              </select>
              <button type="button" className="ghost inline-flex items-center gap-1" disabled={!addId}
                onClick={() => { const d = library.find((x) => x.id === addId); if (d) edit((xs) => [...xs, toItem({ ...d, evidence: 'điều dưỡng thêm từ thư viện' })]); setAddId('') }}><Plus className="size-3.5" />Thêm</button>
            </div>
          )}
          <label className="review mt-2 flex cursor-pointer items-start gap-2 font-semibold">
            <input type="checkbox" checked={reviewed} disabled={!items.length} onChange={(e) => setReviewed(e.target.checked)} />
            Tôi đã rà soát kế hoạch này và chịu trách nhiệm về nội dung
          </label>
          <div><Button disabled={!reviewed || !items.length} onClick={copy}><Check />Sao chép vào EMR</Button></div>
          <details className="text-[13.5px]"><summary className="cursor-pointer text-link">Xem văn bản sẽ sao chép</summary><pre className="mt-1 rounded-lg bg-soft p-2.5 text-[12.5px] whitespace-pre-wrap">{text}</pre></details>
        </div>
      )}
      {related.length > 0 && (
        <>
          <div className="h-sm">Quy trình liên quan (Module 1)</div>
          <div className="chips">{related.map((q) => <button key={q} type="button" className="chip" onClick={() => onAsk(q)}>{q}</button>)}</div>
        </>
      )}
      <p className="note mt-3 mb-0">Gợi ý để điều dưỡng rà soát, không thay thế đánh giá lâm sàng. Thư viện CP03 là dữ liệu giả lập, chưa duyệt; luật gợi ý là mẫu.</p>
    </div>
  )
}
