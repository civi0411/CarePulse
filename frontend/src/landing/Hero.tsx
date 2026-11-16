import { ArrowDown } from 'lucide-react'
import { Layer, Reveal } from '../components/Reveal'
import { StatusLabel } from '../components/StatusLabel'

function Doc({ title, lines }: { title: string; lines: string[] }) {
  return (
    <div className="w-44 rounded-lg border border-line bg-surface p-3 shadow-[0_8px_24px_-12px_rgba(26,29,33,0.25)]">
      <p className="text-[13px] font-semibold">{title}</p>
      <div className="mt-2 space-y-1.5">
        {lines.map((l) => (
          <p key={l} className="tnum text-[12px] text-ink-3">{l}</p>
        ))}
      </div>
    </div>
  )
}

export function Hero() {
  return (
    <section id="dau" data-scene className="relative flex min-h-[calc(100svh-49px)] items-center overflow-clip">
      {/* Xa nhất: lưới chấm */}
      <Layer d={140} className="absolute inset-[-10%]">
        <div
          className="size-full opacity-60"
          style={{
            backgroundImage: 'radial-gradient(var(--color-line-strong) 1px, transparent 1px)',
            backgroundSize: '28px 28px',
          }}
        />
      </Layer>
      {/* Giữa: tấm dữ liệu trôi */}
      <Layer d={70} className="absolute right-[30%] top-[9%] hidden xl:block">
        <Doc title="Hồ sơ" lines={['67 tuổi, nam, 62 kg', 'Rung nhĩ, warfarin', 'Dị ứng penicillin']} />
      </Layer>
      <Layer d={-30} className="absolute bottom-[12%] right-[34%] hidden xl:block">
        <Doc title="Xét nghiệm" lines={['CRP 86 mg/L', 'eGFR 48', 'INR 2,4']} />
      </Layer>
      <Layer d={20} className="absolute right-[5%] top-[18%] hidden lg:block">
        <div className="w-56 rounded-lg border border-line bg-surface p-3 shadow-[0_8px_24px_-12px_rgba(26,29,33,0.25)]">
          <div className="flex items-center justify-between gap-2">
            <p className="text-[13px] font-semibold">Y lệnh nháp</p>
            <StatusLabel kind="ai" />
          </div>
          <p className="mt-2 text-[13px]">Ceftriaxone 1 g, tiêm tĩnh mạch, mỗi 24 giờ</p>
        </div>
      </Layer>
      <Layer d={-90} className="absolute bottom-[16%] right-[8%] hidden lg:block">
        <div className="flex gap-1.5">
          <StatusLabel kind="confirmed" label="Bác sĩ: đã xác nhận" />
          <StatusLabel kind="pending" label="Điều dưỡng: chờ nhận ca" />
        </div>
      </Layer>

      <div className="relative mx-auto w-full max-w-[1180px] px-5">
        <Reveal>
          <h1 className="max-w-[14ch] text-[clamp(2.75rem,8vw,6.5rem)] font-semibold leading-[0.98] tracking-[-0.03em] text-balance">
            Y lệnh trước, kế hoạch sau
          </h1>
        </Reveal>
        <Reveal delay={60}>
          <p className="mt-6 max-w-[44ch] text-lg text-ink-2">
            AI soạn nháp. Bác sĩ, dược sĩ, điều dưỡng duyệt cùng lúc. Chốt y lệnh rồi mới lập kế hoạch điều dưỡng.
          </p>
        </Reveal>
        <Reveal delay={120}>
          <a href="#quy-trinh" className="mt-8 inline-flex items-center gap-2 text-[15px] font-medium underline underline-offset-4">
            Cuộn xuống xem từng vai
            <ArrowDown size={16} aria-hidden />
          </a>
        </Reveal>
      </div>
    </section>
  )
}
