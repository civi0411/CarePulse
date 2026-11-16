import {
  CalendarClock,
  CheckCircle2,
  CheckSquare,
  ClipboardList,
  Lock,
  Plus,
  Send,
  ShieldAlert,
} from 'lucide-react'
import { useState, type Dispatch } from 'react'
import { EvidenceList } from '../components/EvidenceChip'
import { StatusLabel } from '../components/StatusLabel'
import { isFinal, type ReviewAction, type ReviewState } from '../lib/review'
import { carePlanItems, medicalOrderKeywords } from '../mock/carePlan'
import { orderLines } from '../mock/orders'
import type { RoleId } from '../types'

const btn =
  'inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface px-3 py-1.5 text-[14px] font-medium text-ink hover:border-ink disabled:opacity-50'
const btnPrimary =
  'inline-flex items-center gap-1.5 rounded-md border border-ink bg-ink px-3 py-1.5 text-[14px] font-medium text-surface hover:bg-ink-2 disabled:opacity-50'

interface Extra {
  id: number
  text: string
  needsOrder: boolean
}

interface ShiftTask {
  id: string
  time: string
  title: string
  category: 'vital' | 'med' | 'monitor'
  detail: string
  fiveRights?: string[]
  completed: boolean
}

const initialTasks: ShiftTask[] = [
  {
    id: 't-0800',
    time: '08:00',
    title: 'Đo dấu hiệu sinh tồn & Kiểm tra Oxy kính',
    category: 'vital',
    detail: 'Đo nhiệt độ, SpO₂, nhịp thở, mạch, HA. Duy trì thở oxy 2 L/phút qua kính mũi, đích SpO₂ 94–98%.',
    completed: true,
  },
  {
    id: 't-0830',
    time: '08:30',
    title: 'Tiêm Ceftriaxone 1g TMC chậm (Liều 1)',
    category: 'med',
    detail: 'Tiêm tĩnh mạch chậm trong 3–5 phút. Quan sát sát dấu hiệu phát ban dát sẩn hoặc phản vệ sau tiêm (tiền sử dị ứng penicillin nhẹ).',
    fiveRights: ['Đúng bệnh nhân: Nguyễn Văn An (PID 10023187)', 'Đúng thuốc: Ceftriaxone 1g', 'Đúng liều: 1 lọ 1g', 'Đúng đường: TMC chậm', 'Đúng thời gian: 08:30 sáng'],
    completed: false,
  },
  {
    id: 't-0900',
    time: '09:00',
    title: 'Cho uống Azithromycin 500mg',
    category: 'med',
    detail: 'Cho uống 1 viên 500mg sau khi ăn sáng. Dặn người bệnh uống nguyên viên cùng nhiều nước.',
    fiveRights: ['Đúng bệnh nhân: Nguyễn Văn An', 'Đúng thuốc: Azithromycin 500mg', 'Đúng liều: 1 viên', 'Đúng đường: Uống', 'Đúng thời gian: 09:00'],
    completed: false,
  },
  {
    id: 't-1400',
    time: '14:00',
    title: 'Theo dõi sốt & Đánh giá dùng Paracetamol',
    category: 'monitor',
    detail: 'Đo lại nhiệt độ. Nếu sốt > 38.5°C: cho dùng Paracetamol 500mg (1 viên uống, cách liều trước tối thiểu 6h, tối đa 4 viên/24h).',
    completed: false,
  },
]

