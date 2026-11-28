import { QrCode } from 'lucide-react'
import { HospitalHeader, PatientMeta, PrintFooter, type PrintTemplateProps, safe } from './PrintShared'

function vitalValue(rec: PrintTemplateProps['rec'], key: string): string {
  const v = rec.vitals.find((x) => x.key === key)
  return v ? safe(v.value) : '[___]'
}

export function NursingCareSheet09Template({ rec, sheet, printedAt, auditHash }: PrintTemplateProps) {
  const liveDrugOrders = sheet.lines.filter((l) => !l.removed && l.kind === 'drug')
  const spo2 = vitalValue(rec, 'spo2')
  const temp = vitalValue(rec, 'temp')
  const hr = vitalValue(rec, 'hr')
  const sbp = vitalValue(rec, 'sbp')
  const dbp = vitalValue(rec, 'dbp')
  const rr = vitalValue(rec, 'rr')
  const mar = rec.clinicalBrief?.nursing_handover_mar
  const alerts = mar?.special_care_alerts ?? []

  return (
    <div>
      <HospitalHeader formCode="TT 32/2023/TT-BYT · MẪU 37/BV2 – 38/BV2" formTitle="PHIẾU THEO DÕI VÀ CHĂM SÓC ĐIỀU DƯỠNG" />
      <PatientMeta rec={rec} sheet={sheet} />
      <table className="w-full border-collapse border border-black text-[12px]">
        <thead>
          <tr className="bg-neutral-100">
            <th className="border border-black p-1.5 w-24">Ngày/Giờ</th>
            <th className="border border-black p-1.5 text-left">Theo dõi diễn biến (Triệu chứng, Dấu hiệu sinh tồn)</th>
            <th className="border border-black p-1.5 text-left">Thực hiện y lệnh & Can thiệp chăm sóc (NIC / NANDA-I)</th>
            <th className="border border-black p-1.5 text-center w-24">Ký tên</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td className="border border-black p-2 align-top text-center font-mono">
              {printedAt.split(' ')[0] || '[___]'}
              <br />
              {printedAt.split(' ')[1] || '[___]'}
            </td>
            <td className="border border-black p-2 align-top text-[11.5px]">
              - Lý do / Diễn biến: {safe(rec.chiefComplaint)}
              <br />
              - Sinh hiệu: Mạch {hr} l/p · HA {sbp}/{dbp} mmHg · Thân nhiệt {temp}°C · Nhịp thở {rr} l/p · SpO₂ {spo2}%
              <br />
              - Điểm Braden: {safe(rec.nursing.braden)} điểm · Điểm Morse: {safe(rec.nursing.morse)} điểm
              <br />
              - Cấp chăm sóc: {safe(mar?.care_level)}
            </td>
            <td className="border border-black p-2 align-top text-[11.5px]">
              {liveDrugOrders.length > 0 ? (
                liveDrugOrders.map((ln) => (
                  <div key={ln.id}>
                    - {ln.drug} ({[ln.dose, ln.route, ln.frequency].filter(Boolean).join(' · ') || '[___]'})
                  </div>
                ))
              ) : (
                <div>- Y lệnh thuốc thực hiện: [___]</div>
              )}
              {alerts.length > 0 ? (
                alerts.map((a, idx) => <div key={idx}>- Lưu ý chăm sóc: {a}</div>)
              ) : (
                <div>- Lưu ý chăm sóc đặc biệt: [___]</div>
              )}
              <div>- Lượng nước tiểu / Bilan dịch: [___] ml</div>
            </td>
            <td className="border border-black p-2 align-top text-center">
              <p className="font-bold text-[11px]">ĐD Chăm sóc</p>
              <p className="mt-8 text-[11px]">[___]</p>
            </td>
          </tr>
        </tbody>
      </table>
      <PrintFooter version={sheet.version} printedAt={printedAt} hash={auditHash} />
    </div>
  )
}

