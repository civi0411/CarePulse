// Tab Kế hoạch điều dưỡng (PRD F6, F7): mở khi y lệnh chính thức. AI đề xuất đầu mục NANDA-I · NOC · NIC,
// điều dưỡng chọn, sửa, viết thêm. Đầu mục cần chỉ định y khoa → đề nghị gửi bác sĩ (không nằm trong kế hoạch).
import { ArrowRightLeft, Lock, Plus, Send, Stethoscope, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Button } from '../components/ui/button'
import type { Diagnosis } from '../lib/api'
import type { RoleKey } from '../lib/roles'
import { ward, type Authority, type CarePlanState, type Plan, type PlanPayload } from '../lib/ward'
import { cn } from '../lib/utils'
import { pingActivity } from '../lib/activity'
import { ErrorNote, fmtTime, roleShort } from './bits'

const TIMEFRAMES = ['24 giờ', '48 giờ', '72 giờ', 'thời gian nằm viện']
type Act = { text: string; on: boolean; custom: boolean; auth?: Authority }
type Item = { id: string; code: string; name: string; nameEn: string; evidence: string
  noc: { code: string; name: string; target: number; time: string }[]; nic: { code: string; name: string; acts: Act[] }[] }
type Custom = { text: string; auth: Authority }

const fromDx = (d: Diagnosis): Item => ({
  id: d.id, code: d.code, name: d.name, nameEn: d.nameEn, evidence: d.evidence ?? '',
  noc: d.noc.map((n) => ({ code: n.code, name: n.name, target: n.default_target, time: n.default_timeframe })),
  nic: d.nic.map((n) => ({ code: n.code, name: n.name, acts: n.activities.map((text) => ({ text, on: true, custom: false })) })),
})
const fromPlan = (p: Plan): Item[] => p.diagnoses.map((d) => ({ ...d, nic: d.nic.map((n) => ({ ...n, acts: n.acts.map((a) => ({ ...a, on: true })) })) }))
const toPayload = (items: Item[], custom: Custom[], reviewed: boolean): PlanPayload => ({
  diagnoses: items.map((it) => ({ id: it.id, evidence: it.evidence, noc: it.noc.map(({ code, target, time }) => ({ code, target, time })),
    nic: it.nic.map((n) => ({ code: n.code, acts: n.acts.filter((a) => a.on).map((a) => a.text) })) })),
  custom: custom.map((c) => c.text), reviewed,
})

function NeedsOrder({ auth }: { auth?: Authority }) {
  if (auth?.authority !== 'ORDER_REQUIRED') return null
  return <span className="ml-1 inline-flex items-center gap-1 rounded bg-warn-soft px-1.5 text-[11.5px] font-semibold text-warn"><ArrowRightLeft className="size-3" aria-hidden />Cần y lệnh ({auth.matched.join(', ')}): sẽ chuyển thành đề nghị gửi bác sĩ</span>
}

function AddInput({ label, onAdd }: { label: string; onAdd: (text: string) => Promise<void> | void }) {
  const [v, setV] = useState('')
  const go = async () => { const t = v.trim(); if (!t) return; await onAdd(t.slice(0, 300)); setV('') }
  return (
    <div className="mt-1 flex flex-wrap gap-1.5">
      <input className="field min-w-[160px] flex-1" value={v} maxLength={300} placeholder={label} aria-label={label}
        onChange={(e) => setV(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); void go() } }} />
      <button type="button" className="ghost inline-flex items-center gap-1" onClick={() => void go()}><Plus className="size-3.5" />Thêm</button>
    </div>
  )
}

function PlanView({ plan }: { plan: Plan }) {
  return (
    <div className="grid gap-2">
      {plan.diagnoses.map((d, i) => (
        <section key={d.id} className="dxcard">
          <div className="code">NANDA-I {d.code} · {d.nameEn}</div><b>{i + 1}. {d.name}</b>
          {d.noc.map((n) => <div key={n.code} className="text-[14px]"><span className="code">NOC {n.code}</span> {n.name}: mục tiêu {n.target}/5 trong {n.time}</div>)}
          {d.nic.map((n) => (
            <div key={n.code} className="mt-1 text-[14px]"><b>NIC {n.code} {n.name}</b>
              <ul className="m-0 pl-5">{n.acts.map((a, k) => <li key={k}>{a.text}{a.custom && <span className="code ml-1">(điều dưỡng thêm)</span>}</li>)}</ul></div>
          ))}
        </section>
      ))}
      {plan.custom.length > 0 && <section className="dxcard"><b>Đầu mục điều dưỡng tự viết</b><ul className="m-0 pl-5">{plan.custom.map((c) => <li key={c}>{c}</li>)}</ul></section>}
      <p className="note m-0">Bản {plan.version} · lưu lúc {fmtTime(plan.savedAt)}</p>
    </div>
  )
}

