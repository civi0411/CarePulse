// PRD F5: soát an toàn thuốc bằng luật cố định (dị ứng, tương tác, chỉnh liều theo eGFR). Không dùng mô hình ngôn ngữ.
// Không lưu dữ liệu nhập; chỉ gửi tên thuốc, eGFR, dị ứng (không có định danh).
import { AlertTriangle, ChevronDown, CircleCheck, OctagonX, ShieldCheck } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Button } from '../components/ui/button'
import { checkSafety, type SafetyIssue, type SafetyResult } from '../lib/api'
import { cn } from '../lib/utils'

const list = (s: string) => s.split(/[,;\n]/).map((x) => x.trim()).filter(Boolean)

function Issue({ i, level }: { i: SafetyIssue; level: 'block' | 'warn' }) {
  const Icon = level === 'block' ? OctagonX : AlertTriangle
  const title = i.drug_pair ? `${i.drug_pair.join(' + ')}` : i.metric ? `${i.metric} ${i.current_value} mL/phút/1,73m² (ngưỡng < ${i.threshold})` : i.allergy ? `Dị ứng ${i.allergy}` : i.type
  return (
    <li className={cn('flex gap-2.5 rounded-xl p-3', level === 'block' ? 'bg-danger-soft' : 'bg-warn-soft')}>
      <Icon className={cn('mt-0.5 size-4 flex-none', level === 'block' ? 'text-danger' : 'text-warn')} aria-hidden />
      <div className="min-w-0 text-[14px]">
        <p className="m-0 font-semibold text-ink">
          <span className={level === 'block' ? 'text-danger' : 'text-warn'}>{level === 'block' ? 'Chặn' : 'Cảnh báo'}</span> · {title}
        </p>
        {[i.mechanism, i.message, i.management, i.action, i.recommended_dose && `Liều gợi ý: ${i.recommended_dose}`, i.nursing_task && `Điều dưỡng: ${i.nursing_task}`]
          .filter(Boolean).map((t, k) => <p key={k} className="m-0 mt-1 text-ink/85">{t}</p>)}
      </div>
    </li>
  )
}

export function SafetyCheck() {
  const [open, setOpen] = useState(true)
  const [f, setF] = useState({ drug: '', meds: '', egfr: '', allergies: '' })
  const [res, setRes] = useState<SafetyResult | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!f.drug.trim()) return
    const egfr = f.egfr.trim() ? Number(f.egfr.replace(',', '.')) : null
    if (egfr !== null && (!Number.isFinite(egfr) || egfr < 0 || egfr > 200)) { setErr('eGFR phải là số từ 0 đến 200'); return }
    setBusy(true); setErr(null)
    try { setRes(await checkSafety({ proposed_drug: f.drug.trim(), active_meds: list(f.meds), egfr, allergies: list(f.allergies) })) }
    catch { setErr('Không soát được: kiểm tra backend đang chạy (cổng 8000).'); setRes(null) }
    finally { setBusy(false) }
  }

  const blocks = res ? [...res.drug_safety.hard_blocks, ...res.allergy_safety.blocks] : []
  const warns = res ? [...res.drug_safety.warnings, ...res.allergy_safety.warnings] : []
  const field = 'w-full rounded-xl border-[1.5px] border-line-2 bg-bg px-3 py-2 text-base outline-none focus:border-sky'

  return (
    <section className="mx-auto mt-4 w-full max-w-[820px] px-4">
      <div className="rounded-2xl border border-line bg-card">
        <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open}
          className="flex w-full cursor-pointer items-center gap-2 px-4 py-3 text-left">
          <ShieldCheck className="size-5 text-mint" aria-hidden />
          <span className="flex-1"><b>Soát an toàn thuốc</b><span className="ml-2 text-[13px] text-muted">luật cố định, không dùng AI</span></span>
          <ChevronDown className={cn('size-4 text-muted transition-transform', open && 'rotate-180')} aria-hidden />
        </button>
        {open && (
          <form onSubmit={submit} className="grid gap-3 border-t border-line px-4 py-3 sm:grid-cols-2">
            <label className="grid gap-1 text-[13px] font-medium"><span>Thuốc định kê *</span>
              <input className={field} value={f.drug} onChange={(e) => setF({ ...f, drug: e.target.value })} placeholder="vd. Levofloxacin" required maxLength={80} />
            </label>
            <label className="grid gap-1 text-[13px] font-medium"><span>Thuốc đang dùng <span className="font-normal text-muted">(cách nhau dấu phẩy)</span></span>
              <input className={field} value={f.meds} onChange={(e) => setF({ ...f, meds: e.target.value })} placeholder="vd. Warfarin, Amlodipine" maxLength={300} />
            </label>
            <label className="grid gap-1 text-[13px] font-medium"><span>eGFR <span className="font-normal text-muted">(mL/phút/1,73m²)</span></span>
              <input className={field} inputMode="decimal" value={f.egfr} onChange={(e) => setF({ ...f, egfr: e.target.value })} placeholder="vd. 48" maxLength={6} />
            </label>
            <label className="grid gap-1 text-[13px] font-medium"><span>Dị ứng đã biết</span>
              <input className={field} value={f.allergies} onChange={(e) => setF({ ...f, allergies: e.target.value })} placeholder="vd. Penicillin" maxLength={200} />
            </label>
            <div className="flex flex-wrap items-center gap-2 sm:col-span-2">
              <Button type="submit" disabled={busy || !f.drug.trim()}>{busy ? 'Đang soát…' : 'Soát'}</Button>
              {res && <Button type="button" variant="ghost" onClick={() => { setRes(null); setF({ drug: '', meds: '', egfr: '', allergies: '' }) }}>Xóa</Button>}
              {err && <span role="alert" className="text-[13px] text-danger">{err}</span>}
            </div>
            {res && (
              <div className="sm:col-span-2" role="status" aria-live="polite">
                {blocks.length + warns.length === 0 ? (
                  <p className="m-0 flex items-center gap-2 rounded-xl bg-ok-soft p-3 text-[14px]">
                    <CircleCheck className="size-4 flex-none text-ok" aria-hidden />
                    <span><b className="text-ok">Không phát hiện</b> vấn đề trong bộ luật mẫu. Bộ luật còn ít, chưa thay được thẩm định của người làm chuyên môn.</span>
                  </p>
                ) : (
                  <ul className="m-0 grid list-none gap-2 p-0">
                    {blocks.map((i, k) => <Issue key={`b${k}`} i={i} level="block" />)}
                    {warns.map((i, k) => <Issue key={`w${k}`} i={i} level="warn" />)}
                  </ul>
                )}
                <p className="m-0 mt-2 text-[12px] text-muted">Bộ luật mẫu (dữ liệu minh họa), chưa được dược sĩ lâm sàng rà. Bác sĩ quyết định cuối.</p>
              </div>
            )}
          </form>
        )}
      </div>
    </section>
  )
}
