// Đồng bộ các khung cùng một ca: phiếu y lệnh có thể hiện ở tab Y lệnh, thẻ trong chat, dải tiến trình duyệt.
// Thao tác ở đâu thì mọi khung cùng ca nhận bản phiếu mới (chỉ trong bộ nhớ trang, không lưu xuống trình duyệt).
import { useCallback, useEffect, useState } from 'react'
import type { RoleKey } from '../lib/roles'
import { ward, type CarePlanState, type CaseRecord, type Sheet } from '../lib/ward'

const bus = new EventTarget()
export const publishSheet = (s: Sheet) => bus.dispatchEvent(new CustomEvent('sheet', { detail: s }))
export function onSheet(fn: (cid: string, s: Sheet) => void) {
  const h = (e: Event) => { const s = (e as CustomEvent<Sheet>).detail; fn(s.caseId, s) }
  bus.addEventListener('sheet', h)
  return () => bus.removeEventListener('sheet', h)
}

export function useCase(cid: string, role: RoleKey) {
  const [rec, setRec] = useState<CaseRecord | null>(null)
  const [sheet, setSheet] = useState<Sheet | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => {
    let alive = true
    setRec(null); setSheet(null); setErr(null)
    Promise.all([ward.record(cid), ward.orders(cid)]).then(([r, s]) => { if (alive) { setRec(r); setSheet(s) } })
      .catch((e) => alive && setErr(e instanceof Error ? e.message : 'Không tải được hồ sơ'))
    const off = onSheet((id, s) => { if (id === cid) setSheet(s) })
    return () => { alive = false; off() }
  }, [cid, role])
  const update = useCallback((s: Sheet) => { setSheet(s); publishSheet(s) }, [])
  const reload = useCallback(() => {
    Promise.all([ward.record(cid), ward.orders(cid)])
      .then(([r, s]) => { setRec(r); update(s) })
      .catch(() => {})
  }, [cid, update])
  return { rec, sheet, err, update, reload }
}

// Trạng thái kế hoạch điều dưỡng, tải lại mỗi khi phiếu y lệnh của ca đổi (khóa/mở kế hoạch theo y lệnh)
export function useCarePlan(cid: string) {
  const [plan, setPlan] = useState<CarePlanState | null>(null)
  const load = useCallback(() => { ward.careplan(cid).then(setPlan).catch(() => {}) }, [cid])
  useEffect(() => {
    setPlan(null)
    load()
    return onSheet((id) => { if (id === cid) load() })
  }, [cid, load])
  return { plan, reload: load }
}
