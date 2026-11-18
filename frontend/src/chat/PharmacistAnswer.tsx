// Câu trả lời của trợ lý dược sĩ (core/pharmacist): kết quả tra bảng (luật cố định), câu trả lời có trích nguồn,
// nguồn kèm câu căn cứ. Chép từ Vinmec_AI_assistant/FE/src/demo/LiveAnswer.tsx, đổi sang màu và lớp CSS của CarePulse.
import { ExternalLink } from 'lucide-react'
import { Fragment, type ReactNode } from 'react'
import type { Interaction, PharmPassage, PharmReply, PharmSource } from '../lib/pharmacist'
import { cn } from '../lib/utils'

type Kind = 'danger' | 'warn' | 'info' | 'ok'
const KIND: Record<Kind, string> = {
  danger: 'bg-danger-soft text-danger', warn: 'bg-warn-soft text-warn', info: 'bg-soft text-muted', ok: 'bg-ok-soft text-ok',
}
const LEVEL: Record<Interaction['level'], Kind> = { Major: 'danger', Moderate: 'warn', Minor: 'info', Unknown: 'info' }
const BANDS = [['clcr_50_90', '>50–90'], ['clcr_10_50', '10–50'], ['clcr_lt10', '<10']] as const

function Tag({ kind, children }: { kind: Kind; children: ReactNode }) {
  return <span className={cn('inline-flex rounded-md px-1.5 py-0.5 text-[12px] font-semibold', KIND[kind])}>{children}</span>
}

function Heading({ children }: { children: ReactNode }) {
  return <p className="h-sm">{children}</p>
}

// Cuộn tới nguồn [n] trong danh sách nguồn của chính tin nhắn này
function goTo(id: string) {
  const el = document.getElementById(id)
  if (!el) return
  el.scrollIntoView({ behavior: 'smooth', block: 'center' })
  el.focus({ preventScroll: true })
}

// Chữ đậm **…** và số nguồn [n] (bấm được)
function richLine(line: string, anchor: (n: string) => string): ReactNode[] {
  return line.split(/(\*\*[^*]+\*\*|\[\d+\])/g).map((part, i) => {
    if (/^\*\*[^*]+\*\*$/.test(part)) return <strong key={i}>{part.slice(2, -2)}</strong>
    const cite = part.match(/^\[(\d+)\]$/)
    if (cite) return <button key={i} type="button" className="cite-sup" aria-label={`Xem nguồn ${cite[1]}`} onClick={() => goTo(anchor(cite[1]))}>{cite[1]}</button>
    return <Fragment key={i}>{part}</Fragment>
  })
}

