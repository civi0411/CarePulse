import { ArrowDown, ArrowRight, Stethoscope } from 'lucide-react'
import { Link } from 'react-router-dom'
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
      {/* Background Grid */}
      <Layer d={140} className="absolute inset-[-10%]">
        <div
          className="size-full opacity-60"
          style={{
            backgroundImage: 'radial-gradient(var(--color-line-strong) 1px, transparent 1px)',
            backgroundSize: '28px 28px',
          }}
        />
      </Layer>
      {/* Floating Doc cards */}
      <Layer d={70} className="absolute right-[30%] top-[9%] hidden xl:block">
        <Doc title="Hồ sơ" lines={['67 tuổi, nam, 62 kg', 'Rung nhĩ, warfarin', 'Dị ứng penicillin']} />
      </Layer>
      <Layer d={-30} className="absolute bottom-[12%] right-[34%] hidden xl:block">
        <Doc title="Xét nghiệm" lines={['CRP 118 mg/L', 'eGFR 68.2', 'INR 2.45']} />
      </Layer>
      <Layer d={20} className="absolute right-[5%] top-[18%] hidden lg:block">
        <div className="w-56 rounded-lg border border-line bg-surface p-3 shadow-[0_8px_24px_-12px_rgba(26,29,33,0.25)]">
          <div className="flex items-center justify-between gap-2">
            <p className="text-[13px] font-semibold">Y lệnh nháp CPOE</p>
            <StatusLabel kind="ai" />
          </div>
          <p className="mt-2 text-[13px]">Ceftriaxone 2 g IV, mỗi 24 giờ</p>
        </div>
      </Layer>
      <Layer d={-90} className="absolute bottom-[16%] right-[8%] hidden lg:block">
        <div className="flex gap-1.5">
          <StatusLabel kind="confirmed" label="Bác sĩ: đã xác nhận GATE_4" />
          <StatusLabel kind="pending" label="Điều dưỡng: eMAR 24h" />
        </div>
      </Layer>

      <div className="relative mx-auto w-full max-w-[1180px] px-5">
        <Reveal>
          <h1 className="max-w-[14ch] text-[clamp(2.75rem,8vw,6.5rem)] font-semibold leading-[0.98] tracking-[-0.03em] text-balance">
            Hệ điều hành Lâm sàng Y tế
          </h1>
        </Reveal>
        <Reveal delay={60}>
          <p className="mt-6 max-w-[48ch] text-lg text-ink-2">
            Quy chuẩn hóa toàn diện từ tiếp nhận, chẩn đoán (GATE_3), y lệnh an toàn với phanh DDI (GATE_4) đến điều dưỡng eMAR và tóm tắt ra viện (GATE_5/6).
          </p>
        </Reveal>
        <Reveal delay={120}>
          <div className="mt-8 flex flex-wrap items-center gap-4">
            <Link
              to="/app/worklist"
              className="inline-flex items-center gap-2 rounded-lg border border-ink bg-ink px-6 py-3 text-base font-semibold text-surface hover:bg-ink-2 shadow-xs transition-colors"
            >
              <Stethoscope size={18} aria-hidden />
              <span>Khám phá Bàn làm việc Hospital OS</span>
              <ArrowRight size={18} aria-hidden />
            </Link>
            <a
              href="#quy-trinh"
              className="inline-flex items-center gap-2 rounded-lg border border-line bg-surface px-5 py-3 text-base font-medium text-ink hover:bg-sunken transition-colors"
            >
              <span>Xem sơ đồ luồng hoạt động</span>
              <ArrowDown size={16} aria-hidden />
            </a>
          </div>
        </Reveal>
      </div>
    </section>
  )
}
