import { Check, Send, Square } from 'lucide-react'
import type { ReactNode } from 'react'
import { EvidenceChip } from '../components/EvidenceChip'
import { Layer, Reveal } from '../components/Reveal'
import { StatusLabel } from '../components/StatusLabel'

const card = 'rounded-lg border border-line bg-surface shadow-[0_10px_30px_-14px_rgba(26,29,33,0.3)]'

function Steps({ items }: { items: [string, string][] }) {
  return (
    <ol className="mt-8 space-y-3">
      {items.map(([k, v], i) => (
        <li key={k} className="grid grid-cols-[2rem_1fr] gap-3">
          <span className="tnum flex size-8 items-center justify-center rounded-full border border-ink text-sm font-semibold">
            {i + 1}
          </span>
          <p>
            <span className="font-semibold">{k}</span>{' '}
            <span className="text-ink-2">{v}</span>
          </p>
        </li>
      ))}
    </ol>
  )
}

function Scene({
  id,
  name,
  question,
  steps,
  chips,
  visual,
  flip = false,
}: {
  id: string
  name: string
  question: string
  steps: [string, string][]
  chips: string[]
  visual: ReactNode
  flip?: boolean
}) {
  return (
    <section id={id} data-scene className="relative overflow-clip border-t border-line py-24 md:py-32">
      <Layer d={150} className={`absolute top-8 ${flip ? '-left-10' : '-right-10'}`}>
        <p className="select-none text-[clamp(8rem,22vw,20rem)] font-semibold leading-none tracking-[-0.04em] text-sunken">
          {name}
        </p>
      </Layer>
      <div
        className={`relative mx-auto grid max-w-[1180px] items-center gap-12 px-5 lg:grid-cols-2 ${flip ? 'lg:[&>*:first-child]:order-2' : ''}`}
      >
        <div>
          <Reveal>
            <h2 className="text-[clamp(2.5rem,6vw,4.5rem)] font-semibold leading-none tracking-[-0.03em]">{name}</h2>
          </Reveal>
          <Reveal delay={60}>
            <p className="mt-4 max-w-[34ch] text-xl text-ink-2 text-balance">{question}</p>
          </Reveal>
          <Reveal delay={120}>
            <Steps items={steps} />
          </Reveal>
          <Reveal delay={180}>
            <ul className="mt-6 flex flex-wrap gap-1.5" aria-label="Nguồn minh chứng">
              {chips.map((c) => (
                <li key={c}>
                  <EvidenceChip id={c} />
                </li>
              ))}
            </ul>
          </Reveal>
        </div>
        <div className="relative h-[440px]">{visual}</div>
      </div>
    </section>
  )
}

export function DoctorScene() {
  return (
    <Scene
      id="bac-si"
      name="Bác sĩ"
      question="AI dựa vào đâu để đề xuất dòng này, và tôi kiểm lại ở đâu?"
      steps={[
        ['Đọc', 'lý do, cảnh báo và nguồn của từng dòng y lệnh nháp.'],
        ['Sửa', 'dòng chưa phù hợp. Dòng đó mang nhãn "Bác sĩ đã sửa".'],
        ['Xác nhận', 'rồi chờ dược sĩ và điều dưỡng.'],
      ]}
      chips={['S-IDSA', 'S-UTD-CAP', 'S-OH-DRUG', 'S-BHYT']}
      visual={
        <>
          <Layer d={60} className="absolute left-0 top-0 w-[78%]">
            <div className={`${card} p-4`}>
              <p className="mb-2 text-[13px] font-semibold text-ink-3">Y lệnh nháp</p>
              {['Ceftriaxone 1 g', 'Azithromycin 500 mg', 'Paracetamol 500 mg'].map((t) => (
                <div key={t} className="flex items-center justify-between border-t border-line py-2 first:border-t-0">
                  <span className="text-[15px]">{t}</span>
                  <StatusLabel kind="ai" />
                </div>
              ))}
            </div>
          </Layer>
          <Layer d={-20} className="absolute right-0 top-[44%] w-[84%]">
            <div className={`${card} p-4`}>
              <div className="flex items-start justify-between gap-2">
                <p className="font-semibold">Ceftriaxone 1 g</p>
                <StatusLabel kind="edited" label="Bác sĩ đã sửa" />
              </div>
              <p className="mt-1.5 text-[14px] text-ink-2">Lý do: beta-lactam phù hợp viêm phổi cộng đồng mức trung bình.</p>
              <div className="mt-3 flex flex-wrap gap-1.5">
                <EvidenceChip id="S-IDSA" />
                <EvidenceChip id="S-OH-DRUG" />
              </div>
            </div>
          </Layer>
          <Layer d={-100} className="absolute bottom-0 left-[6%]">
            <div className="flex gap-1.5">
              <StatusLabel kind="confirmed" label="Bác sĩ: đã xác nhận" />
              <StatusLabel kind="pending" label="Điều dưỡng: chờ nhận ca" />
            </div>
          </Layer>
        </>
      }
    />
  )
}

