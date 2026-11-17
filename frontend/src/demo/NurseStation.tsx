import {
  CalendarClock,
  Check,
  CheckCircle2,
  CheckSquare,
  ClipboardList,
  FileText,
  Plus,
  Send,
} from 'lucide-react'
import { useState, type Dispatch } from 'react'
import { EvidenceList } from '../components/EvidenceChip'
import { StatusLabel } from '../components/StatusLabel'
import {
  confirmedCount,
  isFinal,
  type ReviewAction,
  type ReviewState,
} from '../lib/review'
import { carePlanItems, medicalOrderKeywords } from '../mock/carePlan'
import { orderLines } from '../mock/orders'
import type { NurseRequest } from './DoctorWorkstation'
import { PatientPanel } from './PatientPanel'

const btn =
  'inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface px-3 py-1.5 text-[14px] font-medium text-ink hover:border-ink disabled:opacity-50'
const btnPrimary =
  'inline-flex items-center gap-1.5 rounded-md border border-ink bg-ink px-3 py-1.5 text-[14px] font-medium text-surface hover:bg-ink-2 disabled:opacity-50'

interface ShiftTask {
  id: string
  time: string
  title: string
  category: 'vital' | 'med' | 'monitor'
  detail: string
  fiveRights?: string[]
  completed: boolean
  completedAt?: string
}

const initialTasks: ShiftTask[] = [
  {
    id: 't-0800',
    time: '08:00',
    title: 'Đo dấu hiệu sinh tồn & Kiểm tra Oxy kính',
    category: 'vital',
    detail: 'Đo nhiệt độ, SpO₂, nhịp thở, mạch, HA. Duy trì thở oxy 2 L/phút qua kính mũi, đích SpO₂ 94–98%.',
    completed: true,
    completedAt: '08:05',
  },
  {
    id: 't-0830',
    time: '08:30',
    title: 'Tiêm Ceftriaxone 1g TMC chậm (Liều 1)',
    category: 'med',
    detail: 'Tiêm tĩnh mạch chậm trong 3–5 phút. Quan sát sát dấu hiệu phát ban dát sẩn hoặc phản vệ sau tiêm (tiền sử dị ứng penicillin nhẹ).',
    fiveRights: [
      'Đúng bệnh nhân: Nguyễn Văn An (PID 10023187)',
      'Đúng thuốc: Ceftriaxone 1g',
      'Đúng liều: 1 lọ 1g',
      'Đúng đường dùng: TMC chậm (3-5 phút)',
      'Đúng thời gian: 08:30 sáng',
    ],
    completed: false,
  },
  {
    id: 't-0900',
    time: '09:00',
    title: 'Cho uống Azithromycin 500mg',
    category: 'med',
    detail: 'Cho uống 1 viên 500mg sau ăn sáng. Dặn người bệnh uống nguyên viên cùng nước ấm.',
    fiveRights: [
      'Đúng bệnh nhân: Nguyễn Văn An',
      'Đúng thuốc: Azithromycin 500mg',
      'Đúng liều: 1 viên 500mg',
      'Đúng đường: Uống sau ăn',
      'Đúng thời gian: 09:00 sáng',
    ],
    completed: false,
  },
  {
    id: 't-1400',
    time: '14:00',
    title: 'Theo dõi sốt & Lấy mẫu máu kiểm tra INR',
    category: 'monitor',
    detail: 'Đo lại nhiệt độ (cho dùng Paracetamol 500mg nếu sốt > 38.5°C). Phối hợp lấy mẫu máu tĩnh mạch kiểm tra lại INR và Creatinine sau 48h.',
    completed: false,
  },
]

interface NurseStationProps {
  visitId: string
  pid: string
  state: ReviewState
  dispatch: Dispatch<ReviewAction>
  nurseRequests: NurseRequest[]
  onSendNurseRequest: (req: Omit<NurseRequest, 'id' | 'time' | 'status'>) => void
  onOpenVisit: (id: string) => void
  onSwitchToDoctor: () => void
}

