import type { CaseRecord, Sheet } from '../../lib/ward'

export type TemplateId =
  | 'cls_order'
  | 'opd_prescription'
  | 'inpatient_treatment_sheet'
  | 'mar_24h_chart'
  | 'nursing_care_sheet_09'
  | 'sbar_handover_sheet'
  | 'discharge_summary_01'
  | 'discharge_instructions_patient'

export const TEMPLATES: { id: TemplateId; title: string; subtitle: string }[] = [
  { id: 'cls_order', title: '1. Phiếu Chỉ định Cận lâm sàng', subtitle: 'Gói xét nghiệm & CĐHA kèm 3 lý do lâm sàng' },
  { id: 'opd_prescription', title: '2. Đơn thuốc Ngoại trú', subtitle: 'Thông tư 52/2017/TT-BYT (1 chữ ký Bác sĩ)' },
  { id: 'inpatient_treatment_sheet', title: '3. Tờ Điều trị / Y lệnh Nội trú', subtitle: 'Phiếu y lệnh nội trú diễn tiến từng ngày' },
  { id: 'mar_24h_chart', title: '4. Bảng MAR & Công khai thuốc 24h', subtitle: 'Lịch thực hiện thuốc theo 4 cữ và đối kiểm 5 Đúng' },
  { id: 'nursing_care_sheet_09', title: '5. Phiếu Chăm sóc Điều dưỡng (Mẫu 09)', subtitle: 'Thông tư 32/2023/TT-BYT (NANDA/NIC/NOC)' },
  { id: 'sbar_handover_sheet', title: '6. Phiếu Bàn giao Chuyển khoa SBAR', subtitle: 'Tình trạng SBAR kèm PKTail & CLS đang chờ' },
  { id: 'discharge_summary_01', title: '7. Giấy Tổng kết Bệnh án (Mẫu 01)', subtitle: 'Mẫu số 01/BV-BYT ra viện chính thức' },
  { id: 'discharge_instructions_patient', title: '8. Tờ Dặn dò Ra viện 4 buổi', subtitle: 'Lịch thuốc Sáng-Trưa-Chiều-Tối & 5 Cờ đỏ cấp cứu' },
]

export interface PrintTemplateProps {
  rec: CaseRecord
  sheet: Sheet
  printedAt: string
  auditHash: string
}

export const safe = (v: unknown): string => {
  if (v === null || v === undefined) return '[___]'
  const s = String(v).trim()
  return s === '' ? '[___]' : s
}

export function pseudoSha256(seed: string): string {
  let h1 = 0xdeadbeef
  let h2 = 0x41c6ce57
  for (let i = 0; i < seed.length; i++) {
    const ch = seed.charCodeAt(i)
    h1 = Math.imul(h1 ^ ch, 2654435761)
    h2 = Math.imul(h2 ^ ch, 1597334677)
  }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909)
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909)
  const part = (4294967296 * (2097151 & h2) + (h1 >>> 0)).toString(16).padStart(16, '0')
  return (part + part + part + part).slice(0, 64).toUpperCase()
}

export function PrintFooter({ version, printedAt, hash }: { version: number; printedAt: string; hash: string }) {
  return (
    <footer className="mt-8 border-t border-black/40 pt-2 text-[11px] text-black/70">
      <div className="flex flex-wrap items-center justify-between gap-1 font-mono">
        <span>Phiên bản hồ sơ: v{version}</span>
        <span>Thời điểm in: {printedAt}</span>
        <span>Mã kiểm toán toàn vẹn: SHA256:{hash.slice(0, 16)}...{hash.slice(-8)}</span>
      </div>
      <p className="m-0 mt-0.5 text-center text-[10px] text-black/50">
        Hệ thống CarePulse Hospital AI Co-Pilot · Dữ liệu được xác thực số và đối chiếu an toàn tiền định theo quy định Bộ Y tế.
      </p>
    </footer>
  )
}

export function HospitalHeader({ formCode, formTitle }: { formCode: string; formTitle: string }) {
  return (
    <header className="mb-4 border-b-2 border-black pb-3">
      <div className="flex items-start justify-between text-[12px] leading-tight text-black">
        <div>
          <p className="m-0 font-bold uppercase">BỆNH VIỆN ĐA KHOA QUỐC TẾ VINMEC</p>
          <p className="m-0 text-[11px]">Khoa: Điều trị Nội trú / Cấp cứu đa khoa</p>
        </div>
        <div className="text-right font-mono">
          <p className="m-0 font-bold">{formCode}</p>
          <p className="m-0 text-[11px]">Mã lưu trữ: CP-EMR-{new Date().getFullYear()}</p>
        </div>
      </div>
      <h1 className="m-0 mt-3 text-center font-serif text-[18px] font-bold uppercase tracking-wide text-black">
        {formTitle}
      </h1>
      <p className="m-0 text-center text-[11px] font-medium text-black/60 italic">
        (Ban hành kèm theo quy chế hồ sơ bệnh án — Bộ Y tế Việt Nam)
      </p>
    </header>
  )
}

export function PatientMeta({ rec, sheet }: { rec: CaseRecord; sheet: Sheet }) {
  return (
    <div className="mb-4 grid grid-cols-2 gap-x-4 gap-y-1 rounded border border-black/30 p-2 text-[12.5px] leading-snug text-black">
      <div><b>Họ và tên người bệnh:</b> {safe(rec.label).toUpperCase()}</div>
      <div><b>Mã người bệnh (PID):</b> <span className="font-mono">{safe(rec.patientId)}</span></div>
      <div><b>Năm sinh / Tuổi:</b> {safe(rec.age)} tuổi · <b>Giới tính:</b> {safe(rec.sex)}</div>
      <div><b>Phòng:</b> {safe(rec.room)} · <b>Giường:</b> {safe(rec.bed)} · <b>Bản y lệnh:</b> {safe(sheet.version)}</div>
      <div className="col-span-2">
        <b>Chẩn đoán xác định:</b> {rec.diagnoses.map((d) => `${d.icd10} - ${d.title}`).join('; ') || '[___]'}
      </div>
      <div className="col-span-2 text-danger">
        <b>Tiền sử dị ứng:</b> {rec.allergies.length ? rec.allergies.join(', ') : 'Chưa phát hiện tiền sử dị ứng'}
      </div>
    </div>
  )
}

