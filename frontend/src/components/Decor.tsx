// Hình trang trí thuần SVG (port từ gp1, không tải tài nguyên ngoài). Tất cả aria-hidden: không mang thông tin.

/** Dấu cộng y tế khổng lồ, đặt lệch để bị cắt mép: hình chủ đạo của màn chào. */
export function GiantCross({ className }: { className?: string }) {
  const d = 'M160 52h80a20 20 0 0 1 20 20v68h68a20 20 0 0 1 20 20v80a20 20 0 0 1-20 20h-68v68a20 20 0 0 1-20 20h-80a20 20 0 0 1-20-20v-68H72a20 20 0 0 1-20-20v-80a20 20 0 0 1 20-20h68V72a20 20 0 0 1 20-20Z'
  return (
    <svg className={className} viewBox="0 0 400 400" aria-hidden focusable="false">
      <defs>
        <linearGradient id="gc-fill" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="var(--mint)" />
          <stop offset=".55" stopColor="var(--sky)" />
          <stop offset="1" stopColor="var(--violet)" />
        </linearGradient>
        <pattern id="gc-dots" width="10" height="10" patternUnits="userSpaceOnUse">
          <circle cx="2" cy="2" r="1.3" fill="#fff" fillOpacity=".38" />
        </pattern>
      </defs>
      <g className="gc-rings" fill="none" stroke="var(--line-2)">
        <circle cx="200" cy="200" r="196" strokeDasharray="2 9" strokeLinecap="round" strokeWidth="2" />
        <circle cx="200" cy="200" r="168" />
      </g>
      <path className="gc-shape" fill="url(#gc-fill)" d={d} />
      <path fill="url(#gc-dots)" d={d} />
    </svg>
  )
}

/** Đường nhịp tim: đứng yên khi rảnh, chạy khi trợ lý đang xử lý. */
export function Pulse({ active }: { active: boolean }) {
  return (
    <svg className={`pulse${active ? ' on' : ''}`} viewBox="0 0 600 24" preserveAspectRatio="none" aria-hidden focusable="false">
      <path pathLength={1} d="M0 12h230l8-9 10 19 10-20 9 15 5-5h328" />
    </svg>
  )
}

export function Sparkle({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" aria-hidden focusable="false">
      <path d="M12 2c.6 4.8 2.9 7.3 8 8-5.1.7-7.4 3.2-8 8-.6-4.8-2.9-7.3-8-8 5.1-.7 7.4-3.2 8-8Z" fill="currentColor" />
    </svg>
  )
}

/** Vịt pixel: linh vật của trợ lý (ảnh gp1). */
export function Duck({ size = 26 }: { size?: number }) {
  return <img className="pixel" src="/vit.svg" alt="" width={size} height={size} />
}
