import { Bot, ChevronRight, ClipboardCheck, ClipboardList, Eye, FileCheck2, Users } from 'lucide-react'
import type { ComponentType } from 'react'
import { Layer, Reveal } from '../components/Reveal'

type Icon = ComponentType<{ size?: number; strokeWidth?: number; 'aria-hidden'?: boolean }>

function Node({ Icon, who, what, tone }: { Icon: Icon; who: string; what: string; tone: 'ai' | 'human' }) {
  return (
    <div className="flex-1 rounded-lg border border-line bg-surface p-4">
      <span
        className={`inline-flex size-9 items-center justify-center rounded-md ${tone === 'ai' ? 'bg-ai-bg text-ai' : 'bg-ok-bg text-ok'}`}
      >
        <Icon size={18} strokeWidth={1.75} aria-hidden />
      </span>
      <p className="mt-3 text-[13px] text-ink-3">{who}</p>
      <p className="font-semibold leading-snug">{what}</p>
    </div>
  )
}

function Arrow() {
  return <ChevronRight className="hidden shrink-0 self-center text-ink-3 md:block" size={22} aria-hidden />
}

export function FlowScene() {
  return (
    <section id="quy-trinh" data-scene className="relative overflow-clip py-24 md:py-32">
      <Layer d={120} className="absolute -left-24 top-10">
        <div className="size-[420px] rounded-full bg-sunken" />
      </Layer>
      <div className="relative mx-auto max-w-[1180px] px-5">
        <Reveal>
          <h2 className="max-w-[16ch] text-[clamp(2rem,5vw,3.5rem)] font-semibold leading-[1.05] tracking-[-0.02em] text-balance">
            Cả quy trình trong hai hàng
          </h2>
        </Reveal>

        <Layer d={30} className="mt-12">
          <Reveal>
            <p className="mb-3 text-sm font-semibold">1. Chốt y lệnh</p>
            <div className="flex flex-col gap-3 md:flex-row md:items-stretch">
              <Node Icon={Bot} tone="ai" who="AI" what="Soạn y lệnh nháp từ hồ sơ và xét nghiệm" />
              <Arrow />
              <Node Icon={Users} tone="human" who="Bác sĩ, dược sĩ, điều dưỡng" what="Duyệt cùng lúc, sửa, xác nhận" />
              <Arrow />
              <Node Icon={FileCheck2} tone="human" who="Đủ ba xác nhận" what="Y lệnh chính thức" />
            </div>
          </Reveal>
        </Layer>

        <Layer d={-30} className="mt-10">
          <Reveal delay={80}>
            <p className="mb-3 text-sm font-semibold">2. Lập kế hoạch điều dưỡng</p>
            <div className="flex flex-col gap-3 md:flex-row md:items-stretch">
              <Node Icon={ClipboardList} tone="ai" who="AI" what="Đề xuất danh sách đầu mục từ y lệnh chính thức" />
              <Arrow />
              <Node Icon={ClipboardCheck} tone="human" who="Điều dưỡng" what="Tích chọn đầu mục, viết thêm" />
              <Arrow />
              <Node Icon={Eye} tone="human" who="Bác sĩ" what="Xem kế hoạch, góp ý khi cần" />
            </div>
          </Reveal>
        </Layer>
      </div>
    </section>
  )
}
