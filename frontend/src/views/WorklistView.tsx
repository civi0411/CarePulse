import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Clock,
  Pill,
  PlusCircle,
  Search,
  ShieldAlert,
  Users,
} from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useClinicalStore } from '../store/clinicalStore'
import type { Patient, TriageLevel } from '../types/clinical'

export function WorklistView() {
  const navigate = useNavigate()
  const { patients, encounters, activeRole, selectPatient, selectEncounter } = useClinicalStore()
  const [filterTab, setFilterTab] = useState<'all' | 'p12' | 'lab_pending' | 'orders_pending' | 'discharged'>('all')
  const [searchTerm, setSearchTerm] = useState('')

  const patientList: Patient[] = Object.values(patients)

  // Compute stats
  const totalCount = patientList.length
  const urgentCount = Object.values(encounters).filter((e) => e.triage === 'P1_CRITICAL' || e.triage === 'P2_URGENT').length
  const pendingOrdersCount = Object.values(encounters).filter((e) => e.medicationOrders.some((m) => m.status === 'draft')).length

  const filtered = patientList.filter((p) => {
    const enc = Object.values(encounters).find((e) => e.patientId === p.pid)
    if (!enc) return false

    if (searchTerm.trim()) {
      const match =
        p.fullName.toLowerCase().includes(searchTerm.toLowerCase()) ||
        p.pid.includes(searchTerm) ||
        p.bed.toLowerCase().includes(searchTerm.toLowerCase())
      if (!match) return false
    }

    if (filterTab === 'p12') {
      return enc.triage === 'P1_CRITICAL' || enc.triage === 'P2_URGENT'
    }
    if (filterTab === 'lab_pending') {
      return enc.workup.labOrders.some((l) => l.status === 'ordered')
    }
    if (filterTab === 'orders_pending') {
      return enc.medicationOrders.some((m) => m.status === 'draft')
    }
    if (filterTab === 'discharged') {
      return enc.status === 'discharged'
    }
    return true
  })

  const triageBadge = (triage: TriageLevel) => {
    switch (triage) {
      case 'P1_CRITICAL':
        return <span className="rounded bg-red-600 px-2 py-0.5 font-mono text-[10px] font-bold text-white">P1 - KHẨN CẤP</span>
      case 'P2_URGENT':
        return <span className="rounded bg-amber-500/20 border border-amber-500/40 px-2 py-0.5 font-mono text-[10px] font-bold text-amber-700">P2 - ƯU TIÊN</span>
      case 'P3_STANDARD':
        return <span className="rounded bg-blue-500/15 border border-blue-500/30 px-2 py-0.5 font-mono text-[10px] font-bold text-blue-700">P3 - TIÊU CHUẨN</span>
      default:
        return <span className="rounded bg-line px-2 py-0.5 font-mono text-[10px] text-ink-2">P4 - THƯỜNG</span>
    }
  }

  const stageLabel = (stage: string) => {
    switch (stage) {
      case 'intake':
        return 'Đón tiếp & Khám ban đầu'
      case 'workup':
        return 'Chỉ định Xét nghiệm (Lab)'
      case 'results':
        return 'Đã có kết quả Lab'
      case 'diagnosis':
        return 'Chờ duyệt chẩn đoán (GATE_3)'
      case 'orders':
        return 'Chờ duyệt y lệnh (GATE_4)'
      case 'care':
        return 'Thực hiện eMAR & Chăm sóc'
      case 'discharge':
        return 'Đánh giá ra viện (GATE_6/5)'
      default:
        return stage
    }
  }

  const handleOpenPatient = (pid: string) => {
    const enc = Object.values(encounters).find((e) => e.patientId === pid)
    if (enc) {
      selectPatient(pid)
      selectEncounter(enc.id)
      navigate(`/app/enc/${enc.id}`)
    }
  }

  return (
    <div className="p-6 max-w-7xl mx-auto w-full space-y-6">
      {/* Top Banner & Quick Metrics */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-[22px] font-bold text-ink tracking-tight">
            Bàn làm việc Lâm sàng (Clinical Worklist)
          </h1>
          <p className="text-[13px] text-ink-2 mt-0.5">
            Quản lý danh sách người bệnh điều trị nội trú Khoa Nội • Vai trò hiện tại:{' '}
            <span className="font-semibold text-ink">
              {activeRole === 'DOCTOR' ? 'Bác sĩ điều trị' : 'Điều dưỡng'}
            </span>
          </p>
        </div>

        <Link
          to="/app/patients/new"
          className="inline-flex items-center gap-2 rounded-lg border border-ink bg-ink px-4 py-2 text-[13px] font-semibold text-surface hover:bg-ink-2 transition-colors shadow-xs"
        >
          <PlusCircle className="h-4 w-4" />
          <span>Tiếp nhận Người bệnh mới</span>
        </Link>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="rounded-xl border border-line bg-surface p-4 shadow-2xs">
          <div className="flex items-center justify-between text-ink-2 text-[12px] font-medium">
            <span>Tổng người bệnh nội trú</span>
            <Users className="h-4 w-4" />
          </div>
          <div className="mt-2 text-[26px] font-bold text-ink font-mono">{totalCount}</div>
          <div className="text-[11px] text-emerald-600 mt-0.5 font-medium">100% hồ sơ định danh số</div>
        </div>

        <div className="rounded-xl border border-line bg-surface p-4 shadow-2xs">
          <div className="flex items-center justify-between text-ink-2 text-[12px] font-medium">
            <span>Ca Cấp cứu & Ưu tiên (P1 / P2)</span>
            <Clock className="h-4 w-4 text-amber-600" />
          </div>
          <div className="mt-2 text-[26px] font-bold text-amber-600 font-mono">{urgentCount}</div>
          <div className="text-[11px] text-ink-2 mt-0.5">Theo dõi sinh hiệu liên tục</div>
        </div>

        <div className="rounded-xl border border-line bg-surface p-4 shadow-2xs">
          <div className="flex items-center justify-between text-ink-2 text-[12px] font-medium">
            <span>Y lệnh thuốc chờ duyệt (GATE_4)</span>
            <Pill className="h-4 w-4 text-blue-600" />
          </div>
          <div className="mt-2 text-[26px] font-bold text-blue-600 font-mono">{pendingOrdersCount}</div>
          <div className="text-[11px] text-ink-2 mt-0.5">Bảo vệ bằng Lưới An toàn Dược</div>
        </div>
      </div>

      {/* Filters & Search */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-3">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => setFilterTab('all')}
            className={`rounded-lg px-3 py-1.5 text-[12px] font-medium transition-colors ${
              filterTab === 'all'
                ? 'bg-ink text-surface font-semibold'
                : 'text-ink-2 hover:bg-sunken hover:text-ink'
            }`}
          >
            Tất cả ({totalCount})
          </button>
          <button
            type="button"
            onClick={() => setFilterTab('p12')}
            className={`rounded-lg px-3 py-1.5 text-[12px] font-medium transition-colors ${
              filterTab === 'p12'
                ? 'bg-ink text-surface font-semibold'
                : 'text-ink-2 hover:bg-sunken hover:text-ink'
            }`}
          >
            Cấp cứu P1/P2 ({urgentCount})
          </button>
          <button
            type="button"
            onClick={() => setFilterTab('lab_pending')}
            className={`rounded-lg px-3 py-1.5 text-[12px] font-medium transition-colors ${
              filterTab === 'lab_pending'
                ? 'bg-ink text-surface font-semibold'
                : 'text-ink-2 hover:bg-sunken hover:text-ink'
            }`}
          >
            Chờ kết quả Lab
          </button>
          <button
            type="button"
            onClick={() => setFilterTab('orders_pending')}
            className={`rounded-lg px-3 py-1.5 text-[12px] font-medium transition-colors ${
              filterTab === 'orders_pending'
                ? 'bg-ink text-surface font-semibold'
                : 'text-ink-2 hover:bg-sunken hover:text-ink'
            }`}
          >
            Chờ ký Y lệnh
          </button>
        </div>

        <div className="relative w-64">
          <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-ink-2" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Lọc theo tên, PID, giường..."
            className="w-full rounded-md border border-line bg-surface pl-8 pr-3 py-1.5 text-[12px] text-ink focus:border-ink focus:outline-hidden"
          />
        </div>
      </div>

      {/* Patients Table */}
      <div className="rounded-xl border border-line bg-surface overflow-hidden shadow-2xs">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-[13px] border-collapse">
            <thead>
              <tr className="border-b border-line bg-sunken/60 text-[11px] font-semibold uppercase tracking-wider text-ink-2">
                <th className="py-3 px-4">Người bệnh</th>
                <th className="py-3 px-3">Phân loại Triage</th>
                <th className="py-3 px-3">Khoa / Giường</th>
                <th className="py-3 px-3">Lý do vào viện</th>
                <th className="py-3 px-3">Giai đoạn hiện tại</th>
                <th className="py-3 px-3">Cảnh báo An toàn</th>
                <th className="py-3 px-4 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {filtered.map((p) => {
                const enc = Object.values(encounters).find((e) => e.patientId === p.pid)!

                return (
                  <tr
                    key={p.pid}
                    className="hover:bg-sunken/40 transition-colors cursor-pointer group"
                    onClick={() => handleOpenPatient(p.pid)}
                  >
                    {/* Patient Info */}
                    <td className="py-3 px-4">
                      <div className="font-semibold text-ink flex items-center gap-1.5">
                        <span>{p.fullName}</span>
                      </div>
                      <div className="text-[11px] text-ink-2 font-mono mt-0.5">
                        PID: {p.pid} • {p.age}T • {p.gender}
                      </div>
                    </td>

                    {/* Triage */}
                    <td className="py-3 px-3">
                      {triageBadge(enc.triage)}
                    </td>

                    {/* Bed */}
                    <td className="py-3 px-3">
                      <div className="font-medium text-ink">{p.bed}</div>
                      <div className="text-[11px] text-ink-2">{p.department}</div>
                    </td>

                    {/* Reason */}
                    <td className="py-3 px-3 max-w-[220px]">
                      <span className="truncate block text-ink" title={enc.admittedReason}>
                        {enc.admittedReason}
                      </span>
                    </td>

                    {/* Stage */}
                    <td className="py-3 px-3">
                      <span className="inline-flex items-center gap-1.5 rounded-md bg-sunken px-2 py-0.5 text-[11px] font-medium text-ink">
                        <Activity className="h-3 w-3 text-ink-2" />
                        <span>{stageLabel(enc.currentStage)}</span>
                      </span>
                    </td>

                    {/* Warnings */}
                    <td className="py-3 px-3">
                      {p.allergies.length > 0 && (
                        <span className="inline-flex items-center gap-1 rounded bg-red-500/10 border border-red-500/20 px-1.5 py-0.5 text-[10px] font-bold text-red-700">
                          <ShieldAlert className="h-3 w-3" />
                          <span>Dị ứng ({p.allergies.length})</span>
                        </span>
                      )}
                      {p.currentMedications.some((m) => m.toLowerCase().includes('warfarin')) && (
                        <span className="inline-flex items-center gap-1 rounded bg-amber-500/10 border border-amber-500/20 px-1.5 py-0.5 text-[10px] font-bold text-amber-700 ml-1">
                          <AlertTriangle className="h-3 w-3" />
                          <span>Kháng đông</span>
                        </span>
                      )}
                    </td>

                    {/* Actions */}
                    <td className="py-3 px-4 text-right">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation()
                          handleOpenPatient(p.pid)
                        }}
                        className="inline-flex items-center gap-1 rounded-md border border-line bg-surface px-2.5 py-1 text-[12px] font-medium text-ink hover:bg-ink hover:text-surface transition-colors shadow-2xs"
                      >
                        <span>Mở ca bệnh</span>
                        <ArrowRight className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
                )
              })}

              {filtered.length === 0 && (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-ink-2 text-[13px]">
                    Không có người bệnh nào phù hợp với bộ lọc hiện tại.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