export function NurseScene() {
  const rows: [string, boolean][] = [
    ['Quản lý đường thở, theo dõi hô hấp', true],
    ['Theo dõi nhiệt độ sau hạ sốt', true],
    ['Hướng dẫn ho khạc hiệu quả', false],
  ]
  return (
    <Scene
      id="dieu-duong"
      name="Điều dưỡng"
      question="Y lệnh này làm được không, và kế hoạch của tôi gồm những gì?"
      steps={[
        ['Góp ý', 'y lệnh về khả năng thực hiện: đường truyền, giờ dùng, theo dõi.'],
        ['Chọn', 'đầu mục AI đề xuất sau khi y lệnh chốt, hoặc viết thêm.'],
        ['Gửi bác sĩ', 'đầu mục cần chỉ định y khoa, như truyền dịch.'],
      ]}
      chips={['S-NANDA', 'S-NIC', 'S-NOC', 'S-HB1']}
      visual={
        <>
          <Layer d={60} className="absolute left-0 top-0 w-[82%]">
            <div className={`${card} p-4`}>
              <p className="mb-2 text-[13px] font-semibold text-ink-3">Kế hoạch điều dưỡng</p>
              <ul className="space-y-2">
                {rows.map(([t, on]) => (
                  <li key={t} className="flex items-center gap-2.5 text-[15px]">
                    {on ? (
                      <span className="flex size-5 items-center justify-center rounded border border-ink bg-ink text-surface">
                        <Check size={14} strokeWidth={2.5} aria-label="Đã chọn" />
                      </span>
                    ) : (
                      <span className="flex size-5 items-center justify-center rounded border border-line-strong text-ink-3">
                        <Square size={0} aria-label="Chưa chọn" />
                      </span>
                    )}
                    {t}
                  </li>
                ))}
              </ul>
            </div>
          </Layer>
          <Layer d={-30} className="absolute right-0 top-[46%] w-[80%]">
            <div className={`${card} border-line-strong bg-sunken p-4`}>
              <div className="flex items-start justify-between gap-2">
                <p className="font-semibold">Bù dịch qua đường truyền</p>
                <StatusLabel kind="watch" label="Cần chỉ định y khoa" />
              </div>
              <p className="mt-2 inline-flex items-center gap-1.5 rounded-md border border-line-strong bg-surface px-2.5 py-1 text-[14px] font-medium">
                <Send size={14} aria-hidden />
                Gửi đề nghị tới bác sĩ
              </p>
            </div>
          </Layer>
          <Layer d={-110} className="absolute bottom-0 left-[4%]">
            <div className="flex gap-1.5">
              <StatusLabel kind="ai" label="AI đề xuất" />
              <StatusLabel kind="added" />
            </div>
          </Layer>
        </>
      }
    />
  )
}

export function RoleScenes() {
  return (
    <>
      <DoctorScene />
      <NurseScene />
    </>
  )
}