export function NursingPlan({ cid, role, version, onToast, onChanged }: { cid: string; role: RoleKey; version: number; onToast: (m: string) => void; onChanged: () => void }) {
  const [st, setSt] = useState<CarePlanState | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [picked, setPicked] = useState<Set<string>>(new Set())
  const [items, setItems] = useState<Item[] | null>(null)
  const [custom, setCustom] = useState<Custom[]>([])
  const [reviewed, setReviewed] = useState(false)
  const [comment, setComment] = useState('')

  useEffect(() => {
    let alive = true
    ward.careplan(cid).then((s) => {
      if (!alive) return
      setSt(s)
      setPicked(new Set(s.suggestions?.diagnoses.map((d) => d.id) ?? []))
      setItems(s.plan ? fromPlan(s.plan) : null)
      setCustom(s.plan ? s.plan.custom.map((text) => ({ text, auth: { authority: 'AUTONOMOUS', matched: [] } })) : [])
      setReviewed(false)
    }).catch((e) => alive && setErr(e.message))
    return () => { alive = false }
  }, [cid, version])

  if (!st) return <p className="text-muted">{err ?? 'Đang tải kế hoạch…'}</p>
  const nurse = role === 'nurse'
  const edit = (f: (xs: Item[]) => Item[]) => { setItems((xs) => (xs ? f(structuredClone(xs)) : xs)); setReviewed(false) }
  const classify = (t: string) => ward.classify(t).catch((): Authority => ({ authority: 'AUTONOMOUS', matched: [] }))

  const save = async () => {
    if (!items) return
    try {
      const r = await ward.savePlan(cid, toPayload(items, custom, reviewed))
      setSt(r); setItems(r.plan ? fromPlan(r.plan) : null); setCustom(r.plan?.custom.map((text) => ({ text, auth: { authority: 'AUTONOMOUS', matched: [] } })) ?? [])
      setReviewed(false); setErr(null)
      onToast(r.moved?.length ? `Đã lưu kế hoạch. ${r.moved.length} đầu mục cần y lệnh đã chuyển thành đề nghị gửi bác sĩ` : 'Đã lưu kế hoạch điều dưỡng')
      onChanged()
    } catch (e) { setErr(e instanceof Error ? e.message : 'Không lưu được') }
  }
  const sendRequest = async (text: string) => {
    try { setSt(await ward.request(cid, text)); onToast('Đã gửi đề nghị cho bác sĩ viết y lệnh'); onChanged() } catch (e) { setErr(e instanceof Error ? e.message : 'Không gửi được') }
  }
  const sendComment = async () => {
    try { setSt(await ward.commentPlan(cid, comment)); setComment(''); pingActivity(cid); onToast('Đã gửi góp ý cho điều dưỡng') } catch (e) { setErr(e instanceof Error ? e.message : 'Không gửi được') }
  }

  return (
    <div className="grid gap-3" data-mod="2">
      <ErrorNote msg={err} onClose={() => setErr(null)} />
      {st.locked ? (
        <section className="flex items-start gap-2 rounded-2xl border border-line bg-paper px-4 py-3">
          <Lock className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden />
          <div><b>Kế hoạch đang khóa.</b> <span className="text-muted">{st.lockReason}</span></div>
        </section>
      ) : st.stale && (
        <p className="m-0 rounded-2xl bg-warn-soft px-4 py-2 text-[13.5px] text-warn">Y lệnh đã có thay đổi sau lần lưu kế hoạch gần nhất. Điều dưỡng rà lại kế hoạch.</p>
      )}

      {!st.locked && st.suggestions && (
        <section className="answer" data-mod="2">
          <div className="mod"><b>02</b>Đề xuất từ hồ sơ và y lệnh chính thức</div>
          <div className="mb-2 flex flex-wrap gap-1.5">{st.suggestions.facts.map((f) => <span key={f.label} className={`fact${f.risk ? ' risk' : ''}`}>{f.label}</span>)}</div>
          {st.suggestions.fromOrders.length > 0 && <>
            <div className="h-sm">Theo dõi khi thực hiện y lệnh</div>
            <ul className="m-0 grid gap-1 pl-5 text-[14px]">{st.suggestions.fromOrders.map((f, i) => <li key={i}><b>{f.order.length > 60 ? f.order.slice(0, 60) + '…' : f.order}:</b> {f.text}</li>)}</ul>
          </>}
          {nurse && !items && st.suggestions.diagnoses.length === 0 && (
            <p className="m-0 text-[14px]">Không có nhóm can thiệp CP03 nào đủ liên quan tới hồ sơ này, nên không gợi ý chẩn đoán. Điều dưỡng tự lập kế hoạch từ thư viện NANDA-I · NOC · NIC.</p>
          )}
          {nurse && !items && st.suggestions.diagnoses.length > 0 && <>
            <div className="h-sm">Chẩn đoán điều dưỡng gợi ý (bỏ tích nếu không phù hợp)</div>
            <div className="grid gap-2">
              {st.suggestions.diagnoses.map((d, i) => (
                <label key={d.id} className="dxopt">
                  <input type="checkbox" checked={picked.has(d.id)} onChange={() => setPicked((p) => { const n = new Set(p); if (n.has(d.id)) n.delete(d.id); else n.add(d.id); return n })} />
                  <span className="min-w-0 flex-1"><b>{d.name}</b> <span className="code">NANDA-I {d.code}</span>
                    <span className="block text-[13px] text-muted">Căn cứ: {d.evidence}</span>
                    <span className="block text-[12px] text-muted">{d.processTitle}{d.page ? `, tr.${d.page}` : ''}</span></span>
                  <span className="text-[12px] whitespace-nowrap text-muted">Ưu tiên {i + 1}</span>
                </label>
              ))}
            </div>
            <div className="mt-3"><Button disabled={!picked.size} onClick={() => setItems(st.suggestions!.diagnoses.filter((d) => picked.has(d.id)).map(fromDx))}>Tạo kế hoạch từ đầu mục đã chọn</Button></div>
          </>}
          <p className="note mt-3 mb-0">Thư viện NANDA-I · NOC · NIC (CP03) {st.approval}. Gợi ý bằng truy xuất ngữ nghĩa trên CP03; điều dưỡng tự lập kế hoạch, AI chỉ đề xuất.</p>
        </section>
      )}

      {nurse && !st.locked && items && (
        <section className="grid gap-2">
          <h2 className="m-0 font-display text-[17px] font-bold">Kế hoạch điều dưỡng {st.plan ? `(bản ${st.plan.version})` : '(chưa lưu)'}</h2>
          {items.map((it, i) => (
            <section key={it.id} className="dxcard">
              <div className="flex items-start justify-between gap-2">
                <div><div className="code">NANDA-I {it.code} · {it.nameEn}</div><b>{i + 1}. {it.name}</b>{it.evidence && <span className="block text-[13px] text-muted">Căn cứ: {it.evidence}</span>}</div>
                <button type="button" className="ghost inline-flex items-center gap-1" onClick={() => edit((xs) => xs.filter((_, k) => k !== i))}><X className="size-3.5" />Bỏ</button>
              </div>
              {it.noc.map((n, ni) => (
                <div key={n.code} className="mt-2 text-[14px]">
                  <span className="code">NOC {n.code}</span> {n.name}: mục tiêu{' '}
                  <select className="field" aria-label={`Điểm mục tiêu ${n.name}`} value={n.target} onChange={(e) => edit((xs) => { xs[i].noc[ni].target = +e.target.value; return xs })}>
                    {[1, 2, 3, 4, 5].map((v) => <option key={v} value={v}>{v}/5</option>)}
                  </select>{' '}trong{' '}
                  <select className="field" aria-label={`Thời hạn ${n.name}`} value={n.time} onChange={(e) => edit((xs) => { xs[i].noc[ni].time = e.target.value; return xs })}>
                    {[...new Set([n.time, ...TIMEFRAMES])].map((t) => <option key={t}>{t}</option>)}
                  </select>
                </div>
              ))}
              {it.nic.map((n, ki) => (
                <div key={n.code} className="mt-3 text-[14px]">
                  <div className="font-semibold"><span className="code mr-1">NIC {n.code}</span>{n.name}</div>
                  {n.acts.map((a, ai) => (
                    <label key={ai} className={`act${a.on ? '' : ' off'}`}>
                      <input type="checkbox" checked={a.on} onChange={() => edit((xs) => { xs[i].nic[ki].acts[ai].on = !a.on; return xs })} />
                      <span>{a.text}{a.custom && <span className="code ml-1">(tự thêm)</span>}<NeedsOrder auth={a.auth} /></span>
                    </label>
                  ))}
                  <AddInput label={`Thêm hoạt động cho ${n.name}`} onAdd={async (t) => { const auth = await classify(t); edit((xs) => { xs[i].nic[ki].acts.push({ text: t, on: true, custom: true, auth }); return xs }) }} />
                </div>
              ))}
            </section>
          ))}
          <section className="dxcard">
            <b>Đầu mục điều dưỡng tự viết</b>
            <ul className="m-0 grid list-none gap-1 p-0 text-[14px]">
              {custom.map((c, k) => (
                <li key={k} className="flex items-start gap-2"><span className="flex-1">{c.text}<NeedsOrder auth={c.auth} /></span>
                  <button type="button" className="ghost" aria-label={`Bỏ ${c.text}`} onClick={() => { setCustom((xs) => xs.filter((_, j) => j !== k)); setReviewed(false) }}><X className="size-3.5" /></button></li>
              ))}
            </ul>
            <AddInput label="Viết thêm đầu mục (vd. hướng dẫn người nhà…)" onAdd={async (t) => { const auth = await classify(t); setCustom((xs) => [...xs, { text: t, auth }]); setReviewed(false) }} />
          </section>
          <label className="review flex cursor-pointer items-start gap-2 font-semibold">
            <input type="checkbox" checked={reviewed} disabled={!items.length} onChange={(e) => setReviewed(e.target.checked)} />
            Tôi đã rà soát kế hoạch này và chịu trách nhiệm về nội dung
          </label>
          <div className="flex flex-wrap gap-2">
            <Button disabled={!reviewed || !items.length} onClick={save}>Lưu kế hoạch điều dưỡng</Button>
            {!st.plan && <Button variant="outline" onClick={() => setItems(null)}>Chọn lại chẩn đoán</Button>}
          </div>
        </section>
      )}

      {(!nurse || st.locked) && st.plan && (
        <section className={cn('grid gap-2', st.locked && 'opacity-70')}>
          <h2 className="m-0 font-display text-[17px] font-bold">Kế hoạch điều dưỡng đã lưu{st.locked && ' (tạm khóa)'}</h2>
          <PlanView plan={st.plan} />
        </section>
      )}
      {!nurse && !st.plan && !st.locked && <p className="m-0 text-muted">Điều dưỡng chưa lưu kế hoạch. {role === 'doctor_order' ? 'Bác sĩ xem và góp ý sau khi có kế hoạch.' : 'Vai kiểm định thuốc không tham gia kế hoạch điều dưỡng.'}</p>}

      {nurse && (
        <section className="rounded-2xl border border-line bg-card p-3">
          <b className="flex items-center gap-1.5"><Stethoscope className="size-4" aria-hidden />Đề nghị chỉ định gửi bác sĩ</b>
          <p className="note m-0">Thuốc, truyền dịch, chế độ ăn, xét nghiệm, thở oxy… cần y lệnh: gửi đề nghị, bác sĩ thêm vào phiếu y lệnh.</p>
          <AddInput label="Nội dung đề nghị (không ghi họ tên, mã người bệnh)" onAdd={sendRequest} />
        </section>
      )}
      {st.requests.length > 0 && (
        <section className="rounded-2xl border border-line bg-paper p-3 text-[14px]">
          <b>Đề nghị đã gửi</b>
          <ul className="m-0 mt-1 grid list-none gap-1 p-0">{st.requests.map((r) => (
            <li key={r.id} className="flex flex-wrap gap-2"><span className="code">{r.id}</span><span className="flex-1">{r.text}</span>
              <span className={cn('text-[12.5px]', r.status === 'open' ? 'text-warn' : 'text-muted')}>{r.status === 'open' ? 'Chờ bác sĩ' : r.status === 'accepted' ? `Đã thành dòng ${r.lineId}` : 'Bác sĩ không chỉ định'}</span></li>
          ))}</ul>
        </section>
      )}

      {(st.comments.length > 0 || role === 'doctor_order') && (
        <section className="rounded-2xl border border-line bg-card p-3 text-[14px]">
          <b>Góp ý của bác sĩ cho kế hoạch</b>
          <ul className="m-0 mt-1 grid list-none gap-1 p-0">{st.comments.map((c, i) => <li key={i}><span className="text-muted">{roleShort(c.role)} · {fmtTime(c.at)}{c.planVersion ? ` · bản ${c.planVersion}` : ''}:</span> {c.text}</li>)}</ul>
          {role === 'doctor_order' && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              <input className="field min-w-[200px] flex-1" value={comment} maxLength={1000} placeholder="Góp ý cho điều dưỡng (bác sĩ chỉ xem, không sửa kế hoạch)" aria-label="Góp ý kế hoạch"
                onChange={(e) => setComment(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && comment.trim()) { e.preventDefault(); void sendComment() } }} />
              <Button size="sm" disabled={!comment.trim()} onClick={sendComment}><Send />Gửi góp ý</Button>
            </div>
          )}
        </section>
      )}
    </div>
  )
}
