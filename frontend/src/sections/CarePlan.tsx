import { Lock, Plus, Send } from 'lucide-react'
import { useState, type Dispatch } from 'react'
import { EvidenceList } from '../components/EvidenceChip'
import { Section } from '../components/Section'
import { StatusLabel } from '../components/StatusLabel'
import { isFinal, type ReviewAction, type ReviewState } from '../lib/review'
import { carePlanItems, medicalOrderKeywords } from '../mock/carePlan'
import { orderLines } from '../mock/orders'

const btn =
  'inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface px-3 py-1.5 text-[14px] font-medium text-ink hover:border-ink disabled:opacity-50'
const btnPrimary =
  'inline-flex items-center gap-1.5 rounded-md border border-ink bg-ink px-3 py-1.5 text-[14px] font-medium text-surface hover:bg-ink-2 disabled:opacity-50'

interface Extra {
  id: number
  text: string
  needsOrder: boolean
}

export function CarePlan({ state, dispatch }: { state: ReviewState; dispatch: Dispatch<ReviewAction> }) {
  const final = isFinal(state)
  const [view, setView] = useState<'nurse' | 'doctor'>('nurse')
  const [picked, setPicked] = useState<Set<string>>(new Set())
  const [extras, setExtras] = useState<Extra[]>([])
  const [text, setText] = useState('')
  const [requests, setRequests] = useState<Set<string>>(new Set())
  const [doctorNotes, setDoctorNotes] = useState<string[]>([])
  const [doctorDraft, setDoctorDraft] = useState('')

  const toggle = (id: string) =>
    setPicked((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })

  const addExtra = () => {
    const t = text.trim()
    if (!t) return
    const lower = t.toLowerCase()
    const needsOrder = medicalOrderKeywords.some((k) => lower.includes(k))
    setExtras((prev) => [...prev, { id: prev.length + 1, text: t, needsOrder }])
    setText('')
  }

  const selectedItems = carePlanItems.filter((c) => picked.has(c.id))
  const extraInPlan = extras.filter((e) => !e.needsOrder)
  const extraRequests = extras.filter((e) => e.needsOrder)

  return (
    <Section
      id="ke-hoach-dieu-duong"
      title="Kế hoạch điều dưỡng"
      lead="Sau khi y lệnh chính thức, AI đề xuất danh sách đầu mục. Điều dưỡng tích chọn đầu mục đưa vào kế hoạch hoặc viết thêm."
    >
      {!final ? (
        <div className="rounded-lg border border-line-strong bg-sunken p-5">
          <p className="flex items-center gap-2 font-semibold">
            <Lock size={16} aria-hidden />
            Chưa mở
          </p>
          <p className="mt-1 max-w-[62ch] text-ink-2">
            Phần này chỉ mở khi mọi dòng y lệnh ở trên có đủ ba xác nhận. Hãy duyệt ở mục Duyệt y lệnh, hoặc chốt nhanh để xem thử.
          </p>
          <button type="button" className={`${btnPrimary} mt-3`} onClick={() => dispatch({ type: 'finalizeDemo' })}>
            Chốt nhanh y lệnh để xem thử
          </button>
        </div>
      ) : (
        <>
          <div role="radiogroup" aria-label="Xem với vai" className="inline-flex rounded-lg border border-line-strong bg-surface p-0.5">
            {(['nurse', 'doctor'] as const).map((r) => (
              <button
                key={r}
                type="button"
                role="radio"
                aria-checked={view === r}
                onClick={() => setView(r)}
                className={`rounded-md px-4 py-1.5 text-[15px] font-medium ${view === r ? 'bg-ink text-surface' : 'text-ink-2 hover:bg-sunken'}`}
              >
                {r === 'nurse' ? 'Điều dưỡng' : 'Bác sĩ (chỉ xem)'}
              </button>
            ))}
          </div>

          {view === 'nurse' ? (
            <div className="fade-in mt-4 space-y-4">
              <ul className="space-y-3">
                {carePlanItems.map((c) => {
                  const origin = c.fromOrderIds
                    .map((id) => orderLines.find((o) => o.id === id)?.title)
                    .filter(Boolean)
                    .join(', ')
                  if (c.needsMedicalOrder) {
                    const sent = requests.has(c.id)
                    return (
                      <li key={c.id} className="rounded-lg border border-line-strong bg-sunken p-4">
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div>
                            <p className="text-[13px] text-ink-3">{c.kind}</p>
                            <p className="font-semibold">{c.title}</p>
                          </div>
                          <StatusLabel kind="watch" label="Cần chỉ định y khoa" />
                        </div>
                        <p className="mt-1 text-ink-2">{c.detail}</p>
                        <div className="mt-3 flex flex-wrap items-center gap-3">
                          <button
                            type="button"
                            className={btn}
                            disabled={sent}
                            onClick={() => setRequests((p) => new Set(p).add(c.id))}
                          >
                            <Send size={15} aria-hidden />
                            {sent ? 'Đã gửi đề nghị tới bác sĩ' : 'Gửi đề nghị tới bác sĩ'}
                          </button>
                          <EvidenceList ids={c.sourceIds} />
                        </div>
                      </li>
                    )
                  }
                  const on = picked.has(c.id)
                  return (
                    <li key={c.id} className="rounded-lg border border-line bg-surface p-4">
                      <div className="flex items-start gap-3">
                        <input
                          id={`cp-${c.id}`}
                          type="checkbox"
                          checked={on}
                          onChange={() => toggle(c.id)}
                          className="mt-1 size-4 accent-[#1a1d21]"
                        />
                        <div className="min-w-0 flex-1">
                          <label htmlFor={`cp-${c.id}`} className="block cursor-pointer">
                            <span className="block text-[13px] text-ink-3">{c.kind}</span>
                            <span className="block font-semibold">{c.title}</span>
                          </label>
                          <p className="mt-1 text-ink-2">{c.detail}</p>
                          {c.goal && (
                            <p className="mt-1">
                              <span className="text-ink-3">Mục tiêu: </span>
                              {c.goal}
                            </p>
                          )}
                          {origin && (
                            <p className="mt-1 text-[14px] text-ink-3">Từ dòng y lệnh: {origin}</p>
                          )}
                          <div className="mt-2">
                            <EvidenceList ids={c.sourceIds} />
                          </div>
                        </div>
                        <StatusLabel kind={on ? 'confirmed' : 'ai'} label={on ? 'Đã chọn' : 'AI đề xuất'} />
                      </div>
                    </li>
                  )
                })}
              </ul>

              <form
                className="rounded-lg border border-line bg-surface p-4"
                onSubmit={(e) => {
                  e.preventDefault()
                  addExtra()
                }}
              >
                <label htmlFor="extra" className="block text-sm font-semibold">Viết thêm đầu mục</label>
                <div className="mt-2 flex flex-col gap-2 sm:flex-row">
                  <input
                    id="extra"
                    type="text"
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                    className="min-w-0 flex-1 rounded-md border border-line-strong bg-surface px-2.5 py-1.5"
                  />
                  <button type="submit" className={btn}>
                    <Plus size={15} aria-hidden />
                    Thêm
                  </button>
                </div>
                <p className="mt-1.5 text-[13px] text-ink-3">
                  Nếu nội dung cần chỉ định y khoa (thuốc, truyền dịch, chế độ ăn, xét nghiệm), hệ thống chuyển thành đề nghị gửi bác sĩ.
                </p>
              </form>
            </div>
          ) : (
            <div className="fade-in mt-4 space-y-4">
              <p className="text-ink-2">Bác sĩ xem kế hoạch của điều dưỡng và có thể góp ý. Không sửa đầu mục.</p>
              <div className="rounded-lg border border-line bg-surface p-4">
                <h3 className="text-sm font-semibold">Kế hoạch điều dưỡng hiện tại</h3>
                {selectedItems.length + extraInPlan.length === 0 ? (
                  <p className="mt-2 text-ink-2">Điều dưỡng chưa chọn đầu mục nào.</p>
                ) : (
                  <ul className="mt-2 space-y-1.5">
                    {selectedItems.map((c) => (
                      <li key={c.id}>
                        {c.title} <StatusLabel kind="ai" label="Từ AI" className="ml-1" />
                      </li>
                    ))}
                    {extraInPlan.map((e) => (
                      <li key={e.id}>
                        {e.text} <StatusLabel kind="added" className="ml-1" />
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              <div className="rounded-lg border border-line bg-surface p-4">
                <h3 className="text-sm font-semibold">Đề nghị điều dưỡng gửi tới bác sĩ</h3>
                {requests.size + extraRequests.length === 0 ? (
                  <p className="mt-2 text-ink-2">Chưa có đề nghị.</p>
                ) : (
                  <ul className="mt-2 space-y-1.5">
                    {carePlanItems
                      .filter((c) => requests.has(c.id))
                      .map((c) => (
                        <li key={c.id}>{c.title}</li>
                      ))}
                    {extraRequests.map((e) => (
                      <li key={e.id}>{e.text}</li>
                    ))}
                  </ul>
                )}
              </div>
              <form
                className="rounded-lg border border-line bg-surface p-4"
                onSubmit={(e) => {
                  e.preventDefault()
                  const t = doctorDraft.trim()
                  if (!t) return
                  setDoctorNotes((p) => [...p, t])
                  setDoctorDraft('')
                }}
              >
                <label htmlFor="dn" className="block text-sm font-semibold">Góp ý của bác sĩ</label>
                <div className="mt-2 flex flex-col gap-2 sm:flex-row">
                  <input
                    id="dn"
                    type="text"
                    value={doctorDraft}
                    onChange={(e) => setDoctorDraft(e.target.value)}
                    className="min-w-0 flex-1 rounded-md border border-line-strong bg-surface px-2.5 py-1.5"
                  />
                  <button type="submit" className={btn}>
                    <Send size={15} aria-hidden />
                    Gửi góp ý
                  </button>
                </div>
                {doctorNotes.length > 0 && (
                  <ul className="mt-3 space-y-1.5 text-[15px]">
                    {doctorNotes.map((n, i) => (
                      <li key={i} className="border-l border-line-strong pl-3">{n}</li>
                    ))}
                  </ul>
                )}
              </form>
            </div>
          )}
        </>
      )}
    </Section>
  )
}
