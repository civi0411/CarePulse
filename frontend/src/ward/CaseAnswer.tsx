// Thẻ chức năng trong chat khi đang làm việc trên một hồ sơ: tóm tắt · phiếu y lệnh · soát thuốc · kế hoạch · phiếu chăm sóc.
// Trong trang hồ sơ (khung chat nhỏ), thẻ y lệnh / kế hoạch / phiếu / tóm tắt chỉ hiện ý chính và mở đúng tab bên trái,
// nơi thao tác đầy đủ. Kết quả soát thuốc hiện ngay trong chat. Ngoài trang hồ sơ thì hiện đầy đủ như trước.
import { ArrowUpLeft, Check, FileText } from 'lucide-react'
import { createContext, lazy, Suspense, useContext } from 'react'
import { Button } from '../components/ui/button'
import type { CaseAnswer as CaseAnswerT } from '../lib/api'
import type { RoleKey } from '../lib/roles'
import { FindingRow, ErrorNote } from './bits'
import type { WorkTab } from './tabs'
import { useCase } from './live'
import { NoteSheet } from './NoteSheet'
import { Overview } from './Overview'

const Orders = lazy(() => import('./Orders').then((m) => ({ default: m.Orders })))
const NursingPlan = lazy(() => import('./NursingPlan').then((m) => ({ default: m.NursingPlan })))

export const RoleCtx = createContext<RoleKey>('nurse')
// Trang hồ sơ cung cấp openTab: thẻ trong chat mở tab tương ứng thay vì vẽ lại cả phiếu trong khung chat hẹp
export const WorkspaceCtx = createContext<{ openTab?: (t: WorkTab) => void }>({})

const VIEW_TAB: Partial<Record<CaseAnswerT['view'], { tab: WorkTab; label: string }>> = {
  orders: { tab: 'orders', label: 'Mở phiếu y lệnh' }, plan: { tab: 'plan', label: 'Mở kế hoạch điều dưỡng' },
  note: { tab: 'note', label: 'Mở phiếu chăm sóc' }, summary: { tab: 'overview', label: 'Xem hồ sơ' },
}
const modOf = (v: CaseAnswerT['view']) => (v === 'summary' ? 1 : v === 'plan' || v === 'note' ? 2 : 3)

function Live({ cid, children }: { cid: string; children: (x: ReturnType<typeof useCase> & { rec: NonNullable<ReturnType<typeof useCase>['rec']>; sheet: NonNullable<ReturnType<typeof useCase>['sheet']> }) => React.ReactNode }) {
  const live = useCase(cid)
  if (live.err) return <ErrorNote msg={live.err} onClose={() => {}} />
  if (!live.rec || !live.sheet) return <p className="note m-0">Đang tải hồ sơ ca…</p>
  return <Suspense fallback={<p className="note m-0">Đang tải…</p>}>{children({ ...live, rec: live.rec, sheet: live.sheet })}</Suspense>
}

export function CaseAnswer({ a, onAsk, onToast }: { a: CaseAnswerT; onAsk: (q: string) => void; onToast: (m: string) => void }) {
  const role = useContext(RoleCtx)
  const { openTab } = useContext(WorkspaceCtx)
  const c = a.case
  const mod = modOf(a.view)
  const jump = openTab ? VIEW_TAB[a.view] : undefined
  return (
    <div className="answer" data-mod={mod}>
      <div className="mod"><b>{mod}</b>{(a as { moduleName?: string }).moduleName}</div>
      {!openTab && <p className="m-0 mb-1 text-[13px] text-muted"><FileText className="mr-1 inline size-3.5" aria-hidden />Ngữ cảnh: {c.label} · {c.room} {c.bed} · {c.sex}, {c.age} tuổi · N{c.treatmentDay}</p>}
      <p className="m-0 mb-2 font-medium">{a.headline}</p>

      {jump && (
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" onClick={() => openTab!(jump.tab)}><ArrowUpLeft />{jump.label}</Button>
          <span className="text-[12.5px] text-muted">Mở để xem và thao tác đầy đủ.</span>
        </div>
      )}

      {!openTab && a.view === 'summary' && <Live cid={a.caseId}>{({ rec }) => <Overview rec={rec} />}</Live>}
      {!openTab && a.view === 'orders' && <Live cid={a.caseId}>{({ rec, sheet, update }) => <Orders cid={a.caseId} role={role} sheet={sheet} rec={rec} onSheet={update} onToast={onToast} />}</Live>}
      {!openTab && a.view === 'plan' && <Live cid={a.caseId}>{({ sheet, reload }) => <NursingPlan cid={a.caseId} role={role} version={sheet.version} onToast={onToast} onChanged={reload} />}</Live>}
      {!openTab && a.view === 'note' && a.note && <NoteSheet note={a.note} onToast={onToast} />}
      {a.view === 'safety' && (
        <div className="grid gap-2">
          {a.findings?.length ? (
            <ul className="m-0 grid list-none gap-1.5 p-0">
              {a.findings.map((f, i) => (
                <li key={i}><p className="m-0 mb-0.5 text-[12.5px] text-muted"><span className="code">{f.lineId}</span> {f.order}</p>
                  <ul className="m-0 list-none p-0"><FindingRow f={f} all={a.sources ?? {}} /></ul></li>
              ))}
            </ul>
          ) : <p className="m-0 flex items-center gap-1.5 text-ok"><Check className="size-4" aria-hidden />Không phát hiện vấn đề theo các bảng luật hiện có.</p>}
          {!!a.homeMedsOutside?.length && <p className="m-0 rounded-lg bg-paper px-3 py-2 text-[13.5px]"><b>Thuốc đang dùng chưa có trong phiếu:</b> {a.homeMedsOutside.join('; ')}. Bác sĩ quyết định tiếp tục hay tạm ngưng.</p>}
          <p className="note m-0">Soát bằng luật cố định từ bảng tương tác, chỉnh liều theo eGFR{a.egfr != null ? ` (eGFR ${a.egfr})` : ''}, phả hệ dị ứng, thuốc nguy cơ cao, thuốc dễ nhầm. Không dùng mô hình ngôn ngữ để quyết định.</p>
          <div className="chips">
            {openTab
              ? <button type="button" className="chip" data-mod={3} onClick={() => openTab('orders')}>Mở phiếu y lệnh để sửa, xác nhận</button>
              : <button type="button" className="chip" data-mod={3} onClick={() => onAsk('Mở phiếu y lệnh')}>Mở phiếu y lệnh để sửa, xác nhận</button>}
          </div>
        </div>
      )}
    </div>
  )
}