export function NurseStation({
  visitId,
  pid,
  state,
  dispatch,
  nurseRequests,
  onSendNurseRequest,
  onOpenVisit,
  onSwitchToDoctor,
}: NurseStationProps) {
  const [activeTab, setActiveTab] = useState<'orders_review' | 'care_plan' | 'emar'>('emar')
  const [picked, setPicked] = useState<Set<string>>(new Set(['c1', 'c2', 'c3', 'c4', 'c5']))
  const [tasks, setTasks] = useState<ShiftTask[]>(initialTasks)
  const [extraText, setExtraText] = useState('')
  const [commentDraft, setCommentDraft] = useState<Record<string, string>>({})
  const [activeCommentId, setActiveCommentId] = useState<string | null>(null)

  const final = isFinal(state)
  const totalLines = orderLines.length
  const nurseConfirmedCount = confirmedCount(state, 'nurse')
  const docConfirmedCount = confirmedCount(state, 'doctor')

  const toggleTask = (id: string) => {
    setTasks((prev) =>
      prev.map((t) =>
        t.id === id
          ? {
              ...t,
              completed: !t.completed,
              completedAt: !t.completed ? new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }) : undefined,
            }
          : t
      )
    )
  }

  const toggleCarePlan = (id: string) => {
    setPicked((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const handleAddExtraCarePlan = () => {
    const text = extraText.trim()
    if (!text) return
    const isOrderReq = medicalOrderKeywords.some((k) => text.toLowerCase().includes(k))

    if (isOrderReq) {
      onSendNurseRequest({
        title: text,
        detail: 'Điều dưỡng đề xuất can thiệp cần y lệnh bác sĩ khi chăm sóc tại giường.',
      })
    }
    setExtraText('')
  }

  const handleSendComment = (lineId: string) => {
    const text = commentDraft[lineId]?.trim()
    if (!text) return
    dispatch({ type: 'comment', lineId, role: 'nurse', text })
    setActiveCommentId(null)
  }

  return (
    <div className="grid gap-5 lg:grid-cols-[18.5rem_minmax(0,1fr)] items-start">
      {/* Sticky Left: Patient Summary EMR */}
      <div className="lg:sticky lg:top-4 self-start">
        <PatientPanel visitId={visitId} pid={pid} onOpenVisit={onOpenVisit} />
      </div>

      {/* Main Bedside Tablet Nurse Station */}
      <div className="min-w-0 space-y-4">
        {/* Tablet Top Status Header */}
        <div className="rounded-lg border border-line bg-surface p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <span className="flex size-3 rounded-full bg-ok animate-pulse" />
              <div>
                <h2 className="text-base font-bold text-ink">Máy Tính Bảng Điều Dưỡng Đầu Giường</h2>
                <p className="text-[13px] text-ink-2">
                  ĐD. Lê Thị Mai · Ca trực sáng (Phòng 402 - Giường 08)
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <span className="text-[13px] text-ink-3">
                Tiến độ thực hiện ca: <strong className="tnum text-ink">{tasks.filter((t) => t.completed).length}/{tasks.length}</strong>
              </span>
              <button
                type="button"
                onClick={onSwitchToDoctor}
                className="hidden sm:inline-flex items-center gap-1 text-xs text-ink-3 underline hover:text-ink ml-2"
              >
                Chuyển trạm Bác sĩ
              </button>
            </div>
          </div>
        </div>

        {/* Nurse Navigation Bar */}
        <div className="rounded-lg border border-line bg-surface p-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => setActiveTab('emar')}
              className={`inline-flex items-center gap-1.5 rounded-md px-3.5 py-2 text-[14px] font-medium transition-colors ${
                activeTab === 'emar' ? 'bg-ink text-surface' : 'text-ink-2 hover:bg-sunken'
              }`}
            >
              <CalendarClock size={16} />
              <span>1. Lịch Tiêm Thuốc &amp; 5 Đúng (eMAR)</span>
            </button>

            <button
              type="button"
              onClick={() => setActiveTab('care_plan')}
              className={`inline-flex items-center gap-1.5 rounded-md px-3.5 py-2 text-[14px] font-medium transition-colors ${
                activeTab === 'care_plan' ? 'bg-ink text-surface' : 'text-ink-2 hover:bg-sunken'
              }`}
            >
              <ClipboardList size={16} />
              <span>2. Kế hoạch Chăm sóc NANDA-I</span>
              {nurseRequests.length > 0 && (
                <span className="rounded-full bg-sunken border border-line px-1.5 py-0.2 font-mono text-[10px] text-ink font-semibold">
                  {nurseRequests.length} đề xuất
                </span>
              )}
            </button>

            <button
              type="button"
              onClick={() => setActiveTab('orders_review')}
              className={`inline-flex items-center gap-1.5 rounded-md px-3.5 py-2 text-[14px] font-medium transition-colors ${
                activeTab === 'orders_review' ? 'bg-ink text-surface' : 'text-ink-2 hover:bg-sunken'
              }`}
            >
              <FileText size={16} />
              <span>3. Ký Nhận Y Lệnh Bác Sĩ (GATE 4)</span>
              <span className="font-mono text-xs opacity-75">({nurseConfirmedCount}/{totalLines})</span>
            </button>
          </div>
        </div>

        {/* TAB 1: eMAR HOURLY TIMELINE & 5 RIGHTS */}
        {activeTab === 'emar' && (
          <div className="space-y-4 fade-in">
            <div className="rounded-lg border border-line bg-surface p-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
                <div>
                  <h3 className="text-base font-semibold text-ink">
                    Lịch Thực Hiện Can Thiệp Theo Giờ (Ca Sáng 07:00 – 15:00)
                  </h3>
                  <p className="text-[13px] text-ink-3">
                    Phân rã tự động từ Y lệnh đã chốt và Kế hoạch NANDA-I
                  </p>
                </div>
                <StatusLabel kind="confirmed" label="Ca trực đang diễn ra" />
              </div>

              <div className="mt-4 space-y-3">
                {tasks.map((task) => (
                  <div
                    key={task.id}
                    className={`rounded-lg border p-4 transition-colors ${
                      task.completed ? 'border-ok/60 bg-ok-bg/25' : 'border-line bg-surface'
                    }`}
                  >
                    <div className="flex items-start gap-3.5">
                      <button
                        type="button"
                        onClick={() => toggleTask(task.id)}
                        className="mt-0.5 text-ink hover:opacity-80"
                        aria-label={`Đánh dấu ${task.title}`}
                      >
                        {task.completed ? (
                          <CheckCircle2 size={24} className="text-ok" />
                        ) : (
                          <CheckSquare size={24} className="text-ink-3" />
                        )}
                      </button>

                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="tnum font-mono text-[14px] font-bold text-ink">
                              [{task.time}]
                            </span>
                            <h4 className="text-[15px] font-bold text-ink">{task.title}</h4>
                          </div>

                          <StatusLabel
                            kind={task.completed ? 'confirmed' : 'pending'}
                            label={task.completed ? `Đã thực hiện lúc ${task.completedAt || task.time}` : 'Chờ thực hiện'}
                          />
                        </div>

                        <p className="mt-1 text-[14px] text-ink-2">{task.detail}</p>

                        {/* 5 Rights Verification Checklist */}
                        {task.fiveRights && (
                          <div className="mt-3 rounded-md border border-line bg-sunken p-3 text-[13px]">
                            <span className="font-semibold text-ink">Kiểm tra 5 Đúng (Bedside 5 Rights Check):</span>
                            <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-ink-2">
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

        {/* TAB 2: NANDA-I CARE PLAN & ORDER-REQUIRED REQUESTS */}
        {activeTab === 'care_plan' && (
          <div className="space-y-4 fade-in">
            <div className="rounded-lg border border-line bg-surface p-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
                <div>
                  <h3 className="text-base font-semibold text-ink">
                    Kế Hoạch Chăm Sóc Điều Dưỡng (NANDA-I / NIC / NOC)
                  </h3>
                  <p className="text-[13px] text-ink-3">
                    Được sinh tự động từ các dòng Y lệnh đã chốt (Bảo tồn phân định thẩm quyền - Bất biến #6)
                  </p>
                </div>
                <span className="text-[13px] text-ink-2">
                  Đã chọn: <strong className="tnum font-bold text-ink">{picked.size}</strong> mục tự chủ
                </span>
              </div>

              <ul className="mt-4 space-y-3">
                {carePlanItems.map((c) => {
                  const on = picked.has(c.id)

                  // Order-Required boundary (C9 - Fluid Resuscitation)
                  if (c.needsMedicalOrder) {
                    const existingReq = nurseRequests.find((r) => r.title.includes(c.title))
                    const isSent = Boolean(existingReq)
                    const isApproved = existingReq?.status === 'approved'

                    return (
                      <li key={c.id} className="rounded-lg border-2 border-line-strong bg-sunken p-4">
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div>
                            <span className="font-mono text-xs font-bold text-ink-3">
                              {c.id.toUpperCase()} · {c.kind}
                            </span>
                            <h4 className="text-base font-bold text-ink">{c.title}</h4>
                          </div>
                          <StatusLabel
                            kind={isApproved ? 'confirmed' : 'watch'}
                            label={isApproved ? 'Bác sĩ đã phê duyệt' : 'Cần chỉ định y khoa (Bác sĩ)'}
                          />
                        </div>

                        <p className="mt-1 text-[14px] text-ink-2">{c.detail}</p>

                        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-2.5">
                          <span className="text-[12px] text-ink-3">
                            Giới hạn thẩm quyền: Can thiệp này thuộc thẩm quyền Bác sĩ.
                          </span>

                          <div className="flex items-center gap-2">
                            <button
                              type="button"
                              disabled={isSent}
                              onClick={() =>
                                onSendNurseRequest({
                                  title: c.title,
                                  detail: c.detail,
                                })
                              }
                              className={btn}
                            >
                              <Send size={14} />
                              {isApproved
                                ? 'Đã được Bác sĩ duyệt'
                                : isSent
                                ? 'Đã gửi đề xuất lên Bác sĩ'
                                : 'Gửi đề xuất y khoa tới Bác sĩ'}
                            </button>
                            <EvidenceList ids={c.sourceIds} />
                          </div>
                        </div>
                      </li>
                    )
                  }

                  return (
                    <li key={c.id} className="rounded-lg border border-line bg-surface p-4">
                      <div className="flex items-start gap-3">
                        <input
                          id={`nanda-${c.id}`}
                          type="checkbox"
                          checked={on}
                          onChange={() => toggleCarePlan(c.id)}
                          className="mt-1 size-4 accent-ink"
                        />
                        <div className="min-w-0 flex-1">
                          <label htmlFor={`nanda-${c.id}`} className="block cursor-pointer">
                            <span className="text-xs font-mono text-ink-3">{c.id.toUpperCase()} · {c.kind}</span>
                            <h4 className="font-semibold text-ink">{c.title}</h4>
                          </label>
                          <p className="mt-1 text-[14px] text-ink-2">{c.detail}</p>
                          {c.goal && (
                            <p className="mt-1 text-[13px]">
                              <span className="font-medium text-ink">Mục tiêu (NOC): </span>
                              <span className="text-ink-2">{c.goal}</span>
                            </p>
                          )}
                          <div className="mt-2"><EvidenceList ids={c.sourceIds} /></div>
                        </div>

                        <StatusLabel
                          kind={on ? 'confirmed' : 'ai'}
                          label={on ? 'Đã chọn áp dụng' : 'AI gợi ý'}
                        />
                      </div>
                    </li>
                  )
                })}
              </ul>

              {/* Add Custom Care Intervention Form */}
              <div className="mt-4 border-t border-line pt-3">
                <label className="block text-xs font-semibold text-ink">
                  Viết thêm đầu mục chăm sóc / Đề xuất can thiệp
                </label>
                <div className="mt-1.5 flex gap-2">
                  <input
                    type="text"
                    value={extraText}
                    onChange={(e) => setExtraText(e.target.value)}
                    placeholder="Ví dụ: Đề nghị bù dịch Ringer Lactate 500ml hoặc Vỗ rung lồng ngực..."
                    className="flex-1 rounded-md border border-line bg-surface px-3 py-1.5 text-[14px]"
                  />
                  <button type="button" onClick={handleAddExtraCarePlan} className={btnPrimary}>
                    <Plus size={15} /> Thêm vào kế hoạch
                  </button>
                </div>
                <p className="mt-1 text-[12px] text-ink-3">
                  Nếu nội dung chứa từ khóa cần y lệnh (truyền dịch, thuốc, xét nghiệm), hệ thống tự động chuyển thành đề xuất gửi Bác sĩ điều trị.
                </p>
              </div>
            </div>
          </div>
        )}

        {/* TAB 3: RECEIVE & SIGN DOCTOR'S ORDERS (GATE 4) */}
        {activeTab === 'orders_review' && (
          <div className="space-y-4 fade-in">
            <div className="rounded-lg border border-line bg-surface p-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
                <div>
                  <h3 className="text-base font-semibold text-ink">
                    Rà Soát &amp; Xác Nhận Khả Năng Thực Hiện Y Lệnh (GATE_4)
                  </h3>
                  <p className="text-[13px] text-ink-3">
                    Bác sĩ đã duyệt: <strong className="tnum font-bold text-ink">{docConfirmedCount}/{totalLines}</strong> dòng · Điều dưỡng đã ký: <strong className="tnum font-bold text-ink">{nurseConfirmedCount}/{totalLines}</strong> dòng
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <StatusLabel
                    kind={final ? 'confirmed' : 'pending'}
                    label={final ? 'Y lệnh đã chính thức (GATE 4 Đạt)' : 'Chờ hoàn tất GATE 4'}
                  />
                  <button
                    type="button"
                    onClick={() => dispatch({ type: 'confirmAll', role: 'nurse' })}
                    className={btnPrimary}
                  >
                    <Check size={14} /> Điều dưỡng ký tất cả dòng
                  </button>
                </div>
              </div>

              <ol className="mt-4 space-y-3">
                {orderLines.map((l) => {
                  const lineState = state.lines[l.id]
                  const nurseConf = lineState?.conf.nurse === 'confirmed'
                  const docConf = lineState?.conf.doctor === 'confirmed'

                  return (
                    <li key={l.id} className="rounded-lg border border-line bg-surface p-4">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <span className="font-mono text-xs font-semibold text-ink-3">{l.id} · {l.category}</span>
                          <h4 className="text-[15px] font-bold text-ink">{l.title}</h4>
                          <p className="mt-0.5 text-[14px] text-ink font-medium">{lineState?.detail}</p>
                        </div>

                        <div className="flex items-center gap-2">
                          <StatusLabel
                            kind={docConf ? 'confirmed' : 'pending'}
                            label={docConf ? 'Bác sĩ: Đã duyệt' : 'Bác sĩ: Chờ duyệt'}
                          />
                          <StatusLabel
                            kind={nurseConf ? 'confirmed' : 'pending'}
                            label={nurseConf ? 'Điều dưỡng: Đã xác nhận' : 'Chờ điều dưỡng ký'}
                          />
                        </div>
                      </div>

                      <div className="mt-2.5 rounded-md border border-line bg-sunken p-2.5 text-[13px] text-ink-2">
                        <strong className="text-ink">AI soát về khả năng thực hiện:</strong> {l.nurseNote}
                      </div>

                      {/* Nurse Comment & Confirm actions */}
                      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-line/60 pt-2.5">
                        <span className="text-[12px] text-ink-3">
                          Điều dưỡng kiểm tra tĩnh mạch, giờ dùng và xác nhận khả năng thực hiện y lệnh.
                        </span>

                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() =>
                              setActiveCommentId(activeCommentId === l.id ? null : l.id)
                            }
                            className={btn}
                          >
                            Góp ý thực hiện
                          </button>
                          <button
                            type="button"
                            onClick={() => dispatch({ type: 'confirm', lineId: l.id, role: 'nurse' })}
                            disabled={nurseConf}
                            className={btnPrimary}
                          >
                            <Check size={14} /> {nurseConf ? 'Đã ký nhận' : 'Ký nhận dòng này'}
                          </button>
                        </div>
                      </div>

                      {activeCommentId === l.id && (
                        <div className="mt-2.5 space-y-2 rounded-md border border-line-strong p-2.5 bg-sunken">
                          <label className="block text-xs font-semibold text-ink">Góp ý của Điều dưỡng</label>
                          <input
                            type="text"
                            value={commentDraft[l.id] || ''}
                            onChange={(e) =>
                              setCommentDraft({ ...commentDraft, [l.id]: e.target.value })
                            }
                            placeholder="Ví dụ: Đề nghị đổi tiêm vào 09:00 sau ăn sáng để phối hợp tiêm kháng sinh..."
                            className="w-full rounded border border-line bg-surface px-2.5 py-1 text-[13px]"
                          />
                          <div className="flex gap-2">
                            <button
                              type="button"
                              onClick={() => handleSendComment(l.id)}
                              className={btnPrimary}
                            >
                              Gửi góp ý &amp; Ký xác nhận
                            </button>
                            <button
                              type="button"
                              onClick={() => setActiveCommentId(null)}
                              className={btn}
                            >
                              Hủy
                            </button>
                          </div>
                        </div>
                      )}
                    </li>
                  )
                })}
              </ol>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
