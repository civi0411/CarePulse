// Thẻ chức năng trong chat khi đang làm việc trên một hồ sơ: tóm tắt · phiếu y lệnh · soát thuốc · kế hoạch · phiếu chăm sóc · chẩn đoán.
// Trong trang hồ sơ (khung chat nhỏ), thẻ y lệnh / kế hoạch / phiếu / tóm tắt / chẩn đoán chỉ hiện ý chính và mở đúng tab bên trái,
// nơi thao tác đầy đủ. Kết quả soát thuốc và chẩn đoán hiện ngay trong chat. Ngoài trang hồ sơ thì hiện đầy đủ như trước.
import { ArrowUpLeft, Check, FileText, FlaskConical, Stethoscope } from 'lucide-react'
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
  orders: { tab: 'orders', label: 'Mở phiếu y lệnh' },
  plan: { tab: 'nursing', label: 'Mở kế hoạch điều dưỡng' },
  note: { tab: 'nursing', label: 'Mở phiếu chăm sóc (Mẫu 09)' },
  summary: { tab: 'overview', label: 'Xem hồ sơ' },
  diagnosis: { tab: 'overview', label: 'Xem hồ sơ & Chẩn đoán' },
  paraclinical: { tab: 'overview', label: 'Xem hồ sơ & Cận lâm sàng' },
}
const modOf = (v: CaseAnswerT['view']) => (v === 'summary' || v === 'diagnosis' || v === 'paraclinical' ? 1 : v === 'plan' || v === 'note' ? 2 : 3)

