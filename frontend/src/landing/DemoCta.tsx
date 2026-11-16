import { ArrowRight, Stethoscope } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Layer, Reveal } from '../components/Reveal'

export function DemoCta() {
  return (
    <section id="demo" data-scene className="relative overflow-clip border-t border-line py-28 md:py-40">
      <Layer d={100} className="absolute inset-[-10%]">
        <div
          className="size-full opacity-50"
          style={{
            backgroundImage: 'radial-gradient(var(--color-line-strong) 1px, transparent 1px)',
            backgroundSize: '28px 28px',
          }}
        />
      </Layer>
      <div className="relative mx-auto max-w-[1180px] px-5">
        <Reveal>
          <h2 className="max-w-[14ch] text-[clamp(2.25rem,6vw,4.5rem)] font-semibold leading-none tracking-[-0.03em] text-balance">
            Trải nghiệm Ca bệnh Thực tế
          </h2>
        </Reveal>
        <Reveal delay={40}>
          <p className="mt-4 max-w-[48ch] text-lg text-ink-2">
            Khám phá quy trình tương tác 7 giai đoạn lâm sàng đầy đủ với 5 ca bệnh nội trú và hệ thống Lưới An toàn Dược.
          </p>
        </Reveal>
        <Reveal delay={60}>
          <Link
            to="/app/worklist"
            className="mt-8 inline-flex items-center gap-2 rounded-lg border border-ink bg-ink px-6 py-3.5 text-base font-semibold text-surface hover:bg-ink-2 shadow-xs transition-colors"
          >
            <Stethoscope size={20} aria-hidden />
            <span>Mở CarePulse Hospital OS</span>
            <ArrowRight size={18} aria-hidden />
          </Link>
        </Reveal>
      </div>
    </section>
  )
}
