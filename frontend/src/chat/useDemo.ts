// Mẫu hướng dẫn: app tự thao tác trên đúng giao diện người dùng sẽ dùng (chọn người bệnh, gõ câu hỏi, mở nguồn);
// trợ lý trả lời thật. Tách khỏi App để App chỉ lo bố cục và điều hướng.
import type { AssistantRuntime } from '@assistant-ui/react'
import { useRef, useState } from 'react'
import { DEMOS, type CoachState, type Demo, type TourKey } from './Help'

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))
const reduceMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches
const TOUR_QUESTION = DEMOS[0].question

type Nav = {
  runtime: AssistantRuntime
  running: () => boolean
  reset: () => void
  closeOverlays: () => void
  openGeneral: () => void
  openPicker: () => void
  openCase: (id: string) => void
}

export function useDemo(nav: Nav) {
  const [coach, setCoach] = useState<CoachState | null>(null)
  const [demoPick, setDemoPick] = useState<string | null>(null)
  const run = useRef(0)
  const n = useRef(nav)
  n.current = nav
  const alive = (r: number) => r === run.current

  const stop = () => { run.current++; setCoach(null); setDemoPick(null) }

  // Gõ từng chữ vào ô chat rồi gửi, chờ trợ lý trả lời xong
  const typeAndAsk = async (r: number, q: string) => {
    await sleep(350)
    const composer = n.current.runtime.thread.composer
    if (reduceMotion()) composer.setText(q)
    else {
      for (let i = 1; i <= q.length; i++) {
        if (!alive(r)) return false
        composer.setText(q.slice(0, i))
        await sleep(q.length > 60 ? 18 : 30)
      }
    }
    await sleep(450)
    if (!alive(r)) return false
    composer.send()
    await sleep(250)
    while (n.current.running()) { if (!alive(r)) return false; await sleep(150) }
    return alive(r)
  }

  // Chọn người bệnh trên trang 1: đánh dấu thẻ rồi mở
  const pickCase = async (r: number, id: string) => {
    n.current.openPicker()
    await sleep(400)
    setDemoPick(id)
    document.querySelector(`[data-case="${id}"]`)?.scrollIntoView({ block: 'center', behavior: reduceMotion() ? 'auto' : 'smooth' })
    await sleep(1500)
    if (!alive(r)) return false
    setDemoPick(null)
    n.current.openCase(id)
    return true
  }

  const runDemo = async (d: Demo) => {
    const r = ++run.current
    n.current.closeOverlays()
    setCoach({ mod: d.mod, title: d.title, text: d.caseId ? 'app đang chọn người bệnh…' : 'app đang gõ câu hỏi mẫu vào ô chat…' })
    if (d.caseId) { if (!(await pickCase(r, d.caseId))) return } else n.current.openGeneral()
    await sleep(200)
    n.current.reset()
    setCoach({ mod: d.mod, title: d.title, text: 'app đang gõ câu hỏi mẫu vào ô chat…' })
    if (!(await typeAndAsk(r, d.question))) return
    setCoach({ mod: d.mod, title: d.title, text: d.after, done: true })
  }

  // "Cách dùng": từng bước hoặc cả 3 bước liền
  const runTour = async (keys: TourKey[]) => {
    const r = ++run.current
    const total = keys.length
    n.current.closeOverlays()
    const say = (i: number, title: string, text: string, done = false) => setCoach({ mod: 1, title, text, n: i, total, done })
    for (const [i, k] of keys.entries()) {
      const step = i + 1
      if (k === 'case') {
        say(step, 'Chọn người bệnh', 'ở trang đầu, tìm theo buồng, giường, chẩn đoán rồi bấm vào thẻ người bệnh.')
        if (!(await pickCase(r, 'ca-01'))) return
        say(step, 'Chọn người bệnh', 'hồ sơ bên trái, trợ lý bên phải đã hiểu ngữ cảnh ca. Lịch sử thao tác ở tab "Lịch sử".', step === total)
        await sleep(2600)
      }
      if (k === 'ask' || (k === 'source' && !document.querySelector('.cite-sup'))) {
        n.current.openGeneral()
        await sleep(200)
        n.current.reset()
        say(step, 'Gõ câu hỏi', 'viết bằng lời thường rồi Enter. Không ghi họ tên, mã người bệnh.')
        if (!(await typeAndAsk(r, TOUR_QUESTION))) return
        if (k === 'ask') { say(step, 'Gõ câu hỏi', 'mỗi ý trả lời có số nguồn [1] đi kèm.', step === total); await sleep(1800) }
      }
      if (k === 'source') {
        say(step, 'Mở nguồn', 'bấm số [1] để mở đúng mục trong tài liệu gốc, kèm link, giấy phép, ngày kiểm tra.')
        await sleep(1000)
        if (!alive(r)) return
        document.querySelector<HTMLButtonElement>('.cite-sup')?.click()
        if (step < total) { await sleep(2600); if (!alive(r)) return; n.current.closeOverlays() }
        else say(step, 'Mở nguồn', 'tài liệu mở đúng mục, có mã, phiên bản, trang. Đóng ngăn để hỏi tiếp.', true)
      }
      if (!alive(r)) return
    }
  }

  return { coach, demoPick, stop, runDemo, runTour }
}
