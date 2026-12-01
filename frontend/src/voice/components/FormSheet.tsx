import { useEffect, useRef, useState } from "react";
import { useVisit } from "../context";
import { signature } from "../lib/fields";
import { CHECKLIST_GROUPS, GROUPS } from "../lib/format";
import type { Entry, FieldSpec } from "../types";
import { BlankEntry, FieldEntry } from "./FieldEntry";

const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** The printed outpatient form, written live in draft ink while the visit goes on. Every field is on paper from the start. */
export function FormSheet() {
  const ctl = useVisit();
  const [onlyFilled, setOnlyFilled] = useState(false);
  const scroller = useRef<HTMLElement>(null);
  const userScrolledAt = useRef(0);

  const byGroup: Record<string, FieldSpec[]> = {};
  for (const spec of Object.values(ctl.catalog)) (byGroup[spec.group] ??= []).push(spec);
  const entriesOf = (name: string) => [...ctl.fields].filter(([, e]) => e.f.name === name);
  const total = Object.keys(ctl.catalog).length;
  const written = new Set([...ctl.fields.values()].map((e) => e.f.name)).size;

  // follow the newest written entry, unless the doctor scrolled the sheet in the last 8 s
  useEffect(() => {
    if (!ctl.lastFresh.length || Date.now() - userScrolledAt.current < 8000) return;
    const el = scroller.current?.querySelector(`[data-key="${CSS.escape(ctl.lastFresh[0])}"]`);
    el?.scrollIntoView({ block: "nearest", behavior: reducedMotion() ? "auto" : "smooth" });
  }, [ctl.lastFresh]);

  useEffect(() => {
    if (!ctl.revealSeq || !ctl.selected) return;
    const el = scroller.current?.querySelector<HTMLElement>(`[data-key="${CSS.escape(ctl.selected)}"]`);
    el?.scrollIntoView({ block: "center", behavior: reducedMotion() ? "auto" : "smooth" });
    el?.focus({ preventScroll: true });
    userScrolledAt.current = Date.now();
  }, [ctl.revealSeq]); // eslint-disable-line react-hooks/exhaustive-deps

  const mark = () => { userScrolledAt.current = Date.now(); };
  return (
    <section className="vf-sheet-scroll" aria-label="Phiếu khám" ref={scroller} onWheel={mark} onTouchMove={mark} onKeyDown={mark}>
      <article className={`vf-sheet ${onlyFilled ? "only-filled" : ""}`}>
        <SheetHeader caseId={ctl.caseId} note={`${total} trường · đã ghi ${written}`} />
        <div className="vf-sheet-tools">
          <p><span className="vf-ink-sample">Mực xanh</span> là nội dung AI ghi nháp, kèm câu nói nguồn. Bác sĩ duyệt sau khi kết thúc khám.</p>
          <label><input type="checkbox" checked={onlyFilled} onChange={(e) => setOnlyFilled(e.target.checked)} /> Chỉ hiện mục đã ghi</label>
        </div>
        {GROUPS.map(([g, title]) => {
          const specs = byGroup[g] ?? [];
          if (!specs.length) return null;
          const filled = specs.filter((s) => entriesOf(s.name).length > 0).length;
          return (
            <section key={g} className={`vf-group ${CHECKLIST_GROUPS.has(g) ? "checklist" : ""} ${filled ? "" : "empty"}`} aria-label={title}>
              <div className="vf-group-head"><h3>{title}</h3><span>{filled}/{specs.length}</span></div>
              <div className="vf-slots">
                {specs.map((spec) => {
                  const entries = entriesOf(spec.name);
                  return (
                    <div key={spec.name} className={`vf-slot ${entries.length ? "" : "empty"}`}>
                      <span className="vf-lbl">{spec.label_vi}</span>
                      <div className="vf-entries">
                        {entries.length === 0 ? <BlankEntry spec={spec} /> : entries.map(([key, entry]: [string, Entry]) => (
                          <FieldEntry key={`${key}|${signature(entry.f)}`} entryKey={key} entry={entry} spec={spec} />
                        ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>
          );
        })}
      </article>
    </section>
  );
}

export function SheetHeader({ caseId, note }: { caseId: string; note?: string }) {
  return (
    <header className="vf-sheet-head">
      <div>
        <h1>Phiếu khám ngoại trú</h1>
        <p>Ngoại thần kinh – Cột sống{note ? ` · ${note}` : ""}</p>
      </div>
      <dl>
        <div><dt>Mã ca</dt><dd>{caseId}</dd></div>
        <div><dt>Ngày khám</dt><dd>{new Date().toLocaleDateString("vi-VN")}</dd></div>
      </dl>
    </header>
  );
}
