import { Play } from 'lucide-react'
import { Layer, Reveal } from '../components/Reveal'

export function DemoCta({ onDemo }: { onDemo: () => void }) {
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
            Thử một ca giả định
          </h2>
        </Reveal>
        <Reveal delay={60}>
          <button
            type="button"
            onClick={onDemo}
            className="mt-8 inline-flex items-center gap-2 rounded-lg border border-ink bg-ink px-5 py-3 text-base font-medium text-surface hover:bg-ink-2"
          >
            <Play size={18} aria-hidden />
            Xem demo
          </button>
        </Reveal>
      </div>
    </section>
  )
}
