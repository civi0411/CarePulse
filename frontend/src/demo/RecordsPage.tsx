import { Search } from 'lucide-react'
import { useState } from 'react'
import { StatusLabel, type StatusKind } from '../components/StatusLabel'
import { MAIN_VISIT, patientByPid, visits } from '../mock/visits'

export interface LiveStatus {
  orders: { kind: StatusKind; label: string }
  plan: { kind: StatusKind; label: string }
}

export function RecordsPage({ live, onOpen }: { live: LiveStatus; onOpen: (visitId: string) => void }) {
  const [q, setQ] = useState('')
  const needle = q.trim().toLowerCase()
  const rows = visits.filter((v) => {
    if (!needle) return true
    const p = patientByPid(v.pid)
    return [v.id, v.pid, p?.name ?? '', v.diagnosis].some((s) => s.toLowerCase().includes(needle))
  })

  return (
    <div className="mx-auto max-w-[1180px] px-5 py-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Hồ sơ bệnh án</h1>
          <p className="text-[14px] text-ink-2">
            Quản lý theo visit. Mỗi người bệnh có một PID và có thể có nhiều visit.
          </p>
        </div>
        <label className="relative block">
          <span className="sr-only">Tìm theo mã visit, PID hoặc tên</span>
          <Search size={16} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-ink-3" aria-hidden />
          <input
            type="text"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Tìm mã visit, PID, tên…"
            className="w-72 rounded-md border border-line-strong bg-surface py-1.5 pl-8 pr-2.5"
          />
        </label>
      </div>

      <div className="mt-4 overflow-x-auto rounded-lg border border-line bg-surface">
        <table className="w-full min-w-[60rem] border-collapse text-left text-[15px]">
          <thead>
            <tr className="border-b border-line text-[13px] text-ink-3">
              <th scope="col" className="px-4 py-2 font-medium">Visit</th>
              <th scope="col" className="px-2 py-2 font-medium">Người bệnh</th>
              <th scope="col" className="px-2 py-2 font-medium">Khoa</th>
              <th scope="col" className="px-2 py-2 font-medium">Ngày vào</th>
              <th scope="col" className="px-2 py-2 font-medium">Chẩn đoán</th>
              <th scope="col" className="px-2 py-2 font-medium">Trạng thái</th>
              <th scope="col" className="px-2 py-2 font-medium">Y lệnh</th>
              <th scope="col" className="px-4 py-2 font-medium">Kế hoạch điều dưỡng</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {rows.map((v) => {
              const p = patientByPid(v.pid)
              const st = v.id === MAIN_VISIT ? live : v
              return (
                <tr key={v.id} className="hover:bg-ground">
                  <th scope="row" className="px-4 py-2.5 font-medium">
                    <button
                      type="button"
                      onClick={() => onOpen(v.id)}
                      className="whitespace-nowrap font-mono underline underline-offset-2"
                    >
                      {v.id}
                    </button>
                  </th>
                  <td className="px-2 py-2.5">
                    {p?.name}
                    <span className="block text-[13px] text-ink-3">
                      PID <span className="font-mono">{v.pid}</span> · {p?.sex}, {p?.age} tuổi
                    </span>
                  </td>
                  <td className="whitespace-nowrap px-2 py-2.5">{v.ward}</td>
                  <td className="tnum px-2 py-2.5">{v.admitted}</td>
                  <td className="px-2 py-2.5">{v.diagnosis}</td>
                  <td className="whitespace-nowrap px-2 py-2.5">{v.status}</td>
                  <td className="px-2 py-2.5">
                    <StatusLabel kind={st.orders.kind} label={st.orders.label} />
                  </td>
                  <td className="px-4 py-2.5">
                    <StatusLabel kind={st.plan.kind} label={st.plan.label} />
                  </td>
                </tr>
              )
            })}
            {rows.length === 0 && (
              <tr>
                <td colSpan={8} className="px-4 py-6 text-center text-ink-2">
                  Không có visit nào khớp "{q}".
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <p className="mt-3 text-[14px] text-ink-3">
        Bản demo dựng chi tiết cho visit <span className="font-mono">{MAIN_VISIT}</span>. Các visit khác chỉ có thông tin tóm tắt.
      </p>
    </div>
  )
}