export function SbarHandoverTemplate({ rec, sheet, printedAt, auditHash }: PrintTemplateProps) {
  const sbar = rec.clinicalBrief?.sbar_handover
  const pendingTasks = sbar?.pending_tasks ?? []
  return (
    <div>
      <HospitalHeader formCode="SBAR PROTOCOL" formTitle="PHIẾU BÀN GIAO CHUYỂN KHOA (SBAR)" />
      <PatientMeta rec={rec} sheet={sheet} />
      <div className="grid gap-3 text-[12.5px] leading-relaxed">
        <div className="rounded border border-black/30 p-2.5">
          <b className="text-black uppercase">S — Situation (Tình trạng hiện tại):</b>
          <p className="m-0 mt-0.5">
            {safe(sbar?.situation || (rec.diagnoses[0]?.title ? `Người bệnh ${safe(rec.label)}, ${safe(rec.age)} tuổi, chẩn đoán ${rec.diagnoses[0].title}.` : ''))}
          </p>
        </div>
        <div className="rounded border border-black/30 p-2.5">
          <b className="text-black uppercase">B — Background (Bệnh sử & Yếu tố nền):</b>
          <p className="m-0 mt-0.5">
            {safe(sbar?.background || rec.history || rec.chiefComplaint)} · Thuốc nền: {rec.homeMeds.length ? rec.homeMeds.join(', ') : '[___]'} · Dị ứng: {rec.allergies.length ? rec.allergies.join(', ') : 'Chưa ghi nhận'}.
          </p>
        </div>
        <div className="rounded border border-black/30 p-2.5">
          <b className="text-black uppercase">A — Assessment (Đánh giá & Theo dõi nồng độ thuốc):</b>
          <p className="m-0 mt-0.5">
            {safe(sbar?.assessment)} · HA {vitalValue(rec, 'sbp')}/{vitalValue(rec, 'dbp')} mmHg, Mạch {vitalValue(rec, 'hr')} l/p, SpO₂ {vitalValue(rec, 'spo2')}%.
            <br />
            Theo dõi nồng độ thuốc: {safe(rec.clinicalBrief?.pk_tail_watch?.drug)}.
          </p>
        </div>
        <div className="rounded border border-black/30 p-2.5">
          <b className="text-black uppercase">R — Recommendation (Đề xuất & Cận lâm sàng chờ):</b>
          <p className="m-0 mt-0.5">
            {safe(sbar?.recommendation)}
            <br />
            Cận lâm sàng / việc bàn giao đang chờ: {pendingTasks.length ? pendingTasks.join('; ') : '[___]'}.
          </p>
        </div>
      </div>
      <div className="mt-6 flex justify-between text-center text-[12px]">
        <div>
          <p className="font-bold">ĐIỀU DƯỠNG BÀN GIAO</p>
          <p className="mt-10 italic">(Ký và ghi rõ họ tên)</p>
        </div>
        <div>
          <p className="font-bold">ĐIỀU DƯỠNG TIẾP NHẬN</p>
          <p className="mt-10 italic">(Ký và ghi rõ họ tên)</p>
        </div>
      </div>
      <PrintFooter version={sheet.version} printedAt={printedAt} hash={auditHash} />
    </div>
  )
}

export function DischargeSummary01Template({ rec, sheet, printedAt, auditHash }: PrintTemplateProps) {
  const drugOrders = sheet.lines.filter((l) => !l.removed && l.kind === 'drug')
  const admittedDate = rec.admittedAt ? new Date(rec.admittedAt).toLocaleDateString('vi-VN') : '[___]'
  const dischargedDate = rec.dischargedAt ? new Date(rec.dischargedAt).toLocaleDateString('vi-VN') : '[___]'
  const redFlags = rec.clinicalBrief?.caregiver_instructions?.five_red_flags_go_to_hospital_immediately ?? []

  return (
    <div>
      <HospitalHeader formCode="MẪU 01/BV-BYT" formTitle="GIẤY TỔNG KẾT BỆNH ÁN XUẤT VIỆN" />
      <PatientMeta rec={rec} sheet={sheet} />
      <div className="grid gap-2.5 text-[12.5px] leading-relaxed">
        <div>
          <b>1. Quá trình bệnh lý và diễn biến lâm sàng:</b>
          <p className="m-0 mt-0.5">
            Người bệnh nhập viện ngày {admittedDate} vì {safe(rec.chiefComplaint)}. Phác đồ áp dụng: {safe(sheet.pathway?.title)}. Diễn biến lâm sàng ghi nhận đến ngày ra viện ({dischargedDate}): {safe(rec.history)}.
          </p>
        </div>
        <div>
          <b>2. Tóm tắt kết quả xét nghiệm cận lâm sàng có giá trị:</b>
          <p className="m-0 mt-0.5">
            {rec.labs.length ? rec.labs.map((l) => `${l.name}: ${l.value} ${l.unit}`).join('; ') : '[___]'}
          </p>
        </div>
        <div>
          <b>3. Phương pháp điều trị đã áp dụng:</b>
          <p className="m-0 mt-0.5">
            {drugOrders.length
              ? drugOrders.map((d) => `${d.drug} (${[d.dose, d.route, d.frequency, d.duration].filter(Boolean).join(' · ') || '[___]'})`).join('; ')
              : '[___]'}
          </p>
        </div>
        <div>
          <b>4. Tình trạng người bệnh ra viện:</b>
          <p className="m-0 mt-0.5">
            Sinh hiệu gần nhất: Mạch {vitalValue(rec, 'hr')} l/p, HA {vitalValue(rec, 'sbp')}/{vitalValue(rec, 'dbp')} mmHg, Thân nhiệt {vitalValue(rec, 'temp')}°C, SpO₂ {vitalValue(rec, 'spo2')}%. Tình trạng lâm sàng khi ra viện: [___].
          </p>
        </div>
        <div>
          <b>5. Hướng điều trị và dặn dò tiếp theo:</b>
          <p className="m-0 mt-0.5">
            Lịch tái khám: [___]. Dấu hiệu cảnh báo cần tái khám ngay: {redFlags.length ? redFlags.join('; ') : '[___]'}.
          </p>
        </div>
      </div>
      <div className="mt-6 flex justify-between text-center text-[12px]">
        <div>
          <p className="font-bold">TRƯỞNG KHOA ĐIỀU TRỊ</p>
          <p className="mt-12 text-black/60 italic">(Ký và đóng dấu)</p>
        </div>
        <div>
          <p>Ngày {new Date().getDate()} tháng {new Date().getMonth() + 1} năm {new Date().getFullYear()}</p>
          <p className="font-bold">BÁC SĨ ĐIỀU TRỊ</p>
          <p className="mt-12 font-bold">{safe(sheet.lines[0]?.confirm?.doctor_order)}</p>
        </div>
      </div>
      <PrintFooter version={sheet.version} printedAt={printedAt} hash={auditHash} />
    </div>
  )
}

