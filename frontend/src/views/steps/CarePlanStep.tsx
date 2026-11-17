import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ClipboardList,
  HeartHandshake,
  Pill,
  Plus,
  Printer,
  Search,
  Send,
  ShieldAlert,
  ShieldCheck,
  Stethoscope,
  UserCheck,
  Users,
  X,
} from 'lucide-react'
import { useState } from 'react'
import { useClinicalStore } from '../../store/clinicalStore'
import type {
  DongPhieuLoai,
  EmarRecord,
  Encounter,
  Patient,
  ProcedureDoc,
} from '../../types/clinical'

type NursingTab = 'phieu_cham_soc' | 'emar' | 'quy_trinh' | 'nanda_sbar'

export function CarePlanStep({
  patient,
  encounter,
  onProceed,
}: {
  patient: Patient
  encounter: Encounter
  onProceed: () => void
}) {
  const {
    recordEmarAdminister,
    recordEmarDoubleCheck,
    addDongPhieuChamSoc,
    requestNurseOrder,
    advanceStage,
    procedures,
  } = useClinicalStore()

  const { diagnoses, interventions, emar, sbar, phieuChamSoc } = encounter.nursingCare

  // Active Tab
  const [activeTab, setActiveTab] = useState<NursingTab>('phieu_cham_soc')

  // Modals
  const [requestModalOpen, setRequestModalOpen] = useState(false)
  const [fluidTitle, setFluidTitle] = useState('Đề xuất bù dịch: NaCl 0.9% 500ml TTM 40 giọt/phút')
  const [fluidJustification, setFluidJustification] = useState(
    'Người bệnh sốt 38.6°C, ăn uống kém, môi se nhẹ, cần bù dịch đẳng trương.'
  )

  // Double Check Modal
  const [doubleCheckModalItem, setDoubleCheckModalItem] = useState<EmarRecord | null>(null)
  const [witnessNurseName, setWitnessNurseName] = useState('ĐD. Nguyễn Mai Lan (Điều dưỡng Trực)')
  const [doubleCheckConfirmed, setDoubleCheckConfirmed] = useState(false)

  // eMAR Administer Modal (5 Rights)
  const [administerModalItem, setAdministerModalItem] = useState<EmarRecord | null>(null)
  const [fiveRights, setFiveRights] = useState({
    patient: true,
    drug: true,
    dose: true,
    route: true,
    time: true,
  })

  // Add Row to Phieu Cham Soc Modal
  const [addRowModalOpen, setAddRowModalOpen] = useState(false)
  const [rowLoai, setRowLoai] = useState<DongPhieuLoai>('theo_doi')
  const [rowGio, setRowGio] = useState(
    new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })
  )
  const [rowDienBien, setRowDienBien] = useState('')
  const [rowChamSoc, setRowChamSoc] = useState('')
  const [rowKyTen, setRowKyTen] = useState('ĐD. Lê Thị Hương')

  // Search & Filter for Procedures
  const [procQuery, setProcQuery] = useState('')
  const [procCategory, setProcCategory] = useState<string>('all')
  const [expandedProcId, setExpandedProcId] = useState<string | null>('proc-4')

  // Print Preview Modal for Phieu Cham Soc
  const [printPreviewOpen, setPrintPreviewOpen] = useState(false)

  // Expandable NANDA details on rows
  const [expandedRowId, setExpandedRowId] = useState<string | null>(null)

  // Handlers
  const handleOpenDoubleCheck = (item: EmarRecord) => {
    setDoubleCheckModalItem(item)
    setDoubleCheckConfirmed(false)
  }

  const handleConfirmDoubleCheck = () => {
    if (!doubleCheckModalItem) return
    recordEmarDoubleCheck(encounter.id, doubleCheckModalItem.id, witnessNurseName)
    setDoubleCheckModalItem(null)
  }

  const handleOpenAdminister = (item: EmarRecord) => {
    setAdministerModalItem(item)
    setFiveRights({
      patient: true,
      drug: true,
      dose: true,
      route: true,
      time: true,
    })
  }

  const handleConfirmAdminister = () => {
    if (!administerModalItem) return
    recordEmarAdminister(
      encounter.id,
      administerModalItem.id,
      'ĐD. Lê Thị Hương',
      'Đã hoàn thành 5 Đúng (Đúng người bệnh, Đúng thuốc, Đúng liều, Đúng đường, Đúng giờ).'
    )
    setAdministerModalItem(null)
  }

  const handleSendOrderRequest = () => {
    requestNurseOrder({
      encounterId: encounter.id,
      patientId: patient.pid,
      patientName: patient.fullName,
      bed: patient.bed,
      requestedBy: 'ĐD. Lê Thị Hương',
      title: fluidTitle,
      detail: fluidJustification,
      clinicalJustification: fluidJustification,
    })
    setRequestModalOpen(false)
  }

  const handleAddRow = () => {
    if (!rowDienBien.trim() || !rowChamSoc.trim()) return

    const dienBienList = rowDienBien
      .split('\n')
      .map((s) => s.trim())
      .filter(Boolean)
    const chamSocList = rowChamSoc
      .split('\n')
      .map((s) => s.trim())
      .filter(Boolean)

    const todayStr = new Date().toLocaleDateString('vi-VN')

    addDongPhieuChamSoc(encounter.id, {
      ngay: todayStr,
      gio: rowGio,
      loai: rowLoai,
      theo_doi_dien_bien: dienBienList,
      thuc_hien_y_lenh_cham_soc: chamSocList,
      ky_ten: rowKyTen,
      lien_ket: {
        chan_doan: ['00031'],
        hanh_dong: ['ni-1'],
      },
    })

    setAddRowModalOpen(false)
    setRowDienBien('')
    setRowChamSoc('')
  }

  // Quick insert snippets for Phieu Cham Soc
  const insertSnippet = (dienBienSnippet: string, chamSocSnippet: string) => {
    setRowDienBien((prev) => (prev ? `${prev}\n${dienBienSnippet}` : dienBienSnippet))
    setRowChamSoc((prev) => (prev ? `${prev}\n${chamSocSnippet}` : chamSocSnippet))
  }

  const handleProceedToDischarge = () => {
    advanceStage(encounter.id, 'discharge')
    onProceed()
  }

  // Filtered procedures
  const filteredProcedures = (procedures || []).filter((p: ProcedureDoc) => {
    const matchQuery =
      p.title.toLowerCase().includes(procQuery.toLowerCase()) ||
      p.code.toLowerCase().includes(procQuery.toLowerCase()) ||
      p.category.toLowerCase().includes(procQuery.toLowerCase())
    const matchCategory = procCategory === 'all' || p.category === procCategory
    return matchQuery && matchCategory
  })

  const getLoaiBadge = (loai: DongPhieuLoai) => {
    switch (loai) {
      case 'nhan_benh':
        return <span className="rounded bg-emerald-500/10 text-emerald-800 font-mono text-[10px] font-bold px-1.5 py-0.5">Tiếp nhận</span>
      case 'theo_doi':
        return <span className="rounded bg-sky-500/10 text-sky-800 font-mono text-[10px] font-bold px-1.5 py-0.5">Theo dõi</span>
      case 'thu_thuat':
        return <span className="rounded bg-purple-500/10 text-purple-800 font-mono text-[10px] font-bold px-1.5 py-0.5">Thủ thuật</span>
      case 'dem':
        return <span className="rounded bg-indigo-500/10 text-indigo-800 font-mono text-[10px] font-bold px-1.5 py-0.5">Trực đêm</span>
      case 'ban_giao_tua':
        return <span className="rounded bg-amber-500/10 text-amber-800 font-mono text-[10px] font-bold px-1.5 py-0.5">Bàn giao ca</span>
      case 'nhan_ca':
        return <span className="rounded bg-teal-500/10 text-teal-800 font-mono text-[10px] font-bold px-1.5 py-0.5">Nhận ca</span>
      default:
        return <span className="rounded bg-line text-ink font-mono text-[10px] font-bold px-1.5 py-0.5">{loai}</span>
    }
  }

  return (
    <div className="space-y-6">
      {/* Step Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="rounded bg-ink px-2 py-0.5 font-mono text-[11px] font-bold uppercase tracking-wider text-surface">
              NURSE WORKSTATION
            </span>
            <h2 className="text-[18px] font-bold text-ink">
              Giai đoạn 6: Trạm Điều Dưỡng Lâm Sàng & Hồ Sơ Chăm Sóc MS: 09/BV-01
            </h2>
          </div>
          <p className="text-[12px] text-ink-2 mt-0.5">
            Quản trị phiếu chăm sóc quy chuẩn Bộ Y tế, an toàn thuốc eMAR 24h (ISMP High-Alert & LASA), tra cứu quy trình kỹ thuật và phối hợp y lệnh bác sĩ
          </p>
        </div>

        <button
          type="button"
          onClick={handleProceedToDischarge}
          className="inline-flex items-center gap-2 rounded-lg border border-ink bg-ink px-4 py-2 text-[13px] font-semibold text-surface hover:bg-ink-2 transition-colors shadow-xs"
        >
          <span>Sang Diễn tiến Ngày 3 & Ra viện</span>
          <ArrowRight className="h-4 w-4" />
        </button>
      </div>

      {/* 4 Nursing Navigation Tabs */}
      <div className="flex flex-wrap items-center gap-2 border-b border-line pb-2">
        <button
          type="button"
          onClick={() => setActiveTab('phieu_cham_soc')}
          className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-[13px] font-semibold transition-all ${
            activeTab === 'phieu_cham_soc'
              ? 'bg-ink text-surface shadow-xs'
              : 'bg-surface text-ink-2 hover:text-ink hover:bg-sunken border border-line'
          }`}
        >
          <ClipboardList className="h-4 w-4" />
          <span>📋 Phiếu Chăm Sóc (MS: 09/BV-01)</span>
          {phieuChamSoc?.dong && (
            <span className={`text-[11px] font-mono rounded-full px-1.5 py-0.2 ${
              activeTab === 'phieu_cham_soc' ? 'bg-surface/20 text-surface' : 'bg-line text-ink'
            }`}>
              {phieuChamSoc.dong.length}
            </span>
          )}
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('emar')}
          className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-[13px] font-semibold transition-all ${
            activeTab === 'emar'
              ? 'bg-ink text-surface shadow-xs'
              : 'bg-surface text-ink-2 hover:text-ink hover:bg-sunken border border-line'
          }`}
        >
          <Pill className="h-4 w-4" />
          <span>💊 Lịch Dùng Thuốc eMAR 24h & Kiểm Tra An Toàn</span>
          {emar && (
            <span className={`text-[11px] font-mono rounded-full px-1.5 py-0.2 ${
              activeTab === 'emar' ? 'bg-surface/20 text-surface' : 'bg-line text-ink'
            }`}>
              {emar.length}
            </span>
          )}
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('quy_trinh')}
          className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-[13px] font-semibold transition-all ${
            activeTab === 'quy_trinh'
              ? 'bg-ink text-surface shadow-xs'
              : 'bg-surface text-ink-2 hover:text-ink hover:bg-sunken border border-line'
          }`}
        >
          <BookOpen className="h-4 w-4" />
          <span>📖 Tra cứu Quy trình Kỹ thuật (M1)</span>
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('nanda_sbar')}
          className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-[13px] font-semibold transition-all ${
            activeTab === 'nanda_sbar'
              ? 'bg-ink text-surface shadow-xs'
              : 'bg-surface text-ink-2 hover:text-ink hover:bg-sunken border border-line'
          }`}
        >
          <Stethoscope className="h-4 w-4" />
          <span>🩺 Kế hoạch NANDA-I & Đề xuất Y lệnh</span>
        </button>
      </div>

      {/* TAB 1: PHIẾU CHĂM SÓC (MS: 09/BV-01) */}
      {activeTab === 'phieu_cham_soc' && (
        <div className="space-y-4">
          {/* Header Action Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface p-4 shadow-2xs">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-500/10 text-emerald-800">
                <ClipboardList className="h-5 w-5" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="text-[15px] font-bold text-ink">PHIẾU CHĂM SÓC</h3>
                  <span className="rounded bg-line px-2 py-0.5 font-mono text-[11px] font-bold text-ink">
                    MẪU SỐ: 09/BV-01
                  </span>
                  <span className="text-[11px] font-mono text-ink-2">
                    {phieuChamSoc?.phieu_so || `PCS-${patient.pid}`}
                  </span>
                </div>
                <p className="text-[12px] text-ink-2">
                  Người bệnh: <span className="font-semibold text-ink">{patient.fullName}</span> ({patient.age}T - {patient.gender}) • Buồng: <span className="font-semibold text-ink">302</span> • Giường: <span className="font-semibold text-ink">{patient.bed}</span> • Khoa: <span className="font-semibold text-ink">Khoa Nội Tổng Hợp</span>
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setPrintPreviewOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-[12px] font-medium text-ink hover:bg-sunken transition-colors"
              >
                <Printer className="h-3.5 w-3.5 text-ink-2" />
                <span>Xem bản in MS: 09/BV-01</span>
              </button>

              <button
                type="button"
                onClick={() => setAddRowModalOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-ink bg-ink px-3.5 py-1.5 text-[12px] font-semibold text-surface hover:bg-ink-2 transition-colors shadow-2xs"
              >
                <Plus className="h-4 w-4" />
                <span>Thêm dòng theo dõi / chăm sóc</span>
              </button>
            </div>
          </div>

          {/* Table MS: 09/BV-01 (5 Columns Standard) */}
          <div className="overflow-hidden rounded-xl border border-line bg-surface shadow-2xs">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px] border-collapse">
                <thead>
                  <tr className="border-b border-line bg-sunken/60 font-semibold text-ink">
                    <th className="py-3 px-4 w-[110px] border-r border-line font-mono text-[11px] uppercase tracking-wider">
                      Ngày
                    </th>
                    <th className="py-3 px-4 w-[90px] border-r border-line font-mono text-[11px] uppercase tracking-wider">
                      Giờ, phút
                    </th>
                    <th className="py-3 px-5 border-r border-line text-[12px]">
                      Theo dõi diễn biến
                    </th>
                    <th className="py-3 px-5 border-r border-line text-[12px]">
                      Thực hiện y lệnh / chăm sóc
                    </th>
                    <th className="py-3 px-4 w-[150px] font-mono text-[11px] uppercase tracking-wider">
                      Ký tên
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {phieuChamSoc?.dong && phieuChamSoc.dong.length > 0 ? (
                    phieuChamSoc.dong.map((row) => (
                      <tr key={row.id} className="hover:bg-sunken/30 transition-colors align-top">
                        {/* Ngày */}
                        <td className="py-3.5 px-4 border-r border-line font-mono text-[12px] font-medium text-ink">
                          {row.ngay}
                        </td>

                        {/* Giờ, phút */}
                        <td className="py-3.5 px-4 border-r border-line">
                          <div className="font-mono text-[13px] font-bold text-ink">{row.gio}</div>
                          <div className="mt-1">{getLoaiBadge(row.loai)}</div>
                        </td>

                        {/* Theo dõi diễn biến */}
                        <td className="py-3.5 px-5 border-r border-line space-y-1.5">
                          {row.theo_doi_dien_bien.map((line, idx) => (
                            <div key={idx} className="text-[12.5px] text-ink leading-relaxed">
                              {line}
                            </div>
                          ))}

                          {row.lien_ket && (
                            <div className="pt-2">
                              <button
                                type="button"
                                onClick={() =>
                                  setExpandedRowId(expandedRowId === row.id ? null : row.id)
                                }
                                className="inline-flex items-center gap-1 text-[11px] font-mono text-ink-2 hover:text-ink underline decoration-dotted"
                              >
                                {expandedRowId === row.id ? (
                                  <>
                                    <ChevronUp className="h-3 w-3" />
                                    <span>Ẩn liên kết chuẩn hóa NANDA-NIC-NOC</span>
                                  </>
                                ) : (
                                  <>
                                    <ChevronDown className="h-3 w-3" />
                                    <span>Xem liên kết chuẩn hóa NANDA-NIC-NOC</span>
                                  </>
                                )}
                              </button>

                              {expandedRowId === row.id && (
                                <div className="mt-2 rounded-lg border border-line bg-sunken/40 p-2.5 text-[11px] space-y-1">
                                  <div className="font-medium text-ink">
                                    • Mã NANDA-I:{' '}
                                    <span className="font-mono text-ink-2">
                                      {row.lien_ket.chan_doan?.join(', ') || 'N/A'}
                                    </span>
                                  </div>
                                  <div className="font-medium text-ink">
                                    • Can thiệp NIC:{' '}
                                    <span className="font-mono text-ink-2">
                                      {row.lien_ket.hanh_dong?.join(', ') || 'N/A'}
                                    </span>
                                  </div>
                                </div>
                              )}
                            </div>
                          )}
                        </td>

                        {/* Thực hiện y lệnh / chăm sóc */}
                        <td className="py-3.5 px-5 border-r border-line space-y-1.5">
                          {row.thuc_hien_y_lenh_cham_soc.map((line, idx) => (
                            <div key={idx} className="text-[12.5px] text-ink leading-relaxed">
                              {line}
                            </div>
                          ))}
                        </td>

                        {/* Ký tên */}
                        <td className="py-3.5 px-4 font-medium text-ink text-[12px]">
                          <div className="italic text-ink">{row.ky_ten || 'ĐD. Lê Thị Hương'}</div>
                          <div className="text-[10px] text-ink-2 font-mono mt-0.5">Điều dưỡng viên</div>
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={5} className="py-8 text-center text-[13px] text-ink-2">
                        Chưa có dòng theo dõi nào trong phiếu chăm sóc này.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: LỊCH DÙNG THUỐC eMAR 24H & KIỂM TRA AN TOÀN (M3) */}
      {activeTab === 'emar' && (
        <div className="space-y-6">
          {/* ISMP / High-Alert & LASA Guidance Banner */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="rounded-xl border border-red-500/30 bg-red-500/5 p-4 flex items-start gap-3">
              <ShieldAlert className="h-5 w-5 text-red-700 shrink-0 mt-0.5" />
              <div className="text-[12px] space-y-1">
                <span className="font-bold text-red-900 uppercase font-mono text-[11px]">
                  Quy chuẩn Thuốc Nguy Cơ Cao (ISMP High-Alert)
                </span>
                <p className="text-red-800 leading-relaxed">
                  Các thuốc như <strong>Warfarin, Insulin, Heparin, KCl đậm đặc</strong> bắt buộc phải thực hiện <strong>Kiểm tra Độc lập (Double-Check) bởi 2 Điều dưỡng</strong> trước khi cho người bệnh dùng. Nút xác nhận dùng thuốc chỉ mở khi có chữ ký ĐD thứ hai.
                </p>
              </div>
            </div>

            <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4 flex items-start gap-3">
              <AlertTriangle className="h-5 w-5 text-amber-700 shrink-0 mt-0.5" />
              <div className="text-[12px] space-y-1">
                <span className="font-bold text-amber-900 uppercase font-mono text-[11px]">
                  Cảnh báo LASA (Look-Alike / Sound-Alike)
                </span>
                <p className="text-amber-800 leading-relaxed">
                  Thuốc có tên đọc hoặc viết nhìn tương tự nhau (ví dụ: <strong>Ceftriaxone ↔ Cefazolin</strong>). Điều dưỡng phải đối chiếu kỹ nhãn lọ thuốc, nồng độ và chỉ định lâm sàng theo Thông tư 23/2011/TT-BYT.
                </p>
              </div>
            </div>
          </div>

          {/* eMAR 24h List */}
          <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <div className="flex items-center gap-2">
                <Pill className="h-4 w-4 text-emerald-600" />
                <h3 className="text-[15px] font-bold text-ink">Bảng Kiểm Quản Lý Dùng Thuốc Đầu Giường (eMAR 24 Giờ)</h3>
              </div>
              <span className="rounded bg-sunken px-2.5 py-0.5 font-mono text-[11px] font-semibold text-ink">
                Quy trình 5 Đúng • Thông tư 23/2011/TT-BYT
              </span>
            </div>

            <div className="space-y-4">
              {emar.map((em) => {
                const needsDoubleCheck = em.isHighAlert && !em.witnessBy

                return (
                  <div
                    key={em.id}
                    className={`rounded-xl border p-4 transition-all ${
                      em.isHighAlert
                        ? 'border-red-500/30 bg-red-500/5'
                        : em.isLasa
                        ? 'border-amber-500/30 bg-amber-500/5'
                        : 'border-line bg-sunken/30'
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="space-y-2">
                        {/* Time & Drug Name */}
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="rounded bg-ink px-2 py-0.5 font-mono text-[12px] font-bold text-surface">
                            {em.scheduledTime}
                          </span>
                          <span className="text-[15px] font-bold text-ink">{em.drugName}</span>
                          <span className="rounded bg-line px-2 py-0.5 font-mono text-[11px] font-semibold text-ink">
                            Đường dùng: {em.route}
                          </span>

                          {em.isHighAlert && (
                            <span className="inline-flex items-center gap-1 rounded bg-red-500/15 border border-red-500/40 px-2 py-0.5 text-[10px] font-bold text-red-800 uppercase font-mono">
                              <ShieldAlert className="h-3 w-3" />
                              <span>HIGH-ALERT (NGUY CƠ CAO)</span>
                            </span>
                          )}

                          {em.isLasa && (
                            <span className="inline-flex items-center gap-1 rounded bg-amber-500/15 border border-amber-500/40 px-2 py-0.5 text-[10px] font-bold text-amber-800 uppercase font-mono">
                              <AlertTriangle className="h-3 w-3" />
                              <span>LASA: {em.lasaPair}</span>
                            </span>
                          )}
                        </div>

                        {/* High-Alert Reason */}
                        {em.highAlertReason && (
                          <p className="text-[12px] text-red-800 font-medium">
                            ⚠️ {em.highAlertReason}
                          </p>
                        )}

                        {/* LASA Warnings */}
                        {em.safetyWarnings && em.safetyWarnings.length > 0 && (
                          <div className="text-[12px] text-amber-800 space-y-0.5">
                            {em.safetyWarnings.map((w, i) => (
                              <p key={i}>• {w}</p>
                            ))}
                          </div>
                        )}

                        {/* Status detail */}
                        {em.status === 'administered' ? (
                          <div className="rounded-lg bg-emerald-500/10 border border-emerald-500/20 p-2.5 text-[12px] text-emerald-800 space-y-1">
                            <div className="flex items-center gap-1.5 font-semibold">
                              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                              <span>Đã thực hiện lúc {em.administeredTime} bởi {em.administeredBy}</span>
                            </div>
                            {em.witnessBy && (
                              <div className="text-[11px] text-emerald-700 font-mono">
                                👥 Kiểm tra độc lập (Double Check): Xác nhận bởi {em.witnessBy}
                              </div>
                            )}
                            {em.notes && <p className="text-[11px] text-emerald-700 italic">{em.notes}</p>}
                          </div>
                        ) : (
                          <div className="text-[12px] text-ink-2 flex items-center gap-3">
                            <span>Chưa cho dùng • Đang chờ y tá phụ trách thực hiện</span>
                            {em.witnessBy && (
                              <span className="text-emerald-700 font-medium flex items-center gap-1">
                                <UserCheck className="h-3.5 w-3.5" />
                                <span>Đã Double-Check bởi {em.witnessBy}</span>
                              </span>
                            )}
                          </div>
                        )}
                      </div>

                      {/* Actions */}
                      <div className="flex items-center gap-2">
                        {em.status === 'administered' ? (
                          <span className="rounded bg-emerald-500/15 border border-emerald-500/30 px-3 py-1.5 text-[12px] font-bold text-emerald-700">
                            ĐÃ THỰC HIỆN
                          </span>
                        ) : (
                          <>
                            {/* If high alert and not yet double checked */}
                            {em.isHighAlert && !em.witnessBy && (
                              <button
                                type="button"
                                onClick={() => handleOpenDoubleCheck(em)}
                                className="inline-flex items-center gap-1.5 rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-1.5 text-[12px] font-semibold text-red-800 hover:bg-red-500/20 transition-colors"
                              >
                                <Users className="h-3.5 w-3.5" />
                                <span>Kiểm tra Độc lập (ĐD 2)</span>
                              </button>
                            )}

                            {/* Administer button: locked if high alert not verified */}
                            <button
                              type="button"
                              disabled={needsDoubleCheck}
                              onClick={() => handleOpenAdminister(em)}
                              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-[12px] font-semibold transition-colors shadow-2xs ${
                                needsDoubleCheck
                                  ? 'border border-line bg-sunken text-ink-2 cursor-not-allowed'
                                  : 'border border-ink bg-ink text-surface hover:bg-ink-2'
                              }`}
                              title={
                                needsDoubleCheck
                                  ? 'Yêu cầu ĐD thứ hai xác nhận Double Check trước khi dùng'
                                  : 'Tiến hành kiểm tra 5 Đúng và cho người bệnh dùng thuốc'
                              }
                            >
                              <UserCheck className="h-3.5 w-3.5" />
                              <span>Xác nhận 5 Đúng & Dùng thuốc</span>
                            </button>
                          </>
                        )}
                      </div>
                    </div>
                  </div>
                )
              })}

              {emar.length === 0 && (
                <div className="py-8 text-center text-[13px] text-ink-2">
                  Chưa có y lệnh thuốc nào được phê duyệt từ bác sĩ.
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: TRA CỨU QUY TRÌNH KỸ THUẬT ĐIỀU DƯỠNG (M1) */}
      {activeTab === 'quy_trinh' && (
        <div className="space-y-4">
          {/* Search & Filter Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface p-4 shadow-2xs">
            <div className="relative flex-1 min-w-[240px]">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-ink-2" />
              <input
                type="text"
                placeholder="Tìm kiếm quy trình kỹ thuật, KSNK, kim luồn ngoại vi, VIP score..."
                value={procQuery}
                onChange={(e) => setProcQuery(e.target.value)}
                className="w-full rounded-lg border border-line bg-sunken pl-9 pr-3 py-1.5 text-[13px] text-ink placeholder:text-ink-2 focus:border-ink focus:outline-hidden"
              />
            </div>

            <div className="flex items-center gap-2">
              <span className="text-[12px] text-ink-2 font-medium">Chuyên mục:</span>
              <select
                value={procCategory}
                onChange={(e) => setProcCategory(e.target.value)}
                className="rounded-lg border border-line bg-surface px-3 py-1.5 text-[12px] text-ink font-medium focus:border-ink focus:outline-hidden"
              >
                <option value="all">Tất cả chuyên mục</option>
                <option value="Kiểm soát nhiễm khuẩn">Kiểm soát nhiễm khuẩn</option>
                <option value="Thực hành Điều dưỡng">Thực hành Điều dưỡng</option>
              </select>
            </div>
          </div>

          {/* List of Procedures */}
          <div className="space-y-3">
            {filteredProcedures.map((proc) => {
              const isExpanded = expandedProcId === proc.id

              return (
                <div
                  key={proc.id}
                  className="rounded-xl border border-line bg-surface p-4 shadow-2xs space-y-3"
                >
                  <div
                    onClick={() => setExpandedProcId(isExpanded ? null : proc.id)}
                    className="flex cursor-pointer items-start justify-between gap-3"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-ink px-2 py-0.5 font-mono text-[11px] font-bold text-surface">
                          {proc.code}
                        </span>
                        <h4 className="text-[14px] font-bold text-ink">{proc.title}</h4>
                        <span className="rounded bg-line px-2 py-0.5 font-mono text-[11px] text-ink-2">
                          {proc.category}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] text-ink-2">
                        Hiệu lực áp dụng: {proc.effectiveDate} • {proc.steps.length} bước tiêu chuẩn
                      </p>
                    </div>

                    <button
                      type="button"
                      className="text-ink-2 hover:text-ink p-1 rounded-md"
                    >
                      {isExpanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                    </button>
                  </div>

                  {isExpanded && (
                    <div className="border-t border-line pt-3 space-y-3">
                      {proc.steps.map((st) => (
                        <div key={st.order} className="rounded-lg border border-line bg-sunken/40 p-3 text-[12.5px] space-y-1">
                          <div className="font-bold text-ink flex items-center gap-2">
                            <span className="flex h-5 w-5 items-center justify-center rounded-full bg-ink text-surface font-mono text-[11px]">
                              {st.order}
                            </span>
                            <span>{st.title}</span>
                          </div>
                          <p className="text-ink-2 pl-7 whitespace-pre-line leading-relaxed">
                            {st.content}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )
            })}

            {filteredProcedures.length === 0 && (
              <div className="rounded-xl border border-line bg-surface p-8 text-center text-[13px] text-ink-2">
                Không tìm thấy quy trình kỹ thuật điều dưỡng nào phù hợp từ khóa.
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 4: KẾ HOẠCH NANDA-I & ĐỀ XUẤT Y LỆNH */}
      {activeTab === 'nanda_sbar' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left Column (6 cols): SBAR Handover & Interventions */}
          <div className="lg:col-span-6 space-y-6">
            {/* SBAR Handover Note */}
            <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-3">
              <div className="flex items-center justify-between border-b border-line pb-2">
                <div className="flex items-center gap-2">
                  <HeartHandshake className="h-4 w-4 text-ink-2" />
                  <h3 className="text-[14px] font-semibold text-ink">Bàn Giao Ca Trực SBAR</h3>
                </div>
                <span className="font-mono text-[11px] text-ink-2">{sbar.updatedAt}</span>
              </div>

              <div className="space-y-2.5 text-[12.5px]">
                <div>
                  <span className="font-bold text-ink font-mono text-[11px]">S - Tình trạng (Situation): </span>
                  <span className="text-ink-2">{sbar.situation}</span>
                </div>
                <div>
                  <span className="font-bold text-ink font-mono text-[11px]">B - Bệnh sử (Background): </span>
                  <span className="text-ink-2">{sbar.background}</span>
                </div>
                <div>
                  <span className="font-bold text-ink font-mono text-[11px]">A - Đánh giá (Assessment): </span>
                  <span className="text-ink-2">{sbar.assessment}</span>
                </div>
                <div>
                  <span className="font-bold text-ink font-mono text-[11px]">R - Khuyến nghị (Recommendation): </span>
                  <span className="text-ink-2">{sbar.recommendation}</span>
                </div>
              </div>
            </div>

            {/* Interventions & Authority Boundary (Invariant #6) */}
            <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-4">
              <div className="flex items-center justify-between border-b border-line pb-3">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4 text-emerald-600" />
                  <h3 className="text-[14px] font-semibold text-ink">Can Thiệp & Ranh Giới Thẩm Quyền</h3>
                </div>
                <span className="rounded bg-line px-2 py-0.5 font-mono text-[10px] font-bold text-ink uppercase">
                  BẤT BIẾN SỐ 6
                </span>
              </div>

              <div className="space-y-2.5">
                {interventions.map((ni) => (
                  <div
                    key={ni.id}
                    className="rounded-lg border border-line bg-surface p-3 flex items-start justify-between gap-3 text-[13px]"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <span
                          className={`rounded px-1.5 py-0.2 font-mono text-[10px] font-bold uppercase ${
                            ni.type === 'AUTONOMOUS'
                              ? 'bg-emerald-500/10 text-emerald-700'
                              : 'bg-amber-500/10 text-amber-700'
                          }`}
                        >
                          {ni.type === 'AUTONOMOUS' ? 'Tự chủ Điều dưỡng' : 'Cần Y lệnh Bác sĩ'}
                        </span>
                        <span className="font-medium text-ink">{ni.title}</span>
                      </div>
                      <div className="mt-1 text-[11px] text-ink-2">
                        Tần suất: {ni.frequency} • Phụ trách: {ni.assignedNurse}
                      </div>
                    </div>

                    <div>
                      {ni.type === 'ORDER_REQUIRED' && ni.status === 'pending' && (
                        <button
                          type="button"
                          onClick={() => setRequestModalOpen(true)}
                          className="inline-flex items-center gap-1 rounded bg-amber-500/15 border border-amber-500/30 px-2 py-1 text-[11px] font-semibold text-amber-800 hover:bg-amber-500/25 transition-colors"
                        >
                          <Send className="h-3 w-3" />
                          <span>Đề xuất Bác sĩ</span>
                        </button>
                      )}
                      {ni.status === 'completed' && (
                        <span className="rounded bg-emerald-500/10 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
                          Đã duyệt
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Right Column (6 cols): NANDA-I Diagnoses */}
          <div className="lg:col-span-6 space-y-6">
            <div className="rounded-xl border border-line bg-surface p-5 shadow-2xs space-y-3">
              <div className="flex items-center justify-between border-b border-line pb-2">
                <div className="flex items-center gap-2">
                  <HeartHandshake className="h-4 w-4 text-ink-2" />
                  <h3 className="text-[14px] font-semibold text-ink">Chẩn Đoán Điều Dưỡng (NANDA-I)</h3>
                </div>
                <span className="text-[11px] font-mono text-ink-2">Hệ Thống Phân Loại</span>
              </div>

              <div className="space-y-3">
                {diagnoses.map((nd) => (
                  <div key={nd.id} className="rounded-lg border border-line bg-sunken/30 p-3.5 text-[13px] space-y-1.5">
                    <div className="flex items-center gap-2">
                      <span className="rounded bg-line px-1.5 py-0.2 font-mono text-[10px] font-bold text-ink">
                        NANDA {nd.nandaCode}
                      </span>
                      <span className="font-semibold text-ink">{nd.title}</span>
                    </div>
                    <p className="text-[11.5px] text-ink-2">
                      Mục tiêu can thiệp: <span className="font-medium text-ink">{nd.targetGoal}</span>
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* MODAL 1: ADD ROW TO PHIẾU CHĂM SÓC MS: 09/BV-01 */}
      {addRowModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 backdrop-blur-xs p-4 overflow-y-auto">
          <div className="w-full max-w-2xl rounded-xl border border-line-strong bg-surface p-6 shadow-xl space-y-4 my-8">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <div>
                <h3 className="text-[16px] font-bold text-ink">Thêm Dòng Theo Dõi / Chăm Sóc Mới</h3>
                <p className="text-[12px] text-ink-2">
                  Phiếu Chăm Sóc MS: 09/BV-01 • Quy chuẩn ghi hồ sơ bệnh án Bộ Y tế
                </p>
              </div>
              <button
                type="button"
                onClick={() => setAddRowModalOpen(false)}
                className="text-ink-2 hover:text-ink p-1 rounded-md"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {/* Form Fields */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-[13px]">
              <div>
                <label className="block text-[12px] font-medium text-ink">Giờ ghi nhận (Giờ, phút):</label>
                <input
                  type="text"
                  value={rowGio}
                  onChange={(e) => setRowGio(e.target.value)}
                  className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink font-mono"
                  placeholder="10:00"
                />
              </div>

              <div>
                <label className="block text-[12px] font-medium text-ink">Phân loại diễn tiến:</label>
                <select
                  value={rowLoai}
                  onChange={(e) => setRowLoai(e.target.value as DongPhieuLoai)}
                  className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink"
                >
                  <option value="theo_doi">Theo dõi định kỳ (theo_doi)</option>
                  <option value="nhan_benh">Tiếp nhận người bệnh (nhan_benh)</option>
                  <option value="thu_thuat">Thủ thuật / Y lệnh (thu_thuat)</option>
                  <option value="dem">Theo dõi đêm (dem)</option>
                  <option value="ban_giao_tua">Bàn giao ca trực (ban_giao_tua)</option>
                  <option value="nhan_ca">Nhận ca trực (nhan_ca)</option>
                </select>
              </div>
            </div>

            {/* Quick Templates Bar */}
            <div className="rounded-lg border border-line bg-sunken/40 p-3 space-y-1.5">
              <span className="text-[11px] font-bold uppercase tracking-wider text-ink font-mono">
                Mẫu Nhập Nhanh Theo Hệ Cơ Quan:
              </span>
              <div className="flex flex-wrap gap-1.5">
                <button
                  type="button"
                  onClick={() =>
                    insertSnippet(
                      '- NB tỉnh táo, tiếp xúc tốt, da niêm hồng nhạt. DHST: Mạch 84 l/p, HA 120/80 mmHg, SpO2 96%, T: 37.8°C.',
                      '- Thực hiện đo DHST. Lau mát hạ sốt bằng nước ấm. Cho uống nhiều nước.'
                    )
                  }
                  className="rounded bg-surface border border-line px-2 py-1 text-[11px] font-medium text-ink hover:bg-line transition-colors"
                >
                  + Sinh hiệu & Thân nhiệt
                </button>

                <button
                  type="button"
                  onClick={() =>
                    insertSnippet(
                      '- NB còn ho khạc đờm đặc màu rỉ sắt, thở êm 20 l/p, phổi còn ít ran nổ đáy P, không co kéo cơ hô hấp.',
                      '- Vỗ rung dẫn lưu tư thế đáy phổi P. Hướng dẫn NB tập thở sâu và ho khạc hiệu quả.'
                    )
                  }
                  className="rounded bg-surface border border-line px-2 py-1 text-[11px] font-medium text-ink hover:bg-line transition-colors"
                >
                  + Hô hấp & Vỗ rung
                </button>

                <button
                  type="button"
                  onClick={() =>
                    insertSnippet(
                      '- Đường truyền kim luồn G22 cẳng tay P: Chân kim khô sạch, không sưng đỏ, không đau (VIP score 0).',
                      '- Sát khuẩn vị trí tiêm, bảo đảm dây truyền thông suốt. Theo dõi thang điểm VIP.'
                    )
                  }
                  className="rounded bg-surface border border-line px-2 py-1 text-[11px] font-medium text-ink hover:bg-line transition-colors"
                >
                  + Kim luồn & VIP score
                </button>

                <button
                  type="button"
                  onClick={() =>
                    insertSnippet(
                      '- Thực hiện y lệnh thuốc Ceftriaxone 2g TTM theo đúng 5 Đúng. NB không có phản ứng quá mẫn sau tiêm.',
                      '- Theo dõi sát dấu hiệu sinh tồn trong và sau khi truyền dịch/tiêm kháng sinh.'
                    )
                  }
                  className="rounded bg-surface border border-line px-2 py-1 text-[11px] font-medium text-ink hover:bg-line transition-colors"
                >
                  + Thực hiện thuốc kháng sinh
                </button>
              </div>
            </div>

            {/* Text Areas */}
            <div className="space-y-3 text-[13px]">
              <div>
                <label className="block text-[12px] font-medium text-ink">
                  1. Theo dõi diễn biến (mỗi gạch đầu dòng là một nhận định):
                </label>
                <textarea
                  rows={4}
                  value={rowDienBien}
                  onChange={(e) => setRowDienBien(e.target.value)}
                  className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-2 text-ink font-mono text-[12px]"
                  placeholder="- NB tỉnh táo, đỡ sốt, còn ho nhẹ&#10;- Đau ngực V:1/10&#10;- Kim luồn cẳng tay P chân kim khô, VIP 0"
                />
              </div>

              <div>
                <label className="block text-[12px] font-medium text-ink">
                  2. Thực hiện y lệnh / chăm sóc (mỗi gạch đầu dòng là một can thiệp):
                </label>
                <textarea
                  rows={4}
                  value={rowChamSoc}
                  onChange={(e) => setRowChamSoc(e.target.value)}
                  className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-2 text-ink font-mono text-[12px]"
                  placeholder="- Thực hiện y lệnh thuốc theo cữ&#10;- Cho nằm đầu cao 30 độ&#10;- Dặn dò người bệnh gọi chuông khi cần hỗ trợ"
                />
              </div>

              <div>
                <label className="block text-[12px] font-medium text-ink">Điều dưỡng ký tên:</label>
                <input
                  type="text"
                  value={rowKyTen}
                  onChange={(e) => setRowKyTen(e.target.value)}
                  className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink"
                />
              </div>
            </div>

            {/* Modal Actions */}
            <div className="flex items-center justify-end gap-2 border-t border-line pt-3">
              <button
                type="button"
                onClick={() => setAddRowModalOpen(false)}
                className="rounded-lg border border-line px-4 py-2 text-[13px] font-medium text-ink-2 hover:bg-sunken"
              >
                Hủy
              </button>
              <button
                type="button"
                onClick={handleAddRow}
                disabled={!rowDienBien.trim() || !rowChamSoc.trim()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-ink bg-ink px-4 py-2 text-[13px] font-semibold text-surface hover:bg-ink-2 transition-colors disabled:opacity-50"
              >
                <Plus className="h-4 w-4" />
                <span>Ghi vào Phiếu Chăm Sóc</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL 2: INDEPENDENT DOUBLE CHECK (2 NURSES) FOR HIGH-ALERT DRUGS */}
      {doubleCheckModalItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 backdrop-blur-xs p-4">
          <div className="w-full max-w-lg rounded-xl border border-red-500/40 bg-surface p-6 shadow-xl space-y-4">
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-red-500/15 text-red-700">
                <ShieldAlert className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-[16px] font-bold text-red-900">
                  Kiểm Tra Độc Lập Hai Điều Dưỡng (Double-Check)
                </h3>
                <p className="text-[12px] text-red-800">
                  Thuốc Nguy Cơ Cao: <strong className="text-red-950">{doubleCheckModalItem.drugName}</strong>
                </p>
              </div>
            </div>

            <div className="rounded-lg border border-red-500/20 bg-red-500/5 p-3.5 text-[12.5px] text-red-900 space-y-2">
              <div className="font-semibold">Nội dung đối chiếu bắt buộc:</div>
              <ul className="list-disc pl-5 space-y-1">
                <li>Kiểm tra đúng tên người bệnh: <strong>{patient.fullName}</strong> ({patient.pid})</li>
                <li>Kiểm tra liều lượng và hàm lượng thuốc: <strong>{doubleCheckModalItem.dose}</strong></li>
                <li>Đường dùng: <strong>{doubleCheckModalItem.route}</strong> lúc <strong>{doubleCheckModalItem.scheduledTime}</strong></li>
                <li>Chỉ số cận lâm sàng liên quan (ví dụ: INR gần nhất = 2.45 đạt mục tiêu 2.0-3.0)</li>
                <li>Kiểm tra dấu hiệu xuất huyết / hạ đường huyết / quá liều trên lâm sàng</li>
              </ul>
            </div>

            <div className="space-y-3 text-[13px]">
              <div>
                <label className="block text-[12px] font-medium text-ink">Họ tên Điều dưỡng thứ hai đối chiếu (Witness Nurse):</label>
                <input
                  type="text"
                  value={witnessNurseName}
                  onChange={(e) => setWitnessNurseName(e.target.value)}
                  className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink font-semibold"
                />
              </div>

              <label className="flex items-start gap-2.5 cursor-pointer pt-1">
                <input
                  type="checkbox"
                  checked={doubleCheckConfirmed}
                  onChange={(e) => setDoubleCheckConfirmed(e.target.checked)}
                  className="mt-0.5 rounded border-line"
                />
                <span className="text-[12px] text-ink font-medium">
                  Tôi đã đối chiếu độc lập hồ sơ, y lệnh, thể thức nhãn thuốc và xác nhận an toàn để thực hiện dùng thuốc cho người bệnh.
                </span>
              </label>
            </div>

            <div className="flex items-center justify-end gap-2 border-t border-line pt-3">
              <button
                type="button"
                onClick={() => setDoubleCheckModalItem(null)}
                className="rounded-lg border border-line px-3.5 py-1.5 text-[13px] font-medium text-ink-2 hover:bg-sunken"
              >
                Hủy
              </button>
              <button
                type="button"
                disabled={!doubleCheckConfirmed || !witnessNurseName.trim()}
                onClick={handleConfirmDoubleCheck}
                className="inline-flex items-center gap-1.5 rounded-lg border border-red-700 bg-red-700 px-4 py-1.5 text-[13px] font-semibold text-surface hover:bg-red-800 transition-colors disabled:opacity-50"
              >
                <UserCheck className="h-4 w-4" />
                <span>Ký Xác Nhận Double-Check</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL 3: 5 RIGHTS CHECKLIST & EMAR ADMINISTER CONFIRMATION */}
      {administerModalItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 backdrop-blur-xs p-4">
          <div className="w-full max-w-md rounded-xl border border-line-strong bg-surface p-6 shadow-xl space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <div className="flex items-center gap-2">
                <Pill className="h-5 w-5 text-emerald-600" />
                <h3 className="text-[16px] font-bold text-ink">Bảng Kiểm 5 Đúng Đầu Giường</h3>
              </div>
              <button
                type="button"
                onClick={() => setAdministerModalItem(null)}
                className="text-ink-2 hover:text-ink p-1 rounded-md"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="rounded-lg border border-line bg-sunken/40 p-3 text-[13px] space-y-1">
              <div className="font-bold text-ink">{administerModalItem.drugName}</div>
              <div className="text-[12px] text-ink-2">
                Liều: {administerModalItem.dose} • Đường dùng: {administerModalItem.route} • Giờ: {administerModalItem.scheduledTime}
              </div>
            </div>

            {/* 5 Rights Checkboxes */}
            <div className="space-y-2 text-[12.5px]">
              <label className="flex items-center gap-2.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={fiveRights.patient}
                  onChange={(e) => setFiveRights({ ...fiveRights, patient: e.target.checked })}
                  className="rounded border-line"
                />
                <span className="text-ink">1. Đúng người bệnh (Họ tên: {patient.fullName}, Số HS: {patient.pid})</span>
              </label>

              <label className="flex items-center gap-2.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={fiveRights.drug}
                  onChange={(e) => setFiveRights({ ...fiveRights, drug: e.target.checked })}
                  className="rounded border-line"
                />
                <span className="text-ink">2. Đúng thuốc (Đối chiếu nhãn lọ: {administerModalItem.drugName})</span>
              </label>

              <label className="flex items-center gap-2.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={fiveRights.dose}
                  onChange={(e) => setFiveRights({ ...fiveRights, dose: e.target.checked })}
                  className="rounded border-line"
                />
                <span className="text-ink">3. Đúng liều ({administerModalItem.dose})</span>
              </label>

              <label className="flex items-center gap-2.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={fiveRights.route}
                  onChange={(e) => setFiveRights({ ...fiveRights, route: e.target.checked })}
                  className="rounded border-line"
                />
                <span className="text-ink">4. Đúng đường dùng ({administerModalItem.route})</span>
              </label>

              <label className="flex items-center gap-2.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={fiveRights.time}
                  onChange={(e) => setFiveRights({ ...fiveRights, time: e.target.checked })}
                  className="rounded border-line"
                />
                <span className="text-ink">5. Đúng giờ ({administerModalItem.scheduledTime})</span>
              </label>
            </div>

            <div className="flex items-center justify-end gap-2 border-t border-line pt-3">
              <button
                type="button"
                onClick={() => setAdministerModalItem(null)}
                className="rounded-lg border border-line px-3.5 py-1.5 text-[13px] font-medium text-ink-2 hover:bg-sunken"
              >
                Hủy
              </button>
              <button
                type="button"
                disabled={
                  !fiveRights.patient ||
                  !fiveRights.drug ||
                  !fiveRights.dose ||
                  !fiveRights.route ||
                  !fiveRights.time
                }
                onClick={handleConfirmAdminister}
                className="inline-flex items-center gap-1.5 rounded-lg border border-ink bg-ink px-4 py-1.5 text-[13px] font-semibold text-surface hover:bg-ink-2 transition-colors disabled:opacity-50"
              >
                <CheckCircle2 className="h-4 w-4" />
                <span>Hoàn tất Dùng thuốc</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL 4: REQUEST DOCTOR ORDER */}
      {requestModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 backdrop-blur-xs p-4">
          <div className="w-full max-w-md rounded-xl border border-line-strong bg-surface p-6 shadow-xl space-y-4">
            <h3 className="text-[16px] font-bold text-ink">Đề xuất Y lệnh gửi Bác sĩ điều trị</h3>
            <p className="text-[12px] text-ink-2">
              Điều dưỡng gửi yêu cầu y lệnh bổ sung. Yêu cầu sẽ xuất hiện ngay lập tức trong Hộp thư Duyệt y lệnh của Bác sĩ.
            </p>

            <div className="space-y-3 text-[13px]">
              <div>
                <label className="block text-[12px] font-medium text-ink">Nội dung y lệnh đề xuất:</label>
                <input
                  type="text"
                  value={fluidTitle}
                  onChange={(e) => setFluidTitle(e.target.value)}
                  className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink"
                />
              </div>

              <div>
                <label className="block text-[12px] font-medium text-ink">Biện luận lâm sàng đầu giường:</label>
                <textarea
                  rows={3}
                  value={fluidJustification}
                  onChange={(e) => setFluidJustification(e.target.value)}
                  className="mt-1 w-full rounded-md border border-line bg-sunken px-3 py-1.5 text-ink"
                />
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setRequestModalOpen(false)}
                className="rounded-lg border border-line px-3.5 py-1.5 text-[13px] font-medium text-ink-2 hover:bg-sunken"
              >
                Hủy
              </button>
              <button
                type="button"
                onClick={handleSendOrderRequest}
                className="inline-flex items-center gap-1.5 rounded-lg border border-ink bg-ink px-4 py-1.5 text-[13px] font-semibold text-surface hover:bg-ink-2 transition-colors"
              >
                <Send className="h-4 w-4" />
                <span>Gửi đề xuất tới Bác sĩ</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MODAL 5: PRINT PREVIEW FOR PHIẾU CHĂM SÓC MS: 09/BV-01 */}
      {printPreviewOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/60 backdrop-blur-xs p-4 overflow-y-auto">
          <div className="w-full max-w-4xl rounded-xl border border-line-strong bg-surface p-8 shadow-2xl space-y-6 my-8">
            <div className="flex items-center justify-between border-b border-line pb-4">
              <div className="flex items-center gap-2">
                <Printer className="h-5 w-5 text-ink" />
                <h3 className="text-[17px] font-bold text-ink">Bản In Hồ Sơ Bệnh Án - Mẫu MS: 09/BV-01</h3>
              </div>
              <button
                type="button"
                onClick={() => setPrintPreviewOpen(false)}
                className="text-ink-2 hover:text-ink p-1 rounded-md"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {/* Simulated Paper Document */}
            <div className="rounded-lg border border-line bg-white p-6 text-black font-serif text-[13px] space-y-4 shadow-inner">
              <div className="flex justify-between items-start border-b border-black pb-3">
                <div className="text-[11px] leading-tight">
                  <p className="font-bold uppercase">SỞ Y TẾ TP. HÀ NỘI</p>
                  <p className="font-semibold uppercase">BỆNH VIỆN ĐA KHOA TUYẾN TỈNH</p>
                  <p>Khoa: Khoa Nội Tổng Hợp</p>
                </div>
                <div className="text-right text-[11px] leading-tight">
                  <p className="font-bold">MS: 09/BV-01</p>
                  <p>Số vào viện: {patient.pid}</p>
                  <p>Phiếu số: {phieuChamSoc?.phieu_so || `PCS-${patient.pid}`}</p>
                </div>
              </div>

              <div className="text-center space-y-1">
                <h2 className="text-[20px] font-bold uppercase tracking-wider">PHIẾU CHĂM SÓC</h2>
                <p className="text-[12px] italic">
                  Họ tên người bệnh: <strong className="uppercase">{patient.fullName}</strong> • Tuổi: <strong>{patient.age}</strong> • Giới: <strong>{patient.gender}</strong>
                </p>
                <p className="text-[12px] italic">
                  Số buồng: <strong>302</strong> • Số giường: <strong>{patient.bed}</strong> • Chẩn đoán: <strong>{encounter.diagnosis.primaryDiagnosis.title}</strong>
                </p>
              </div>

              <table className="w-full border-collapse border border-black text-[12px]">
                <thead>
                  <tr className="border-b border-black bg-neutral-100 text-center font-bold">
                    <th className="border border-black p-2 w-[85px]">Ngày</th>
                    <th className="border border-black p-2 w-[75px]">Giờ, phút</th>
                    <th className="border border-black p-2">Theo dõi diễn biến</th>
                    <th className="border border-black p-2">Thực hiện y lệnh / chăm sóc</th>
                    <th className="border border-black p-2 w-[110px]">Ký tên</th>
                  </tr>
                </thead>
                <tbody>
                  {phieuChamSoc?.dong.map((row) => (
                    <tr key={row.id} className="align-top">
                      <td className="border border-black p-2 font-mono text-center">{row.ngay}</td>
                      <td className="border border-black p-2 font-mono text-center font-bold">{row.gio}</td>
                      <td className="border border-black p-2 space-y-1">
                        {row.theo_doi_dien_bien.map((l, i) => (
                          <div key={i}>{l}</div>
                        ))}
                      </td>
                      <td className="border border-black p-2 space-y-1">
                        {row.thuc_hien_y_lenh_cham_soc.map((l, i) => (
                          <div key={i}>{l}</div>
                        ))}
                      </td>
                      <td className="border border-black p-2 text-center italic">{row.ky_ten || 'ĐD. Lê Thị Hương'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setPrintPreviewOpen(false)}
                className="rounded-lg border border-line px-4 py-2 text-[13px] font-medium text-ink-2 hover:bg-sunken"
              >
                Đóng
              </button>
              <button
                type="button"
                onClick={() => window.print()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-ink bg-ink px-4 py-2 text-[13px] font-semibold text-surface hover:bg-ink-2 transition-colors"
              >
                <Printer className="h-4 w-4" />
                <span>In Hồ Sơ Ngay</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