export function PlanStage({
  state,
  dispatch,
  role,
}: {
  state: ReviewState
  dispatch: Dispatch<ReviewAction>
  role: RoleId
}) {
  const final = isFinal(state)
  const view = role === 'doctor' ? 'doctor' : 'nurse'
  const [subTab, setSubTab] = useState<'nanda' | 'timeline'>('nanda')
  const [picked, setPicked] = useState<Set<string>>(new Set(['c1', 'c2', 'c3', 'c4', 'c5']))
  const [extras, setExtras] = useState<Extra[]>([])
  const [text, setText] = useState('')
  const [requests, setRequests] = useState<Set<string>>(new Set())
  const [doctorNotes, setDoctorNotes] = useState<string[]>([])
  const [doctorDraft, setDoctorDraft] = useState('')
  const [tasks, setTasks] = useState<ShiftTask[]>(initialTasks)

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

  const toggleTask = (id: string) => {
    setTasks((prev) =>
      prev.map((tk) => (tk.id === id ? { ...tk, completed: !tk.completed } : tk))
    )
  }

  const selectedItems = carePlanItems.filter((c) => picked.has(c.id))
  const extraInPlan = extras.filter((e) => !e.needsOrder)
  const extraRequests = extras.filter((e) => e.needsOrder)

  return (
    <div className="space-y-4">
      {!final ? (
        <div className="rounded-lg border border-line-strong bg-sunken p-5">
          <p className="flex items-center gap-2 font-semibold text-ink">
            <Lock size={16} aria-hidden />
            Kế hoạch Điều dưỡng chưa mở
          </p>
          <p className="mt-1 max-w-[62ch] text-[15px] text-ink-2">
            Theo nguyên tắc an toàn, kế hoạch điều dưỡng chỉ được lập sau khi toàn bộ y lệnh được cả Bác sĩ và Điều dưỡng cùng xác nhận (GATE 4). Hãy hoàn tất xác nhận ở tab "Hỗ trợ viết y lệnh", hoặc bấm chốt nhanh dưới đây để xem thử.
          </p>
          <button
            type="button"
            className={`${btnPrimary} mt-3`}
            onClick={() => dispatch({ type: 'finalizeDemo' })}
          >
            Chốt nhanh y lệnh để xem thử (Demo Fast-Forward)
          </button>
        </div>
      ) : (
        <>
          {/* Sub Navigation: NANDA Plan vs Hourly Shift Timeline */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-2">
            <div className="inline-flex rounded-md border border-line bg-surface p-0.5">
              <button
                type="button"
                onClick={() => setSubTab('nanda')}
                className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-[14px] font-medium ${subTab === 'nanda' ? 'bg-ink text-surface' : 'text-ink-2 hover:bg-sunken'}`}
              >
                <ClipboardList size={15} aria-hidden />
                Kế hoạch Chăm sóc (NANDA-I / NIC / NOC)
              </button>
              <button
                type="button"
                onClick={() => setSubTab('timeline')}
                className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-[14px] font-medium ${subTab === 'timeline' ? 'bg-ink text-surface' : 'text-ink-2 hover:bg-sunken'}`}
              >
                <CalendarClock size={15} aria-hidden />
                Lịch Thực hiện Ca trực &amp; 5 Đúng
              </button>
            </div>

            <span className="text-[14px] text-ink-3">
              Y lệnh đã chốt · Đã tạo {carePlanItems.length - 1} mục chăm sóc
            </span>
          </div>

          {/* TAB 1: NANDA-I Care Plan */}
          {subTab === 'nanda' && (
            <div>
              {view === 'nurse' ? (
                <div className="fade-in space-y-4">
                  <ul className="space-y-3">
                    {carePlanItems.map((c) => {
                      const origin = c.fromOrderIds
                        .map((id) => orderLines.find((o) => o.id === id)?.title)
                        .filter(Boolean)
                        .join(', ')

                      if (c.needsMedicalOrder) {
                        const sent = requests.has(c.id)
                        return (
                          <li
                            key={c.id}
                            className="rounded-lg border-2 border-line-strong bg-sunken p-4"
                          >
                            <div className="flex flex-wrap items-start justify-between gap-2">
                              <div>
                                <span className="font-mono text-xs font-bold text-ink-3">
                                  {c.id.toUpperCase()} · {c.kind}
                                </span>
                                <p className="text-base font-semibold text-ink">{c.title}</p>
                              </div>
                              <StatusLabel kind="watch" label="Cần chỉ định y khoa (Bác sĩ)" />
                            </div>
                            <p className="mt-1 text-[14px] text-ink-2">{c.detail}</p>
                            <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-2.5">
                              <span className="text-[13px] text-ink-3">
                                Giới hạn thẩm quyền (Bất biến #6): Điều dưỡng không được tự ý thực hiện.
                              </span>
                              <div className="flex items-center gap-2">
                                <button
                                  type="button"
                                  className={btn}
                                  disabled={sent}
                                  onClick={() => setRequests((p) => new Set(p).add(c.id))}
                                >
                                  <Send size={14} aria-hidden />
                                  {sent ? 'Đã gửi đề nghị tới Bác sĩ' : 'Gửi đề nghị tới Bác sĩ'}
                                </button>
                                <EvidenceList ids={c.sourceIds} />
                              </div>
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
                                <span className="block text-[13px] text-ink-3">
                                  {c.id.toUpperCase()} · {c.kind}
                                </span>
                                <span className="block font-semibold text-ink">{c.title}</span>
                              </label>
                              <p className="mt-1 text-[14px] text-ink-2">{c.detail}</p>
                              {c.goal && (
                                <p className="mt-1 text-[14px]">
                                  <span className="font-medium text-ink">Mục tiêu (NOC): </span>
                                  <span className="text-ink-2">{c.goal}</span>
                                </p>
                              )}
                              {origin && (
                                <p className="mt-1 text-[13px] text-ink-3">
                                  Rút trích từ y lệnh: {origin}
                                </p>
                              )}
                              <div className="mt-2.5">
                                <EvidenceList ids={c.sourceIds} />
                              </div>
                            </div>
                            <StatusLabel
                              kind={on ? 'confirmed' : 'ai'}
                              label={on ? 'Đã chọn' : 'AI đề xuất'}
                            />
                          </div>
                        </li>
                      )
                    })}
                  </ul>

                  {/* Add Extra Nursing Intervention */}
                  <form
                    className="rounded-lg border border-line bg-surface p-4"
                    onSubmit={(e) => {
                      e.preventDefault()
                      addExtra()
                    }}
                  >
                    <label htmlFor="extra" className="block text-sm font-semibold text-ink">
                      Viết thêm đầu mục chăm sóc
                    </label>
                    <div className="mt-2 flex flex-col gap-2 sm:flex-row">
                      <input
                        id="extra"
                        type="text"
                        placeholder="Ví dụ: Hướng dẫn người bệnh tập thở sâu, hoặc Bù dịch NaCl 0.9%..."
                        value={text}
                        onChange={(e) => setText(e.target.value)}
                        className="min-w-0 flex-1 rounded-md border border-line-strong bg-surface px-3 py-1.5 text-[14px]"
                      />
                      <button type="submit" className={btn}>
                        <Plus size={15} aria-hidden />
                        Thêm
                      </button>
                    </div>
                    <p className="mt-1.5 text-[13px] text-ink-3">
                      Hệ thống tự động phát hiện: nếu nội dung nhập chứa từ khóa chỉ định y khoa (truyền dịch, kháng sinh, thuốc, xét nghiệm), mục này sẽ tự động chuyển thành đề nghị gửi Bác sĩ.
                    </p>
                  </form>
                </div>
              ) : (
                /* Doctor View */
                <div className="fade-in space-y-4">
                  <div className="rounded-md border border-line bg-sunken p-3 text-[14px] text-ink-2">
                    <ShieldAlert size={15} className="mr-1.5 inline text-ink-3" aria-hidden />
                    Bác sĩ theo dõi kế hoạch chăm sóc của Điều dưỡng, duyệt các đề nghị y khoa và góp ý lâm sàng nếu cần.
                  </div>

                  <div className="rounded-lg border border-line bg-surface p-4">
                    <h3 className="text-sm font-semibold text-ink">
                      Kế hoạch chăm sóc điều dưỡng đang áp dụng ({selectedItems.length + extraInPlan.length} mục)
                    </h3>
                    <ul className="mt-2.5 space-y-2 text-[14px]">
                      {selectedItems.map((c) => (
                        <li key={c.id} className="flex items-center justify-between border-b border-line/60 pb-1.5">
                          <span>{c.title}</span>
                          <StatusLabel kind="confirmed" label="Đang thực hiện" />
                        </li>
                      ))}
                      {extraInPlan.map((e) => (
                        <li key={e.id} className="flex items-center justify-between border-b border-line/60 pb-1.5">
                          <span>{e.text}</span>
                          <StatusLabel kind="added" label="Điều dưỡng thêm" />
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="rounded-lg border border-line bg-surface p-4">
                    <h3 className="text-sm font-semibold text-ink">
                      Đề nghị y khoa từ Điều dưỡng gửi lên Bác sĩ
                    </h3>
                    {requests.size + extraRequests.length === 0 ? (
                      <p className="mt-2 text-[14px] text-ink-3">Chưa có đề nghị y khoa nào từ Điều dưỡng.</p>
                    ) : (
                      <ul className="mt-2.5 space-y-2 text-[14px]">
                        {carePlanItems
                          .filter((c) => requests.has(c.id))
                          .map((c) => (
                            <li key={c.id} className="rounded-md border border-line bg-sunken p-3">
                              <p className="font-semibold text-ink">{c.title}</p>
                              <p className="text-ink-2">{c.detail}</p>
                            </li>
                          ))}
                      </ul>
                    )}
                  </div>

                  {/* Doctor Directive Note */}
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
                    <label htmlFor="dn" className="block text-sm font-semibold text-ink">
                      Chỉ đạo / Góp ý của Bác sĩ cho kíp trực
                    </label>
                    <div className="mt-2 flex flex-col gap-2 sm:flex-row">
                      <input
                        id="dn"
                        type="text"
                        placeholder="Ví dụ: Chú ý SpO2 nếu hạ dưới 92% thì nâng oxy kính lên 3L/p và báo bác sĩ..."
                        value={doctorDraft}
                        onChange={(e) => setDoctorDraft(e.target.value)}
                        className="min-w-0 flex-1 rounded-md border border-line-strong bg-surface px-3 py-1.5 text-[14px]"
                      />
                      <button type="submit" className={btn}>
                        <Send size={15} aria-hidden />
                        Gửi chỉ đạo
                      </button>
                    </div>
                    {doctorNotes.length > 0 && (
                      <ul className="mt-3 space-y-1.5 text-[14px]">
                        {doctorNotes.map((n, i) => (
                          <li key={i} className="border-l-2 border-ink pl-3 text-ink">
                            {n}
                          </li>
                        ))}
                      </ul>
                    )}
                  </form>
                </div>
              )}
            </div>
          )}

          {/* TAB 2: Hourly Shift Timeline & 5 Rights */}
          {subTab === 'timeline' && (
            <div className="fade-in space-y-4">
              <div className="rounded-lg border border-line bg-surface p-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
                  <div>
                    <h3 className="text-base font-semibold text-ink">
                      Lịch Thực Hiện Theo Giờ (Ca Sáng 07:00 – 15:00)
                    </h3>
                    <p className="text-[13px] text-ink-3">
                      Tự động phân rã từ 5 dòng y lệnh và các mục chăm sóc NANDA-I đã chọn
                    </p>
                  </div>
                  <span className="text-[13px] font-semibold text-ink-2">
                    Tiến độ ca: {tasks.filter((t) => t.completed).length} / {tasks.length} mục
                  </span>
                </div>

                <div className="mt-4 space-y-3">
                  {tasks.map((task) => (
                    <div
                      key={task.id}
                      className={`rounded-lg border p-4 transition-colors ${task.completed ? 'border-ok/60 bg-ok-bg/20' : 'border-line bg-surface'}`}
                    >
                      <div className="flex items-start gap-3">
                        <button
                          type="button"
                          onClick={() => toggleTask(task.id)}
                          className="mt-0.5 text-ink hover:opacity-80"
                          aria-label={`Đánh dấu ${task.title}`}
                        >
                          {task.completed ? (
                            <CheckCircle2 size={20} className="text-ok" aria-hidden />
                          ) : (
                            <CheckSquare size={20} className="text-ink-3" aria-hidden />
                          )}
                        </button>

                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex items-center gap-2">
                              <span className="tnum font-mono text-[13px] font-bold text-ink">
                                [{task.time}]
                              </span>
                              <h4 className="text-[15px] font-semibold text-ink">{task.title}</h4>
                            </div>
                            <StatusLabel
                              kind={task.completed ? 'confirmed' : 'pending'}
                              label={task.completed ? 'Đã thực hiện' : 'Chờ thực hiện'}
                            />
                          </div>

                          <p className="mt-1 text-[14px] text-ink-2">{task.detail}</p>

                          {task.fiveRights && (
                            <div className="mt-2.5 rounded-md border border-line bg-sunken p-2.5 text-[13px]">
                              <span className="font-semibold text-ink">Kiểm tra 5 Đúng trước khi dùng thuốc:</span>
                              <ul className="mt-1 list-disc space-y-0.5 pl-4 text-ink-2">
                                {task.fiveRights.map((r, i) => (
                                  <li key={i}>{r}</li>
                                ))}
                              </ul>
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}
