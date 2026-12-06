import { HospitalHeader, PatientMeta, PrintFooter, type PrintTemplateProps, safe } from './PrintShared'

export function ClsOrderTemplate({ rec, sheet, printedAt, auditHash }: PrintTemplateProps) {
  const liveOrders = sheet.lines.filter((l) => !l.removed)
  const labOrders = liveOrders.filter((l) => l.kind === 'lab')
  return (
    <div>
      <HospitalHeader formCode="MS: 03/BV-01" formTitle="PHIẾU CHỈ ĐỊNH CẬN LÂM SÀNG" />
      <PatientMeta rec={rec} sheet={sheet} />
      <table className="w-full border-collapse border border-black text-[12px]">
        <thead>
          <tr className="bg-neutral-100">
            <th className="border border-black p-1.5 text-center w-10">STT</th>
            <th className="border border-black p-1.5 text-left">Dịch vụ Cận lâm sàng</th>
            <th className="border border-black p-1.5 text-left">Ba Lý do Lâm sàng Chỉ định (Bộ Y tế)</th>
            <th className="border border-black p-1.5 text-center w-24">Mức ưu tiên</th>
          </tr>
        </thead>
        <tbody>
          {(labOrders.length ? labOrders : liveOrders).map((ln, idx) => (
            <tr key={ln.id}>
              <td className="border border-black p-1.5 text-center">{idx + 1}</td>
              <td className="border border-black p-1.5 font-bold">{ln.drug || ln.text}</td>
              <td className="border border-black p-1.5">
                1. {safe(ln.reason || 'Đánh giá bilan viêm và tiên lượng bệnh')}
                <br />
                2. Đối chiếu đáp ứng phác đồ kháng sinh/điều trị
                <br />
                3. Sàng lọc biến chứng suy tạng (eGFR, điện giải, hô hấp)
              </td>
              <td className="border border-black p-1.5 text-center font-bold">
                {ln.highAlert ? 'STAT' : 'THƯỜNG QUY'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="mt-8 flex justify-between text-center text-[12px]">
        <div>
          <p className="font-bold">KỸ THUẬT VIÊN THỰC HIỆN</p>
          <p className="mt-12 text-black/60 italic">(Ký và ghi rõ họ tên)</p>
        </div>
        <div>
          <p>Ngày {new Date().getDate()} tháng {new Date().getMonth() + 1} năm {new Date().getFullYear()}</p>
          <p className="font-bold">BÁC SĨ CHỈ ĐỊNH</p>
          <p className="mt-12 text-black/60 italic">(Ký và ghi rõ họ tên)</p>
        </div>
      </div>
      <PrintFooter version={sheet.version} printedAt={printedAt} hash={auditHash} />
    </div>
  )
}

export function OpdPrescriptionTemplate({ rec, sheet, printedAt, auditHash }: PrintTemplateProps) {
  const drugOrders = sheet.lines.filter((l) => !l.removed && l.kind === 'drug')
  return (
    <div>
      <HospitalHeader formCode="TT 52/2017/TT-BYT" formTitle="ĐƠN THUỐC NGOẠI TRÚ" />
      <PatientMeta rec={rec} sheet={sheet} />
      <ol className="list-decimal pl-5 text-[12.5px] leading-relaxed">
        {drugOrders.map((ln) => (
          <li key={ln.id} className="mb-2">
            <div className="flex justify-between font-bold">
              <span>{ln.drug}</span>
              <span>Số lượng: {safe(ln.duration || '07 ngày')}</span>
            </div>
            <div className="text-[12px] text-black/80">
              Cách dùng: {safe(ln.frequency)} · Đường dùng: {safe(ln.route)}
              <br />
              Chia cữ: Sáng [___] viên, Trưa [___] viên, Chiều [___] viên, Tối [___] viên.
            </div>
          </li>
        ))}
      </ol>
      <div className="mt-4 rounded border border-black/20 p-2 text-[12px]">
        <b>Lời dặn của bác sĩ:</b> Uống thuốc đúng giờ, không tự ý ngưng thuốc. Tái khám ngay khi có dấu hiệu bất thường.
        <br />
        <b>Khám lại sau:</b> [___] ngày hoặc khi hết thuốc.
      </div>
      <div className="mt-6 flex justify-end text-center text-[12px]">
        <div>
          <p>Ngày {new Date().getDate()} tháng {new Date().getMonth() + 1} năm {new Date().getFullYear()}</p>
          <p className="font-bold">BÁC SĨ KHÁM BỆNH</p>
          <p className="mt-12 font-bold">{safe(sheet.lines[0]?.confirm?.doctor_order || 'Bác sĩ điều trị')}</p>
        </div>
      </div>
      <PrintFooter version={sheet.version} printedAt={printedAt} hash={auditHash} />
    </div>
  )
}

export function InpatientTreatmentSheetTemplate({ rec, sheet, printedAt, auditHash }: PrintTemplateProps) {
  const liveOrders = sheet.lines.filter((l) => !l.removed)
  return (
    <div>
      <HospitalHeader formCode="MS: 01/BV-01" formTitle="TỜ ĐIỀU TRỊ NỘI TRÚ" />
      <PatientMeta rec={rec} sheet={sheet} />
      <table className="w-full border-collapse border border-black text-[12px]">
        <thead>
          <tr className="bg-neutral-100">
            <th className="border border-black p-1.5 w-24">Ngày/Giờ</th>
            <th className="border border-black p-1.5 text-left">Diễn biến bệnh (Triệu chứng, Sinh hiệu)</th>
            <th className="border border-black p-1.5 text-left">Y lệnh điều trị (Thuốc & Chăm sóc)</th>
            <th className="border border-black p-1.5 text-center w-28">Ký tên</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td className="border border-black p-2 align-top text-center font-mono">
              {new Date().toLocaleDateString('vi-VN')}
              <br />
              08:00
            </td>
            <td className="border border-black p-2 align-top text-[11.5px]">
              - Mạch: {safe(rec.vitals.find((v) => v.key === 'hr')?.value)} l/p
              <br />
              - HA: {safe(rec.vitals.find((v) => v.key === 'sbp')?.value)}/{safe(rec.vitals.find((v) => v.key === 'dbp')?.value)} mmHg
              <br />
              - Thân nhiệt: {safe(rec.vitals.find((v) => v.key === 'temp')?.value)}°C
              <br />
              - SpO2: {safe(rec.vitals.find((v) => v.key === 'spo2')?.value)}%
              <br />
              - Diễn biến: {safe(rec.chiefComplaint)}
            </td>
            <td className="border border-black p-2 align-top text-[11.5px]">
              {liveOrders.map((ln, idx) => (
                <div key={ln.id} className="mb-1">
                  {idx + 1}. <b>{ln.drug || ln.text}</b> ({[ln.dose, ln.route, ln.frequency].filter(Boolean).join(' · ') || '[___]'})
                  {ln.overridden && <span className="font-bold text-danger"> [GHI ĐÈ: {ln.override_reason}]</span>}
                </div>
              ))}
            </td>
            <td className="border border-black p-2 align-top text-center">
              <p className="font-bold text-[11px]">Bác sĩ ký</p>
              <p className="mt-8 text-[11px]">{safe(sheet.lines[0]?.confirm?.doctor_order || 'BS Điều trị')}</p>
            </td>
          </tr>
        </tbody>
      </table>
      <PrintFooter version={sheet.version} printedAt={printedAt} hash={auditHash} />
    </div>
  )
}

export function Mar24hChartTemplate({ rec, sheet, tasks = [], printedAt, auditHash }: PrintTemplateProps) {
  const drugOrders = sheet.lines.filter((l) => !l.removed && l.kind === 'drug')
  const slots = ['08:00', '12:00', '16:00', '20:00']
  const taskCell = (drugName: string, slot: string) => {
    const matched = tasks.filter(
      (t) =>
        t.title.toLowerCase().includes(drugName.toLowerCase().split(' ')[0]) &&
        (t.scheduled_time || '').startsWith(slot.slice(0, 2)),
    )
    if (!matched.length) return '[___]'
    const t = matched[0]
    if (t.status === 'COMPLETED') return '✓'
    if (t.status === 'HELD') return 'HOÃN'
    if (t.status === 'CANCELLED') return 'NGỪNG'
    return '[___]'
  }
  const signerLabel = (drugName: string) => {
    const done = tasks.find(
      (t) => t.title.toLowerCase().includes(drugName.toLowerCase().split(' ')[0]) && t.status === 'COMPLETED',
    )
    if (!done) return 'ĐD: [___]'
    return `ĐD: ${done.executed_by || 'Đã ký'}${done.double_check_nurse_id ? ` / ĐK: ${done.double_check_nurse_id}` : ''}`
  }
  return (
    <div>
      <HospitalHeader formCode="JCI IPSG 1-3" formTitle="BẢNG MAR & CÔNG KHAI THUỐC 24 GIỜ" />
      <PatientMeta rec={rec} sheet={sheet} />
      <table className="w-full border-collapse border border-black text-[11.5px]">
        <thead>
          <tr className="bg-neutral-100">
            <th className="border border-black p-1 text-center w-8">#</th>
            <th className="border border-black p-1 text-left">Tên thuốc, hàm lượng, đường dùng</th>
            {slots.map((s) => (
              <th key={s} className="border border-black p-1 text-center w-16">{s}</th>
            ))}
            <th className="border border-black p-1 text-center w-24">ĐD Ký / Đối kiểm</th>
          </tr>
        </thead>
        <tbody>
          {drugOrders.map((ln, idx) => (
            <tr key={ln.id}>
              <td className="border border-black p-1 text-center">{idx + 1}</td>
              <td className="border border-black p-1">
                <b>{ln.drug}</b>
                <div className="text-[10.5px] text-black/70">
                  {[ln.dose, ln.route, ln.frequency].filter(Boolean).join(' · ') || '[___]'}
                </div>
              </td>
              {slots.map((slot) => (
                <td key={slot} className="border border-black p-1 text-center font-bold">
                  {taskCell(ln.drug, slot)}
                </td>
              ))}
              <td className="border border-black p-1 text-center text-[10px]">
                {signerLabel(ln.drug)}
                {ln.highAlert && <div className="font-bold text-danger">IPSG 3: Nguy cơ cao</div>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <PrintFooter version={sheet.version} printedAt={printedAt} hash={auditHash} />
    </div>
  )
}

