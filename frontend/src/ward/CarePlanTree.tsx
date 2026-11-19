// Tham khảo cây kế hoạch chăm sóc CP03 (NANDA-I → mục tiêu → can thiệp NIC → hành động, lượng giá NOC), kèm trang sách.
// Chỉ để tra cứu khi lập kế hoạch: dữ liệu OCR/chép tay CHƯA ĐỐI CHIẾU với sách, không tự thêm vào kế hoạch.
import { BookMarked } from 'lucide-react'
import { useEffect, useState } from 'react'
import { cp03, CP03_BY_ICD, type Cp03Procedure, type Cp03Tree } from '../lib/ward'

const STATUS: Record<string, string> = { da_so_hoa: 'đã số hóa, chép tay', da_cau_truc_tu_ocr: 'dựng tự động từ OCR, chưa đối chiếu' }

export function CarePlanTree({ icd }: { icd: string }) {
  const [procs, setProcs] = useState<Cp03Procedure[] | null>(null)
  const [id, setId] = useState<string>(CP03_BY_ICD[icd] ?? '')
  const [tree, setTree] = useState<Cp03Tree | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => { cp03.list().then(setProcs).catch(() => setErr('Không tải được danh mục quy trình CP03')) }, [])
  useEffect(() => {
    setTree(null)
    if (!id) return
    cp03.tree(id).then(setTree).catch(() => setErr('Quy trình này chưa số hóa'))
  }, [id])

  return (
    <details className="rounded-2xl border border-line bg-card p-3 shadow-[var(--shadow-1)]" open={!!CP03_BY_ICD[icd]} data-mod="2">
      <summary className="flex cursor-pointer items-center gap-1.5 font-semibold"><BookMarked className="size-4" aria-hidden />Tham khảo quy trình chăm sóc CP03 (sách NANDA - NIC - NOC)</summary>
      <div className="mt-2 grid gap-2">
        <label className="flex flex-wrap items-center gap-2 text-[13px] text-muted">Quy trình
          <select className="field min-w-0 flex-1 text-ink" value={id} onChange={(e) => setId(e.target.value)}>
            <option value="">Chọn quy trình…</option>
            {procs?.map((p) => <option key={p.id} value={p.id}>{p.id.toUpperCase()} · {p.ten}</option>)}
          </select>
        </label>
        {!CP03_BY_ICD[icd] && <p className="note m-0">Chưa có quy trình CP03 tương ứng với {icd}; chọn tay nếu cần tham khảo.</p>}
        {err && <p className="note m-0">{err}</p>}
        {id && !tree && !err && <p className="note m-0">Đang tải…</p>}
        {tree && (
          <>
            <p className="m-0 rounded-lg bg-warn-soft px-2.5 py-1.5 text-[12.5px] text-warn">
              {tree.quy_trinh.ten} · trang {tree.quy_trinh.trang_tu}–{tree.quy_trinh.trang_den} · {STATUS[tree.quy_trinh.so_hoa] ?? tree.quy_trinh.so_hoa}. Chỉ tham khảo, đối chiếu sách trước khi dùng.
            </p>
            <ol className="m-0 grid list-none gap-1.5 p-0">
              {tree.chan_doan.map((d, i) => (
                <li key={d.id}>
                  <details className="dxcard !py-2">
                    <summary className="cursor-pointer"><b>{i + 1}. {d.ten_chan_doan}</b>
                      <span className="code ml-1">{d.ma_nanda ? `NANDA-I ${d.ma_nanda}` : 'chưa có mã NANDA-I'}{d.trang && ` · tr.${d.trang}`}</span>
                      {d.lien_quan && <span className="block text-[12.5px] text-muted">Liên quan: {d.lien_quan}</span>}
                    </summary>
                    {d.muc_tieu.map((m) => (
                      <div key={m.id} className="mt-2 text-[13.5px]">
                        <div className="font-semibold">Mục tiêu: {m.muc_tieu}</div>
                        {m.nhom_can_thiep.map((n) => (
                          <div key={n.id} className="mt-1 pl-2">
                            <div className="text-ink-2">{n.ma_nic ? <span className="code mr-1">NIC {n.ma_nic}</span> : null}{n.ten_nhom}</div>
                            <ul className="m-0 pl-5">{n.hanh_dong.map((h) => <li key={h.id}>{h.hanh_dong}{h.ly_do && <span className="text-muted"> · {h.ly_do}</span>}{h.trang && <span className="code ml-1">tr.{h.trang}</span>}</li>)}</ul>
                          </div>
                        ))}
                        {m.luong_gia.length > 0 && <p className="m-0 mt-1 pl-2 text-muted">Lượng giá: {m.luong_gia.map((l) => `${l.ket_qua}${l.ma_noc ? ` (NOC ${l.ma_noc})` : ''}`).join('; ')}</p>}
                      </div>
                    ))}
                  </details>
                </li>
              ))}
            </ol>
          </>
        )}
      </div>
    </details>
  )
}
