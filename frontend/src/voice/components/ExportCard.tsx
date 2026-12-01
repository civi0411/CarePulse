import { useEffect, useRef, useState } from "react";
import { useVisit } from "../context";
import { BASELINE_S, fmtClock } from "../lib/format";

/** Result of "Xuất hồ sơ": time against the EForm baseline, review tallies and the JSON with provenance. */
export function ExportCard() {
  const ctl = useVisit();
  const card = useRef<HTMLElement>(null);
  const [copied, setCopied] = useState(false);
  const exported = ctl.exported;

  useEffect(() => {
    card.current?.scrollIntoView({ block: "start", behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  }, [exported]);

  if (!exported) return null;
  const { response, elapsed } = exported;
  const s = ctl.reviewProgress;
  const json = JSON.stringify(response.form, null, 2);
  const faster = elapsed < BASELINE_S;
  const decisions = [...ctl.planDecisions.values()];

  const download = () => {
    const url = URL.createObjectURL(new Blob([json], { type: "application/json" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: `${response.form.case_id}.form.json` });
    document.body.append(a);
    a.click();
    a.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  return (
    <section className="vf-export" ref={card} aria-labelledby="vf-export-title">
      <div className="vf-row between">
        <h2 id="vf-export-title">◆ Cổng B · Đã xuất hồ sơ có nguồn</h2>
        <span className={`vf-badge ${faster ? "ok" : "warn"}`}>
          Thời gian ca {fmtClock(elapsed)} · {faster ? "nhanh hơn" : "chậm hơn"} mốc EForm {fmtClock(Math.abs(BASELINE_S - elapsed))}
        </span>
      </div>
      <ul className="vf-tallies">
        <li><b>{s.accepted}</b><span>xác nhận</span></li>
        <li><b>{s.edited}</b><span>bác sĩ sửa</span></li>
        <li><b>{s.rejected}</b><span>bỏ</span></li>
        <li className={s.undecided ? "warn" : ""}><b>{s.undecided}</b><span>chưa duyệt</span></li>
        <li><b>{decisions.filter((d) => d.action !== "reject").length}</b><span>gợi ý được nhận</span></li>
      </ul>
      <div className="vf-row">
        <button className="vf-btn" type="button" onClick={download}>Tải JSON</button>
        <button className="vf-btn" type="button" onClick={() => void navigator.clipboard?.writeText(json).then(() => setCopied(true))}>
          {copied ? "Đã sao chép" : "Sao chép"}
        </button>
        <button className="vf-btn" type="button" disabled title="Pha 2: cần API tạo hồ sơ nội trú trong CarePulse từ hồ sơ đã duyệt">
          🏥 Chuyển nhập viện (pha 2)
        </button>
      </div>
      <p className="vf-fine">Mục chưa duyệt vẫn được xuất kèm nhãn “chưa xác minh”. Không ghi vào HIS/EMR và không ký số.</p>
      <details className="vf-details"><summary>Xem JSON</summary><pre>{json}</pre></details>
    </section>
  );
}
