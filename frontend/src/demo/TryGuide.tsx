const steps = [
  'Vai bác sĩ: mở một chip nguồn (ví dụ IDSA/ATS) ở dòng Ceftriaxone.',
  'Vai dược sĩ: góp ý dòng Azithromycin về INR rồi gửi. Gửi lại để thấy phiên bản 2 trong lịch sử.',
  'Vai bác sĩ: sửa dòng Azithromycin. Xác nhận của dược sĩ và điều dưỡng trên dòng đó bị đặt lại, nhật ký ghi lại.',
  'Dùng "Xác nhận tất cả với vai này" ở từng vai. Đủ ba xác nhận thì y lệnh chính thức và giai đoạn 2 mở.',
  'Vai điều dưỡng: tích đầu mục, thử gửi "Bù dịch" cho bác sĩ. Sang vai bác sĩ để xem và góp ý.',
]

export function TryGuide() {
  return (
    <section aria-label="Kịch bản thử" className="rounded-lg border border-line bg-surface">
      <h3 className="border-b border-line px-4 py-2.5 text-sm font-semibold">Kịch bản thử</h3>
      <ol className="list-decimal space-y-2 px-4 py-3 pl-8 text-[14px] text-ink-2 marker:text-ink-3">
        {steps.map((s) => (
          <li key={s}>{s}</li>
        ))}
      </ol>
    </section>
  )
}