export function PharmacistAnswer({ r, msgId }: { r: PharmReply; msgId: string }) {
  const anchor = (n: string | number) => `pharm-${msgId}-src-${n}`
  const sources: (PharmSource | PharmPassage)[] = r.sources.length ? r.sources : r.passages
  const renal = r.renal
  const lines = (r.answer ?? '').split('\n').map((l) => l.trim()).filter(Boolean)

  return (
    <div className="answer text-[15px]" data-mod="3">
      <div className="mod"><b>3</b>Trợ lý dược sĩ · kiểm định thuốc</div>
      {r.drugs.length > 0 && <p className="m-0 text-[14px] text-ink-2">Thuốc nhận diện: {r.drugs.map((d) => d.vi).join(', ')}</p>}

      {r.contraindications && r.contraindications.pairs.length > 0 && (
        <section>
          <Heading>Tương tác chống chỉ định · QĐ 5948/QĐ-BYT, tra bảng</Heading>
          <ul className="m-0 grid list-none gap-2.5 p-0">
            {r.contraindications.pairs.map((p) => (
              <li key={p.stt} className="text-[14px]">
                <div className="flex flex-wrap items-center gap-2">
                  <Tag kind="danger">Trong danh mục chống chỉ định</Tag>
                  <b>{p.a} + {p.b}</b><span className="text-[13px] text-muted">STT {p.stt}</span>
                </div>
                <p className="m-0 mt-1 text-ink-2"><span className="text-muted">Hậu quả: </span>{p.consequence}</p>
                <div className="mt-0.5 text-ink-2"><span className="text-muted">Xử trí: </span>
                  {p.management.split('\n').map((line, i) => <p key={i} className="m-0">{line}</p>)}
                </div>
                <details className="mt-0.5 text-[13px] text-ink-2">
                  <summary className="cursor-pointer text-muted">Cơ chế</summary>
                  <p className="m-0 mt-0.5">{p.mechanism}</p>
                </details>
              </li>
            ))}
          </ul>
          <p className="m-0 mt-1 text-[12px] text-muted">
            Danh mục chỉ gồm cặp chống chỉ định; không thấy cặp không có nghĩa là không có tương tác. {r.contraindications.note}{' '}
            <a href={r.contraindications.url} target="_blank" rel="noopener noreferrer" className="underline">Tra cứu tương tác thuốc của Bộ Y tế</a>
          </p>
        </section>
      )}

      {r.interactions.length > 0 && (
        <section>
          <Heading>Tương tác thuốc · DDInter 2.0, tra bảng</Heading>
          <ul className="m-0 grid list-none gap-1 p-0">
            {r.interactions.map((x) => (
              <li key={`${x.part_a}-${x.part_b}`} className="flex flex-wrap items-center gap-2 text-[14px]">
                <Tag kind={LEVEL[x.level]}>{x.level_vi}</Tag><span>{x.part_a} + {x.part_b}</span>
                <a href={x.url} target="_blank" rel="noopener noreferrer" className="text-[13px] text-muted underline">DDInter</a>
              </li>
            ))}
          </ul>
          <p className="m-0 mt-1 text-[12px] text-muted">Bảng chỉ cho mức độ. Không thấy cặp không có nghĩa là không có tương tác.</p>
        </section>
      )}

      {renal && (
        <section>
          <Heading>Liều theo chức năng thận · Phụ lục 1, QĐ 2147, tra bảng</Heading>
          {renal.kidney?.kind === 'egfr' && (
            <p className="m-0 mb-1 rounded-md bg-warn-soft px-2 py-1 text-[13px] text-warn">
              Y lệnh ghi eGFR {renal.kidney.value}. Bảng tính theo Clcr: cột đánh dấu chỉ để tham khảo, cần tính Clcr.
            </p>
          )}
          <div className="overflow-x-auto">
            <table className="w-full min-w-[520px] border-collapse text-[13px]">
              <thead>
                <tr className="border-b border-line text-left text-muted">
                  <th className="py-1 pr-2 font-medium">Thuốc</th><th className="py-1 pr-2 font-medium">Liều thường dùng</th>
                  {BANDS.map(([k, label]) => <th key={k} className="py-1 pr-2 font-medium">Clcr {label}{renal.band === k ? ' (khớp y lệnh)' : ''}</th>)}
                </tr>
              </thead>
              <tbody>
                {renal.rows.map((row) => (
                  <tr key={`${row.name}-${row.route}`} className="border-b border-line align-top">
                    <td className="py-1 pr-2">{row.name} <span className="text-muted">({row.route})</span></td>
                    <td className="py-1 pr-2">{row.usual}</td>
                    {BANDS.map(([k]) => (
                      <td key={k} className={cn('py-1 pr-2', renal.band === k && 'bg-warn-soft font-medium')}>{row[k] || <span className="text-muted">ô trống</span>}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="m-0 mt-1 text-[12px] text-muted">{renal.note}</p>
        </section>
      )}

      {r.bhyt && (
        <section>
          <Heading>Danh mục thuốc BHYT · Phụ lục I, TT 20/2022, tra bảng</Heading>
          <ul className="m-0 grid list-none gap-1.5 p-0 text-[14px]">
            {r.bhyt.rows.map((row) => (
              <li key={row.stt} className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
                <Tag kind="ok">Có trong danh mục</Tag><b>{row.stt}. {row.name}</b>
                <span className="text-ink-2">{row.routes.map((x) => x.route).join('; ')}</span>
                {row.has_condition
                  ? <span className="text-[13px] text-warn">Có điều kiện thanh toán, xem bản gốc trang {row.page}</span>
                  : <span className="text-[13px] text-muted">bản gốc trang {row.page}</span>}
                {row.tier_uncertain && <span className="text-[12px] text-muted">(cột hạng bệnh viện cần đối chiếu bản gốc)</span>}
              </li>
            ))}
            {r.bhyt.not_found.map((d) => (
              <li key={d.key} className="flex flex-wrap items-baseline gap-2">
                <Tag kind="info">Không thấy trong danh mục</Tag><span>{d.vi}</span>
                <span className="text-[12px] text-muted">(đối chiếu theo tên hoạt chất, cần dược sĩ xác nhận)</span>
              </li>
            ))}
          </ul>
          <p className="m-0 mt-1 text-[12px] text-muted">
            Văn bản gốc (bản quét có chữ ký): <a href={r.bhyt.pdf_url ?? r.bhyt.url} className="underline">tải PDF, 14 MB</a>, mở rồi xem đúng số trang ghi ở từng dòng ·{' '}
            <a href={r.bhyt.url} target="_blank" rel="noopener noreferrer" className="underline">trang giới thiệu văn bản</a>. {r.bhyt.note}
          </p>
        </section>
      )}

      <section>
        <Heading>Trả lời</Heading>
        {lines.length > 0 ? (
          // Dòng bắt đầu bằng "-" là một ý; dòng khác (vd "1. …" dưới phần Xử trí) là phần tiếp của ý trước
          <ul className="ans">{lines.map((line, i) => (
            <li key={i} className={/^[-•*]\s/.test(line) ? undefined : 'list-none'}>{richLine(line.replace(/^[-•*]\s+/, ''), anchor)}</li>
          ))}</ul>
        ) : (
          <p className="m-0 text-[14px] text-ink-2">Chưa cấu hình LLM: dưới đây là các đoạn nguồn tìm được, xếp theo điểm rerank.</p>
        )}
        {r.llm_used && !r.ok && (
          <p className="m-0 mt-1 rounded-md bg-warn-soft px-2 py-1 text-[13px] text-warn">Câu trả lời của LLM không qua bước kiểm trích dẫn nên bị bỏ. Xem các đoạn nguồn.</p>
        )}
        {r.unverified.length > 0 && (
          <div className="mt-2 rounded-md bg-warn-soft px-2 py-1.5 text-[13px] text-warn">
            <p className="m-0 font-medium">Số liệu chưa khớp nguồn được trích (kiểm tự động, cần dược sĩ đối chiếu)</p>
            <ul className="m-0 mt-0.5 list-disc pl-4">{r.unverified.map((u, i) => <li key={i}>{u.values.join(', ')} trong: “{u.segment}”</li>)}</ul>
          </div>
        )}
      </section>

      {sources.length > 0 && (
        <section>
          <Heading>Nguồn</Heading>
          <ol className="m-0 grid list-none gap-1.5 p-0 text-[13px]">
            {sources.map((s) => (
              <li key={s.n} id={anchor(s.n)} tabIndex={-1} className="scroll-mt-4 rounded-md focus:bg-soft focus:outline-none">
                <span className="mr-1 font-mono text-muted">[{s.n}]</span>
                <a href={s.evidence_url ?? s.url} target="_blank" rel="noopener noreferrer" className="font-medium text-ink underline-offset-2 hover:underline">
                  {s.title}<ExternalLink size={12} className="ml-1 inline" aria-hidden />
                </a>
                <span className="text-muted"> · {s.section}{s.page ? `, trang ${s.page}` : ''}{s.license ? ` · ${s.license}` : ''}</span>
                {'excerpt' in s && !r.answer && <p className="m-0 mt-0.5 text-ink-2">{s.excerpt}</p>}
                {s.evidence && s.evidence.length > 0 && (
                  <div className="mt-1 grid gap-1 border-l-2 border-line-2 pl-2">
                    <p className="m-0 text-[12px] text-muted">Câu căn cứ trong nguồn (tìm tự động, đối chiếu lại):</p>
                    {s.evidence.map((e) => (
                      <p key={e.sentence} className="m-0 text-ink-2">
                        “{e.sentence}”{e.weak && <span className="ml-1 text-[12px] text-warn">(khớp yếu, kiểm kỹ)</span>}
                        {e.url && (
                          <a href={e.url} target="_blank" rel="noopener noreferrer" className="ml-1.5 text-[12px] text-link underline">
                            {e.url.includes('#:~:text=') ? 'Xem câu này trên trang gốc' : `Mở trang gốc${s.page ? `, trang ${s.page}` : ''}`}
                          </a>
                        )}
                      </p>
                    ))}
                  </div>
                )}
              </li>
            ))}
          </ol>
        </section>
      )}

      {r.verify_with.length > 0 && (
        <section>
          <Heading>Đối chiếu thêm (không nạp nội dung)</Heading>
          <ul className="m-0 grid list-none gap-1 p-0 text-[13px]">
            {r.verify_with.map((v) => (
              <li key={v.source_id}>
                <a href={v.url} target="_blank" rel="noopener noreferrer" className="underline">{v.title}</a><span className="text-muted"> · {v.sections}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
      <p className="foot m-0 text-[12px] text-muted">Thông tin tham khảo từ kho tri thức; dược sĩ là người xác nhận.</p>
    </div>
  )
}
