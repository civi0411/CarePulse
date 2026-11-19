import { ExternalLink, ShieldCheck, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Button } from '../components/ui/button'
import { api, type DocDetail } from '../lib/api'
import { vnDate } from '../lib/utils'

export type DrawerTarget = { docCode: string; chunkId?: string } | null

// Minh chứng (PRD F9): link, bản quyền/giấy phép, ngày kiểm tra link. Thiếu thì ghi rõ "chưa có", không tự điền.
const Missing = () => <span className="font-normal text-muted">chưa có trong danh mục</span>
function Provenance({ doc }: { doc: DocDetail }) {
  const p = doc.provenance
  if (!p) return null
  return (
    <section className="mb-3 rounded-xl border border-line bg-paper p-3 text-[13.5px]" aria-label="Minh chứng nguồn">
      <h4 className="m-0 mb-1.5 flex items-center gap-1.5 text-[13px] font-semibold"><ShieldCheck className="size-4 text-mint" aria-hidden />Minh chứng nguồn</h4>
      <p className="m-0"><span className="text-muted">Link văn bản:</span> {p.link ? <a className="text-link underline" href={p.link} target="_blank" rel="noreferrer noopener">{p.link}</a> : <Missing />}</p>
      {p.scope && <p className="m-0"><span className="text-muted">Phạm vi:</span> {p.scope === 'gia_lap' ? 'Giả lập (CP03), không phải văn bản bệnh viện' : p.scope}</p>}
      {p.note && <p className="m-0 mt-0.5 text-ink-2">{p.note}</p>}
      {p.references.length > 0 && (
        <ul className="m-0 mt-2 grid list-none gap-1.5 p-0">
          {p.references.map((r) => (
            <li key={r.id} className="rounded-lg border border-line bg-card px-2.5 py-1.5">
              <b className="block text-ink">{r.title}{r.year && <span className="font-normal text-muted"> · {r.year}</span>}</b>
              <span className="block"><span className="text-muted">Giấy phép:</span> {r.license ?? <Missing />}</span>
              <span className="block [overflow-wrap:anywhere]"><span className="text-muted">Link:</span> {r.url
                ? <a className="inline-flex items-center gap-1 text-link underline" href={r.url} target="_blank" rel="noreferrer noopener">{r.url}<ExternalLink className="size-3 shrink-0" aria-hidden /></a> : <Missing />}</span>
              <span className="block"><span className="text-muted">Ngày lấy / kiểm tra link:</span> {r.checked ?? <Missing />}</span>
              <span className="code block">{r.id}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

// Máy tính: ngăn bên phải. Điện thoại: ngăn kéo từ dưới lên. Mở đúng đoạn được trích và tô sáng.
export function SourceDrawer({ target, onClose }: { target: DrawerTarget; onClose: () => void }) {
  const [doc, setDoc] = useState<DocDetail | null>(null)
  const [error, setError] = useState<string | null>(null)
  const bodyRef = useRef<HTMLDivElement>(null)
  const closeRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (!target) return
    setDoc(null)
    setError(null)
    api.document(target.docCode).then(setDoc).catch(() => setError('Không mở được tài liệu. Tài liệu có thể đã hết hiệu lực.'))
    closeRef.current?.focus()
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [target, onClose])

  useEffect(() => {
    const hit = bodyRef.current?.querySelector<HTMLElement>("[data-hit='true']")
    if (hit && bodyRef.current) bodyRef.current.scrollTop = hit.offsetTop - bodyRef.current.offsetTop - 12
  }, [doc])

  if (!target) return null
  return (
    <>
      <div className="fixed inset-0 z-30 bg-black/30" onClick={onClose} aria-hidden />
      <aside role="dialog" aria-modal aria-label="Tài liệu nguồn"
        className="fixed inset-x-0 bottom-0 z-40 flex max-h-[85dvh] flex-col rounded-t-2xl border-t border-line bg-bg sm:inset-y-0 sm:right-0 sm:left-auto sm:max-h-none sm:w-[min(520px,100%)] sm:rounded-none sm:border-t-0 sm:border-l">
        <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
          <h2 className="m-0 text-base font-bold">Tài liệu nguồn</h2>
          <Button ref={closeRef} variant="ghost" size="sm" onClick={onClose}><X />Đóng</Button>
        </div>
        <div ref={bodyRef} className="flex-1 overflow-y-auto p-4">
          {error && <p className="note">{error}</p>}
          {!doc && !error && <p className="note">Đang mở tài liệu…</p>}
          {doc && (
            <>
              <span className="badge no">{doc.approval}</span>
              <h3 className="mt-2.5 mb-0.5 text-[19px] font-bold text-balance">{doc.title}</h3>
              <div className="code">{doc.code}</div>
              <dl className="my-3 grid grid-cols-3 gap-2 text-[14px]">
                <div><dt className="text-[12px] text-muted">Phiên bản</dt><dd className="m-0 font-semibold">{doc.version}</dd></div>
                <div><dt className="text-[12px] text-muted">Hiệu lực từ</dt><dd className="m-0 font-semibold">{vnDate(doc.effectiveFrom)}</dd></div>
                <div><dt className="text-[12px] text-muted">Đơn vị</dt><dd className="m-0 font-semibold">{doc.owner}</dd></div>
              </dl>
              <Provenance doc={doc} />
              {doc.sections.map((s) => {
                const hit = s.chunkId === target.chunkId
                return (
                  <section key={s.chunkId} className={`dsec${hit ? ' hit' : ''}`} data-hit={hit}>
                    <h4 className="m-0 flex flex-wrap items-center gap-2 font-semibold">
                      {s.heading}{hit && <span className="rounded-full bg-accent px-2 text-[11.5px] text-accent-fg">Đoạn được trích dẫn</span>}
                    </h4>
                    {s.page > 0 && <span className="text-[12px] text-muted">Trang {s.page}</span>}
                    <p className="mt-1 mb-0">{s.text}</p>
                  </section>
                )
              })}
            </>
          )}
        </div>
      </aside>
    </>
  )
}