export function DischargeInstructionsTemplate({ rec, sheet, printedAt, auditHash }: PrintTemplateProps) {
  const drugOrders = sheet.lines.filter((l) => !l.removed && l.kind === 'drug')
  const guide = rec.clinicalBrief?.caregiver_instructions
  const schedule = guide?.daily_medication_schedule ?? []
  const redFlags = guide?.five_red_flags_go_to_hospital_immediately ?? []
  const slots = [
    { key: 'sáng', title: '1. BUỔI SÁNG', cls: 'border-amber-500 bg-amber-50/40', titleCls: 'text-amber-800' },
    { key: 'trưa', title: '2. BUỔI TRƯA', cls: 'border-sky-500 bg-sky-50/40', titleCls: 'text-sky-800' },
    { key: 'chiều', title: '3. BUỔI CHIỀU', cls: 'border-orange-500 bg-orange-50/40', titleCls: 'text-orange-800' },
    { key: 'tối', title: '4. BUỔI TỐI', cls: 'border-indigo-500 bg-indigo-50/40', titleCls: 'text-indigo-800' },
  ]

  return (
    <div>
      <HospitalHeader formCode="HƯỚNG DẪN BỆNH NHÂN" formTitle="BẢN HƯỚNG DẪN DÙNG THUỐC & DẶN DÒ RA VIỆN" />
      <PatientMeta rec={rec} sheet={sheet} />
      <h3 className="m-0 mb-2 font-bold text-[14px] text-ink uppercase">Lịch Uống Thuốc Tại Nhà (4 Khung Giờ):</h3>
      <div className="grid grid-cols-2 gap-2 text-[12px]">
        {slots.map((slot) => {
          const matched = schedule.find((s) => s.time_of_day.toLowerCase().includes(slot.key))
          return (
            <div key={slot.key} className={`rounded border-2 p-2 ${slot.cls}`}>
              <b className={`text-[13px] ${slot.titleCls}`}>{slot.title}:</b>
              <p className="m-0 mt-1">
                {matched ? matched.instructions : (slot.key === 'sáng' && drugOrders.length ? drugOrders.map((d) => `${d.drug}: ${safe(d.dose)}`).join('; ') : '[___]')}
              </p>
            </div>
          )
        })}
      </div>

      <div className="mt-4 rounded-xl border-2 border-danger bg-danger/5 p-3 text-[12px] text-danger">
        <b className="text-[13px] uppercase flex items-center gap-1 font-bold">
          5 DẤU HIỆU CẢNH BÁO NGUY HIỂM — CẦN ĐẾN CẤP CỨU NGAY LẬP TỨC:
        </b>
        {redFlags.length ? (
          <ol className="m-0 mt-1.5 pl-5 font-semibold leading-relaxed">
            {redFlags.map((flag, idx) => (
              <li key={idx}>{flag}</li>
            ))}
          </ol>
        ) : (
          <p className="m-0 mt-1.5 font-semibold">[___]</p>
        )}
      </div>

      <div className="mt-4 flex items-center justify-between rounded border border-black/30 p-3 text-[12px]">
        <div>
          <p className="m-0 font-bold">ĐIỆN THOẠI LIÊN HỆ KHOA / CẤP CỨU:</p>
          <p className="m-0 text-[13px] font-bold text-danger">Số liên hệ khoa: [___]</p>
          <p className="m-0 mt-1 text-[11px] text-black/60">Chế độ ăn uống / sinh hoạt: {guide?.dietary_rules?.length ? guide.dietary_rules.join('; ') : '[___]'}</p>
        </div>
        <div className="flex flex-col items-center">
          <QrCode className="size-16 text-black" />
          <span className="font-mono text-[9px] mt-0.5">CP-QR-{safe(rec.id)}</span>
        </div>
      </div>
      <PrintFooter version={sheet.version} printedAt={printedAt} hash={auditHash} />
    </div>
  )
}

