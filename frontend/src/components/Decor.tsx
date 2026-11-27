// Hình trang trí thuần SVG tối giản. Tất cả aria-hidden: không mang thông tin.

/** Đường nhịp tim: đứng yên khi rảnh, chạy khi trợ lý đang xử lý. */
export function Pulse({ active }: { active: boolean }) {
  return (
    <svg className={`pulse${active ? ' on' : ''}`} viewBox="0 0 600 24" preserveAspectRatio="none" aria-hidden focusable="false">
      <path pathLength={1} d="M0 12h230l8-9 10 19 10-20 9 15 5-5h328" />
    </svg>
  )
}

/** Vịt pixel: linh vật của CarePulse (từ /vit.svg). */
export function Duck({ size = 26 }: { size?: number }) {
  return <img className="pixel" src="/vit.svg" alt="" width={size} height={size} />
}
