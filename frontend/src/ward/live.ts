// Đồng bộ thẻ trong chat: một phiếu y lệnh có thể hiện ở nhiều câu trả lời. Thao tác ở thẻ nào thì
// mọi thẻ cùng ca nhận bản phiếu mới (chỉ trong bộ nhớ trang, không lưu xuống trình duyệt).
import { useCallback, useEffect, useState } from 'react'
import { ward, type CaseRecord, type Sheet } from '../lib/ward'

const bus = new EventTarget()
export const publishSheet = (s: Sheet) => bus.dispatchEvent(new CustomEvent('sheet', { detail: s }))

export function useCase(cid: string) {
  const [rec, setRec] = useState<CaseRecord | null>(null)
  const [sheet, setSheet] = useState<Sheet | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => {
    let alive = true
    Promise.all([ward.record(cid), ward.orders(cid)]).then(([r, s]) => { if (alive) { setRec(r); setSheet(s) } })
      .catch((e) => alive && setErr(e instanceof Error ? e.message : 'Không tải được hồ sơ'))
    const on = (e: Event) => { const s = (e as CustomEvent<Sheet>).detail; if (s.caseId === cid) setSheet(s) }
    bus.addEventListener('sheet', on)
    return () => { alive = false; bus.removeEventListener('sheet', on) }
  }, [cid])
  const update = useCallback((s: Sheet) => { setSheet(s); publishSheet(s) }, [])
  const reload = useCallback(() => { ward.orders(cid).then(update).catch(() => {}) }, [cid, update])
  return { rec, sheet, err, update, reload }
}