function Live({ cid, children }: { cid: string; children: (x: ReturnType<typeof useCase> & { rec: NonNullable<ReturnType<typeof useCase>['rec']>; sheet: NonNullable<ReturnType<typeof useCase>['sheet']> }) => React.ReactNode }) {
  const live = useCase(cid, useContext(RoleCtx))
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
      {a.view === 'diagnosis' && (
        <div className="grid gap-2 text-[13.5px]">
          {a.disposition && (
            <div className="rounded-lg border border-border bg-paper p-2.5">
              <div className="flex items-center gap-2 font-medium text-primary">
                <Stethoscope className="size-4" />
                <span>Phân tầng: {a.disposition.recommendation} ({a.disposition.severity_tier})</span>
              </div>
              <p className="m-0 mt-1 text-[12.5px] text-muted">{a.disposition.primary_justification}</p>
            </div>
          )}
          {a.primary_diagnosis && (
            <div className="rounded-lg border border-border p-2.5">
              <span className="font-semibold text-primary">Chẩn đoán chính: </span>
              <b>{a.primary_diagnosis.icd10}</b> - {a.primary_diagnosis.name_vi}
              {a.primary_diagnosis.probability != null && (
                <span className="ml-1 text-[12px] text-muted">({Math.round(a.primary_diagnosis.probability * 100)}% khớp)</span>
              )}
            </div>
          )}
          {!!a.differential_diagnoses?.length && (
            <div className="rounded-lg border border-border p-2.5">
              <span className="font-semibold text-muted">Chẩn đoán phân biệt (DDx):</span>
              <ul className="m-0 mt-1 list-disc pl-4 text-[12.5px]">
                {a.differential_diagnoses.map((dd, idx) => (
                  <li key={idx}>
                    <b>{dd.icd10}</b>: {dd.condition_name_vi || dd.icd10}
                    {(dd.matching_score ?? dd.score) != null && (
                      <span className="ml-1 text-muted">({Math.round(((dd.matching_score ?? dd.score) || 0) * 100)}%)</span>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {!!a.prerequisite_orders?.workup_orders?.length && (
            <div className="rounded-lg border border-border p-2.5">
              <span className="font-semibold text-accent">Chỉ định cận lâm sàng tiên quyết:</span>
              <ul className="m-0 mt-1 list-disc pl-4 text-[12.5px]">
                {a.prerequisite_orders.workup_orders.map((wo, idx) => (
                  <li key={idx}>
                    <span className="font-medium">{wo.name}</span>
                    <span className="ml-1 rounded bg-muted/20 px-1 py-0.5 text-[11px] font-semibold">{wo.priority}</span>
                    {wo.pre_medication_mandatory && (
                      <span className="ml-1 text-alert text-[11px] font-medium">(Bắt buộc trước kháng sinh)</span>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {!!a.prerequisite_orders?.treatment_orders?.length && (
            <div className="rounded-lg border border-border p-2.5">
              <span className="font-semibold text-primary">Phác đồ kinh nghiệm ban đầu:</span>
              <ul className="m-0 mt-1 list-disc pl-4 text-[12.5px]">
                {a.prerequisite_orders.treatment_orders.map((to, idx) => (
                  <li key={idx}>
                    <b>{to.drug_generic}</b>: {to.dose || ''} {to.route || ''} {to.frequency || ''}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <div className="chips">
            {openTab
              ? <button type="button" className="chip" data-mod={3} onClick={() => openTab('orders')}>Mở phiếu y lệnh để kê đơn</button>
              : <button type="button" className="chip" data-mod={3} onClick={() => onAsk('Mở phiếu y lệnh')}>Mở phiếu y lệnh để kê đơn</button>}
          </div>
        </div>
      )}
      {a.view === 'paraclinical' && (
        <div className="grid gap-2 text-[13.5px]">
          {/* Nhóm 3: Vi sinh & Kháng sinh đồ (AST) */}
          {!!a.microbiology_ast?.length && (
            <div className="rounded-lg border border-border bg-paper p-2.5">
              <div className="flex items-center gap-1.5 font-semibold text-primary mb-1.5">
                <FlaskConical className="size-4" />
                <span>Khoa Vi sinh & Kháng sinh đồ (CLSI M100):</span>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-[12px]">
                  <thead>
                    <tr className="border-b border-border/50 text-muted">
                      <th className="pb-1 font-medium">Bệnh phẩm / Vi khuẩn</th>
                      <th className="pb-1 font-medium">Kháng sinh</th>
                      <th className="pb-1 font-medium">MIC</th>
                      <th className="pb-1 font-medium text-right">Độ nhạy</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/30">
                    {a.microbiology_ast.map((ast, idx) => (
                      <tr key={idx} className="hover:bg-muted/10">
                        <td className="py-1">
                          <span className="font-semibold">{ast.organism_name}</span>
                          <span className="text-muted block text-[11px]">{ast.specimen} {ast.colony_count ? `(${ast.colony_count})` : ''}</span>
                        </td>
                        <td className="py-1 font-medium">{ast.antibiotic_name}</td>
                        <td className="py-1 text-muted">{ast.mic_value != null ? `${ast.mic_value} ${ast.mic_unit || 'mg/L'}` : '—'}</td>
                        <td className="py-1 text-right">
                          <span className={`inline-block px-1.5 py-0.5 rounded text-[11px] font-bold ${
                            ast.interpretation === 'S'
                              ? 'bg-ok/20 text-ok'
                              : ast.interpretation === 'R'
                              ? 'bg-alert/20 text-alert'
                              : 'bg-warning/20 text-warning'
                          }`}>
                            {ast.interpretation === 'S' ? 'S (Nhạy)' : ast.interpretation === 'R' ? 'R (Kháng)' : 'I (Trung gian)'}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Nhóm 2: Nước tiểu & Thận (Urinalysis) */}
          {!!a.urinalysis_labs && Object.keys(a.urinalysis_labs).length > 0 && (
            <div className="rounded-lg border border-border p-2.5">
              <span className="font-semibold text-accent">Xét nghiệm Nước tiểu & Thận (Urinalysis):</span>
              <div className="mt-1 flex flex-wrap gap-1.5 text-[12px]">
                {Object.entries(a.urinalysis_labs).map(([key, val]) => {
                  const label = typeof val === 'object' && val?.name ? val.name : key;
                  const displayVal = typeof val === 'object' ? (val?.text_value || `${val?.value ?? ''} ${val?.unit || ''}`.trim()) : String(val);
                  const isCrit = typeof val === 'object' && val?.flag === 'critical';
                  const isHigh = typeof val === 'object' && val?.flag === 'high';
                  return (
                    <span key={key} className={`rounded px-2 py-0.5 border ${
                      isCrit ? 'bg-alert/15 border-alert/30 text-alert font-semibold' :
                      isHigh ? 'bg-warning/15 border-warning/30 text-warning font-medium' :
                      'bg-muted/15 border-border text-foreground'
                    }`}>
                      <b>{label}:</b> {displayVal}
                    </span>
                  );
                })}
              </div>
            </div>
          )}

          {/* Nhóm 1: Xét nghiệm Máu & Sinh hóa nổi bật */}
          {!!a.blood_labs && Object.keys(a.blood_labs).length > 0 && (
            <div className="rounded-lg border border-border p-2.5">
              <span className="font-semibold text-primary">Xét nghiệm Máu & Sinh hóa nổi bật:</span>
              <div className="mt-1 flex flex-wrap gap-1.5 text-[12px]">
                {Object.entries(a.blood_labs).slice(0, 8).map(([key, val]) => {
                  const label = typeof val === 'object' && val?.name ? val.name : key;
                  const displayVal = typeof val === 'object' ? (val?.text_value || `${val?.value ?? ''} ${val?.unit || ''}`.trim()) : String(val);
                  const isCrit = typeof val === 'object' && val?.flag === 'critical';
                  const isHigh = typeof val === 'object' && val?.flag === 'high';
                  return (
                    <span key={key} className={`rounded px-2 py-0.5 border ${
                      isCrit ? 'bg-alert/15 border-alert/30 text-alert font-semibold' :
                      isHigh ? 'bg-warning/15 border-warning/30 text-warning font-medium' :
                      'bg-muted/15 border-border text-foreground'
                    }`}>
                      <b>{label}:</b> {displayVal}
                    </span>
                  );
                })}
              </div>
            </div>
          )}

          {/* Bác sĩ ra Chỉ định (CPOE Service Requests) */}
          {!!a.service_requests?.length && (
            <div className="rounded-lg border border-border p-2.5">
              <span className="font-semibold text-muted">Phiếu Chỉ định Bác sĩ (Service Requests / CPOE):</span>
              <ul className="m-0 mt-1 list-none p-0 divide-y divide-border/30 text-[12px]">
                {a.service_requests.map((sr, idx) => (
                  <li key={idx} className="py-1 flex items-start justify-between gap-2">
                    <div>
                      <span className="font-medium text-foreground">{sr.service_name}</span>
                      {sr.clinical_indication && (
                        <p className="m-0 text-[11px] text-muted">{sr.clinical_indication}</p>
                      )}
                    </div>
                    <span className={`px-1.5 py-0.5 rounded text-[10.5px] font-bold ${
                      sr.priority === 'STAT' ? 'bg-alert/20 text-alert' : 'bg-muted/20 text-muted'
                    }`}>
                      {sr.priority}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="chips">
            {openTab
              ? <button type="button" className="chip" data-mod={1} onClick={() => openTab('overview')}>Xem chi tiết toàn bộ hồ sơ</button>
              : <button type="button" className="chip" data-mod={1} onClick={() => onAsk('Tóm tắt ca này')}>Xem chi tiết toàn bộ hồ sơ</button>}
          </div>
        </div>
      )}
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
