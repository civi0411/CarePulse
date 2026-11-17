import { ArrowRight } from 'lucide-react'
import { Layer, Reveal } from '../components/Reveal'

const handoffs: [string, string, string][] = [
  ['Dược sĩ', 'Bác sĩ', 'Góp ý về liều, tương tác, thận, bảo hiểm'],
  ['Điều dưỡng', 'Bác sĩ', 'Góp ý về khả năng thực hiện'],
  ['Bác sĩ', 'Dược sĩ, điều dưỡng', 'Dòng đã sửa kèm lý do. Xác nhận dòng đó đặt lại'],
  ['Ba vai', 'AI', 'Y lệnh chính thức. AI mới đề xuất kế hoạch điều dưỡng'],
  ['Điều dưỡng', 'Bác sĩ', 'Đầu mục cần chỉ định y khoa, gửi thành đề nghị'],
]

export function Handoff() {
  return (
    <section id="phoi-hop" data-scene className="relative overflow-clip border-t border-line py-24 md:py-32">
      <Layer d={110} className="absolute -right-20 bottom-0">
        <div className="size-[380px] rounded-full bg-sunken" />
      </Layer>
      <div className="relative mx-auto max-w-[1180px] px-5">
        <Reveal>
          <h2 className="max-w-[14ch] text-[clamp(2rem,5vw,3.5rem)] font-semibold leading-[1.05] tracking-[-0.02em] text-balance">
            Ai trao gì cho ai
          </h2>
        </Reveal>
        <ul className="mt-10 max-w-[760px] space-y-3">
          {handoffs.map(([from, to, what], i) => (
            <li key={what}>
              <Layer d={i % 2 === 0 ? -24 : 24}>
                <Reveal delay={i * 40}>
                  <div className="grid items-center gap-2 rounded-lg border border-line bg-surface px-4 py-3 sm:grid-cols-[auto_1fr] sm:gap-5">
                    <p className="flex items-center gap-2 whitespace-nowrap font-semibold">
                      {from}
                      <ArrowRight size={16} aria-hidden />
                      {to}
                    </p>
                    <p className="text-ink-2">{what}</p>
                  </div>
                </Reveal>
              </Layer>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}
