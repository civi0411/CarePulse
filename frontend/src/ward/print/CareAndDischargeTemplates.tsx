import { QrCode } from 'lucide-react'
import { HospitalHeader, PatientMeta, PrintFooter, type PrintTemplateProps, safe } from './PrintShared'

export function NursingCareSheet09Template({ rec, sheet, printedAt, auditHash }: PrintTemplateProps) {
  return (
    <div>
      <HospitalHeader formCode="MẪU 09/BV-01 / TT 32" formTitle="PHIẾU THEO DÕI VÀ CHĂM SÓC ĐIỀU DƯỠNG" />
      <PatientMeta rec={rec} sheet={sheet} />
      <table className="w-full border-collapse border border-black text-[12px]">
        <thead>
          <tr className="bg-neutral-100">
            <th className="border border-black p-1.5 w-24">Ngày/Giờ</th>
            <th className="border border-black p-1.5 text-left">Theo dõi diễn biến (Triệu chứng, Dấu hiệu sinh tồn)</th>
            <th className="border border-black p-1.5 text-left">Can thiệp chăm sóc (NIC / NANDA-I)</th>
            <th className="border border-black p-1.5 text-center w-24">Ký tên</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td className="border border-black p-2 align-top text-center font-mono">
              {new Date().toLocaleDateString('vi-VN')}
              <br />
              07:30
            </td>
            <td className="border border-black p-2 align-top text-[11.5px]">
              - Người bệnh tỉnh, tiếp xúc tốt.
              <br />
              - Không sốt, thở êm, SpO2 96% khí trời.
              <br />
              - Da niêm hồng, không phù.
              <br />
              - Điểm Braden: {safe(rec.nursing.braden)} điểm (Nguy cơ loét thấp).
            </td>
            <td className="border border-black p-2 align-top text-[11.5px]">
              - Hướng dẫn tư thế Semi-Fowler thông khí tối ưu.
              <br />
              - Thực hiện thuốc buổi sáng theo MAR (đối chiếu 5 Đúng).
              <br />
              - Dặn dò người bệnh gọi chuông hỗ trợ khi ra khỏi giường (IPSG 6).
              <br />
              - Ghi nhận lượng nước tiểu: [___] ml.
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
  return (
    <div>
      <HospitalHeader formCode="SBAR PROTOCOL" formTitle="PHIẾU BÀN GIAO CHUYỂN KHOA (SBAR)" />
      <PatientMeta rec={rec} sheet={sheet} />
      <div className="grid gap-3 text-[12.5px] leading-relaxed">
        <div className="rounded border border-black/30 p-2.5">
          <b className="text-black uppercase">S — Situation (Tình trạng hiện tại):</b>
          <p className="m-0 mt-0.5">
            Bệnh nhân {safe(rec.label)}, {safe(rec.age)} tuổi, chẩn đoán chính {safe(rec.diagnoses[0]?.title)}. Bàn giao từ Khoa Cấp cứu chuyển Khoa Điều trị Nội trú.
          </p>
        </div>
        <div className="rounded border border-black/30 p-2.5">
          <b className="text-black uppercase">B — Background (Bệnh sử & Yếu tố nền):</b>
          <p className="m-0 mt-0.5">
            {safe(rec.history || rec.chiefComplaint)}. Bệnh nền: {rec.homeMeds.join(', ') || 'Không ghi nhận'}. Dị ứng: {rec.allergies.join(', ') || 'Không'}.
          </p>
        </div>
        <div className="rounded border border-black/30 p-2.5">
          <b className="text-black uppercase">A — Assessment (Đánh giá & Dược động học PKTail):</b>
          <p className="m-0 mt-0.5">
            Sinh hiệu ổn định: HA {safe(rec.vitals.find((v) => v.key === 'sbp')?.value)}/{safe(rec.vitals.find((v) => v.key === 'dbp')?.value)} mmHg, Mạch {safe(rec.vitals.find((v) => v.key === 'hr')?.value)} l/p, SpO2 {safe(rec.vitals.find((v) => v.key === 'spo2')?.value)}%.
            <br />
            Theo dõi đuôi thuốc kháng đông / PKTail: {safe(rec.clinicalBrief?.pk_tail_watch?.drug || 'Không có thuốc cần theo dõi đáy')}.
          </p>
        </div>
        <div className="rounded border border-black/30 p-2.5">
          <b className="text-black uppercase">R — Recommendation (Đề xuất & Cận lâm sàng chờ):</b>
          <p className="m-0 mt-0.5">
            1. Tiếp tục duy trì phác đồ y lệnh bản {sheet.version}.
            <br />
            2. Cận lâm sàng đang chờ kết quả: [___] (Cấy đờm, Cấy máu 48h).
            <br />
            3. Báo ngay bác sĩ trực nếu SpO2 &lt; 92% hoặc huyết áp tụt &lt; 90 mmHg.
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
  return (
    <div>
      <HospitalHeader formCode="MẪU 01/BV-BYT" formTitle="GIẤY TỔNG KẾT BỆNH ÁN XUẤT VIỆN" />
      <PatientMeta rec={rec} sheet={sheet} />
      <div className="grid gap-2.5 text-[12.5px] leading-relaxed">
        <div>
          <b>1. Quá trình bệnh lý và diễn biến lâm sàng:</b>
          <p className="m-0 mt-0.5">
            Bệnh nhân nhập viện ngày [___] vì {safe(rec.chiefComplaint)}. Được chẩn đoán và điều trị theo phác đồ {safe(sheet.pathway?.title || 'nội khoa chuẩn')}. Lâm sàng tiến triển tốt, hết sốt, sinh hiệu ổn định.
          </p>
        </div>
        <div>
          <b>2. Tóm tắt kết quả xét nghiệm cận lâm sàng có giá trị:</b>
          <p className="m-0 mt-0.5">
            {rec.labs.map((l) => `${l.name}: ${l.value} ${l.unit}`).join('; ') || '[___]'}
          </p>
        </div>
        <div>
          <b>3. Phương pháp điều trị đã áp dụng:</b>
          <p className="m-0 mt-0.5">
            Điều trị nội khoa bằng thuốc kháng sinh/kháng viêm, kiểm soát huyết áp, hỗ trợ hô hấp và phục hồi chức năng sớm.
          </p>
        </div>
        <div>
          <b>4. Tình trạng người bệnh ra viện:</b>
          <p className="m-0 mt-0.5">
            Tỉnh táo, tiếp xúc tốt, hết khó thở, vết mổ/vùng tổn thương khô sạch. Đạt tiêu chuẩn xuất viện.
          </p>
        </div>
        <div>
          <b>5. Hướng điều trị và dặn dò tiếp theo:</b>
          <p className="m-0 mt-0.5">
            Dùng đơn thuốc ngoại trú theo hướng dẫn. Tái khám sau 07 ngày hoặc khi có dấu hiệu bất thường.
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
          <p className="mt-12 font-bold">{safe(sheet.lines[0]?.confirm?.doctor_order || 'Bác sĩ điều trị')}</p>
        </div>
      </div>
      <PrintFooter version={sheet.version} printedAt={printedAt} hash={auditHash} />
    </div>
  )
}

export function DischargeInstructionsTemplate({ rec, sheet, printedAt, auditHash }: PrintTemplateProps) {
  const drugOrders = sheet.lines.filter((l) => !l.removed && l.kind === 'drug')
  return (
    <div>
      <HospitalHeader formCode="HƯỚNG DẪN BỆNH NHÂN" formTitle="BẢN HƯỚNG DẪN DÙNG THUỐC & DẶN DÒ RA VIỆN" />
      <PatientMeta rec={rec} sheet={sheet} />
      <h3 className="m-0 mb-2 font-bold text-[14px] text-ink uppercase">Lịch Uống Thuốc Tại Nhà (4 Khung Giờ):</h3>
      <div className="grid grid-cols-2 gap-2 text-[12px]">
        <div className="rounded border-2 border-amber-500 bg-amber-50/40 p-2">
          <b className="text-amber-800 text-[13px]">🌅 1. BUỔI SÁNG (Sau khi ăn):</b>
          <ul className="m-0 mt-1 pl-4">
            {drugOrders.slice(0, 2).map((d) => (
              <li key={d.id}><b>{d.drug}</b>: [___] viên</li>
            ))}
            <li>Uống kèm nhiều nước ấm.</li>
          </ul>
        </div>
        <div className="rounded border-2 border-sky-500 bg-sky-50/40 p-2">
          <b className="text-sky-800 text-[13px]">☀️ 2. BUỔI TRƯA (Sau khi ăn):</b>
          <ul className="m-0 mt-1 pl-4">
            <li>Theo đúng chỉ định đơn thuốc: [___]</li>
            <li>Nghỉ ngơi tại chỗ 30 phút.</li>
          </ul>
        </div>
        <div className="rounded border-2 border-orange-500 bg-orange-50/40 p-2">
          <b className="text-orange-800 text-[13px]">🌇 3. BUỔI CHIỀU (17:00 - 18:00):</b>
          <ul className="m-0 mt-1 pl-4">
            <li>{drugOrders[0] ? `${drugOrders[0].drug}: [___] viên` : '[___]'}</li>
            <li>Đo lại huyết áp / đường huyết tại nhà.</li>
          </ul>
        </div>
        <div className="rounded border-2 border-indigo-500 bg-indigo-50/40 p-2">
          <b className="text-indigo-800 text-[13px]">🌙 4. BUỔI TỐI (Trước khi đi ngủ):</b>
          <ul className="m-0 mt-1 pl-4">
            <li>Uống thuốc hạ áp/mỡ máu (nếu có chỉ định): [___]</li>
            <li>Không uống nhiều nước trước khi ngủ 1 giờ.</li>
          </ul>
        </div>
      </div>

      <div className="mt-4 rounded-xl border-2 border-danger bg-danger/5 p-3 text-[12px] text-danger">
        <b className="text-[13px] uppercase flex items-center gap-1 font-bold">
          🚨 5 DẤU HIỆU CẢNH BÁO NGUY HIỂM — CẦN ĐẾN CẤP CỨU NGAY LẬP TỨC:
        </b>
        <ol className="m-0 mt-1.5 pl-5 font-semibold leading-relaxed">
          <li>1. Khó thở tăng dần, thở hụt hơi, SpO2 &lt; 92% hoặc môi đầu chi tím tái.</li>
          <li>2. Đau tức ngực dữ dội đè nghẹt sau xương ức hoặc đau lan lên cằm, vai trái.</li>
          <li>3. Đột ngột yếu liệt tay chân, méo miệng, nói ngọng hoặc lú lẫn mất định hướng.</li>
          <li>4. Sốt cao rét run &gt; 39°C không hạ sau khi uống thuốc hạ sốt hoặc nôn ói liên tục.</li>
          <li>5. Xuất huyết: Đi ngoài phân đen hôi tanh, nôn ra máu hoặc chảy máu chân răng không cầm.</li>
        </ol>
      </div>

      <div className="mt-4 flex items-center justify-between rounded border border-black/30 p-3 text-[12px]">
        <div>
          <p className="m-0 font-bold">TỔNG ĐÀI CẤP CỨU & TƯ VẤN 24/7:</p>
          <p className="m-0 text-[14px] font-bold text-danger">HOTLINE: 1900 232389 / (028) 3622 1166</p>
          <p className="m-0 mt-1 text-[11px] text-black/60">Quét mã QR bên cạnh để xem đơn thuốc điện tử và hồ sơ dặn dò trực tuyến.</p>
        </div>
        <div className="flex flex-col items-center">
          <QrCode className="size-16 text-black" />
          <span className="font-mono text-[9px] mt-0.5">CP-QR-DISCHARGE</span>
        </div>
      </div>
      <PrintFooter version={sheet.version} printedAt={printedAt} hash={auditHash} />
    </div>
  )
}

