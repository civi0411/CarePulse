// ClinLoop · Khám ngoại trú bằng giọng nói (khối thu nhận VoiceForm) nối với lưới an toàn Làn 1 của CarePulse.
// Toàn bộ trạng thái lượt khám nằm trong VisitController (port nguyên từ VoiceForm); trang này chỉ là bố cục.
import { ArrowLeft, Clock, Mic, RotateCcw, ShieldCheck } from 'lucide-react'
import { useCallback, useState } from 'react'
import { Conversation } from './components/Conversation'
import { Console } from './components/Console'
import { ExportCard } from './components/ExportCard'
import { FormSheet } from './components/FormSheet'
import { Outpatient } from './components/Outpatient'
import { useClock } from './components/useClock'
import { useVisit, VisitProvider } from './context'
import { BASELINE_S, fmtClock } from './lib/format'
import './voice.css'

export function VisitPage({ onBack }: { onBack: () => void }) {
  const [error, setError] = useState<string | null>(null)
  const onError = useCallback((m: string) => setError(m), [])
  return (
    <VisitProvider onError={onError}>
      <Shell error={error} onBack={onBack} />
    </VisitProvider>
  )
}

const STEPS = [
  { n: '1.', label: 'Ghi phiếu bằng giọng nói' },
  { n: '2.', label: 'Bác sĩ duyệt hồ sơ' },
  { n: '3.', label: 'Gợi ý điều trị có phanh an toàn' },
  { n: '4.', label: 'Xuất hồ sơ có nguồn' },
]

function Shell({ error, onBack }: { error: string | null; onBack: () => void }) {
  const ctl = useVisit()
  const s = useClock(ctl)
  const step = ctl.exported ? 3 : ctl.plan ? 2 : ctl.mode === 'done' ? 1 : 0
  const h = ctl.health
  const note = error
    ?? (h?.cloud && !h.credentials ? 'Chưa cấu hình khóa mô hình đám mây: dùng chế độ hội thoại mẫu hoặc dán lời thoại để trích xuất tiền định.' : null)
  const p = ctl.reviewProgress

  return (
    <div className="vf-root">
      <header className="vf-head">
        <div className="vf-row" style={{ flexWrap: 'wrap' }}>
          <button type="button" className="vf-btn sm" onClick={onBack}><ArrowLeft size={14} /> Bảng điều phối</button>
          <h1><Mic size={16} /> Khám ngoại trú · Ngoại thần kinh – Cột sống</h1>
          <label className="vf-head-field">Mã ca
            <input className="vf-input" value={ctl.caseId} disabled={ctl.mode !== 'idle'} spellCheck={false} autoComplete="off"
              onChange={(e) => ctl.setCase(ctl.health?.synthetic_only !== false ? `MOCK_${e.target.value.replace(/^MOCK_?/, '')}` : e.target.value, ctl.verifiedBy)} />
          </label>
          <label className="vf-head-field">Bác sĩ duyệt
            <input className="vf-input" value={ctl.verifiedBy} placeholder="Nhập tên bác sĩ" spellCheck={false} autoComplete="off"
              onChange={(e) => ctl.setCase(ctl.caseId, e.target.value)} />
          </label>
        </div>
        <div className="vf-row">
          <span className="vf-badge teal">CarePulse · Tiếp nhận Ngoại trú</span>
          <span className={`vf-badge ${s > BASELINE_S ? 'crit' : 'sky'}`} title="Thời gian lượt khám so với nhập EForm trung bình 8 phút 30 giây">
            <Clock size={12} /> {fmtClock(s)} / mốc EForm 08:30
          </span>
          <button type="button" className="vf-btn sm" onClick={() => ctl.newCase()}><RotateCcw size={13} /> Ca mới</button>
        </div>
      </header>
      <nav className="vf-steps" aria-label="Các bước lượt khám">
        {STEPS.map((x, i) => (
          <span key={x.label} className={i === step ? 'on' : i < step ? 'done' : ''}>{x.n} {x.label}</span>
        ))}
      </nav>
      {note && <p className="vf-alert crit vf-note">{note}</p>}
      <main className="vf-main">
        <section className="vf-talk" aria-label="Hội thoại">
          <Conversation />
          <Console />
        </section>
        {ctl.mode === 'done' ? (
          <section className="vf-sheet-scroll" aria-label="Duyệt hồ sơ">
            <Outpatient key={ctl.result?.dictation_id} />
            <ExportCard />
          </section>
        ) : <FormSheet />}
      </main>
      <footer className="vf-dock">
        <p className={`vf-dock-status ${ctl.status.kind}`} role="status" aria-atomic="true">{ctl.status.text}</p>
        <div className="vf-row">
          {ctl.mode === 'done' && (
            <>
              <span className="vf-meter" aria-hidden><b style={{ width: `${p.total ? ((p.total - p.undecided) / p.total) * 100 : 0}%` }} /></span>
              <span className="vf-fine">Đã duyệt {p.total - p.undecided}/{p.total} mục · không có nút ký hàng loạt cho gợi ý thuốc</span>
            </>
          )}
          <button className="vf-btn primary" type="button" disabled={!ctl.result || ctl.live || ctl.inflight || ctl.outpatientBusy || ctl.reviewEditing}
            onClick={() => void ctl.exportForm()}><ShieldCheck size={14} /> Cổng B · Xuất hồ sơ</button>
        </div>
      </footer>
    </div>
  )
}
