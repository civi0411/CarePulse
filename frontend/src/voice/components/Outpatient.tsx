import { ShieldCheck } from "lucide-react";
import { useLayoutEffect, useRef, useState } from "react";
import { useVisit } from "../context";
import { CHECKLIST_GROUPS } from "../lib/format";
import type { CellValue, Evidence, MedicationRow, OutpatientSlot, Suggestion } from "../types";
import { BlankEntry, FieldEntry, ReviewActions } from "./FieldEntry";
import { SheetHeader } from "./FormSheet";
import { Plan } from "./Plan";

function display(value: CellValue | null) {
  if (!Array.isArray(value)) return value ?? "";
  return value.map((entry) => (typeof entry === "string" ? entry : Object.values(entry).filter(Boolean).join(" · "))).join("; ");
}

/** Source quotes under a reviewed value: click → the turn in the conversation (and its audio when recorded). */
function Sources({ evidence }: { evidence: Evidence[] }) {
  const ctl = useVisit();
  if (!evidence.length) return null;
  return (
    <ul className="vf-sources">
      {evidence.map((ev) => (
        <li key={ev.segment_id + ev.quote}>
          <button type="button" onClick={() => {
            const turn = ctl.turns.find((t) => t.id === ev.segment_id);
            if (turn) {
              ctl.playTurn(turn);
              document.getElementById("turn-" + turn.id)?.scrollIntoView({ block: "nearest" });
            }
          }}>“{ev.quote}”</button>
        </li>
      ))}
    </ul>
  );
}

/** Post-visit review: the 53-field specialty entries and the three outpatient forms on one printed sheet. */
export function Outpatient() {
  const ctl = useVisit();
  const [onlyFilled, setOnlyFilled] = useState(false);
  const sheet = useRef<HTMLElement>(null);
  const candidates = ctl.outpatientDraft?.candidates ?? {};
  const proposals = ctl.reviewedProposals;
  const loading = ctl.inflight || (ctl.outpatientBusy && !ctl.outpatientDraft);
  const { revealSeq, selected: reviewKey } = ctl;

  useLayoutEffect(() => {
    if (!reviewKey || !revealSeq || loading) return;
    const key = CSS.escape(reviewKey);
    const target = sheet.current?.querySelector<HTMLElement>(`[data-key="${key}"], [data-review-key="${key}"]`);
    target?.scrollIntoView({ block: "center" });
    target?.focus({ preventScroll: true });
  }, [loading, revealSeq, reviewKey]);

  if (loading) return <p className="vf-status-line" role="status">Đang hoàn tất hồ sơ từ hội thoại…</p>;
  if (!ctl.result) return <p className="vf-status-line">Chưa có dữ kiện để duyệt.</p>;

  const groups = ctl.reviewSections.map((group) => {
    const fields = group.fields.flatMap(({ name, slot }) => {
      const spec = ctl.catalog[name];
      const original = [...ctl.fields].filter(([, entry]) => entry.f.name === name && entry.f.status !== "unknown");
      const entries = original.filter(([key]) => !ctl.outpatientReviewTarget(key));
      if (!slot && (!spec || (original.length && !entries.length))) return [];
      const items = proposals.filter((item) => item.target === name);
      const filled = (!slot || ctl.isRelevant(slot)) && Boolean(entries.length || ctl.hasOutpatientDraft(name) || items.length);
      return [{ name, slot, spec, entries, items, filled }];
    });
    return { ...group, fields, filled: fields.filter((f) => f.filled).length };
  }).filter((group) => group.fields.length && (!onlyFilled || group.filled));
  const locked = ctl.outpatientBusy || ctl.reviewEditing;
  const p = ctl.reviewProgress;

  return (
    <>
      <article className={`vf-sheet ${onlyFilled ? "only-filled" : ""}`} id="vf-outpatient" ref={sheet}>
        <SheetHeader caseId={ctl.caseId} note="phiếu khám · đánh giá ban đầu · kế hoạch điều trị" />
        <div className="vf-sheet-tools">
          <label><input type="checkbox" checked={onlyFilled} onChange={(e) => setOnlyFilled(e.target.checked)} /> Chỉ hiện mục đã ghi</label>
          <div className="vf-row">
            <button type="button" className="vf-btn" disabled={locked || !p.undecided} onClick={() => ctl.revealNext()}>Duyệt mục tiếp theo</button>
            <button type="button" className="vf-btn" disabled={locked || !p.undecided} onClick={() => ctl.acceptAllDrafts()}
              title="Áp dụng cho các mục đã ghi còn chờ duyệt; quyết định và chỉnh sửa trước đó được giữ">Xác nhận tất cả</button>
            <button type="button" className="vf-btn primary" disabled={locked || !ctl.hasApprovedRecord} onClick={() => void ctl.generatePlan()}>
              <ShieldCheck size={14} /> Cổng A · Chốt hồ sơ & đề xuất điều trị
            </button>
          </div>
        </div>
        {ctl.outpatientError && <p className="vf-alert crit" role="alert">{ctl.outpatientError}</p>}
        {!ctl.outpatientDraft && <button type="button" className="vf-btn" onClick={() => void ctl.loadOutpatient()}>Tải lại bản nháp</button>}
        {groups.map((group) => (
          <section key={group.id} className={`vf-group ${CHECKLIST_GROUPS.has(group.id) ? "checklist" : ""}`} aria-label={group.label}>
            <div className="vf-group-head"><h3>{group.label}</h3><span>{group.filled}/{group.fields.length}</span></div>
            <div className="vf-slots">
              {group.fields.map(({ name, slot, spec, entries, items, filled }) => slot
                ? <Cell key={name} slot={slot} candidate={candidates[name]} items={items} filled={filled} />
                : (
                  <div className={`vf-slot ${filled ? "" : "empty"}`} key={name}>
                    <span className="vf-lbl">{spec.label_vi}</span>
                    <div className="vf-entries">
                      {entries.length ? entries.map(([key, entry]) => (
                        <div key={key}><FieldEntry entryKey={key} entry={entry} spec={spec} /><Sources evidence={entry.f.evidence} /></div>
                      )) : <BlankEntry spec={spec} />}
                    </div>
                  </div>
                ))}
            </div>
            {group.label.startsWith("Sàng lọc") && <p className="vf-fine">Người trên 6 tuổi cần bác sĩ xác nhận kết quả theo quy tắc của cơ sở.</p>}
          </section>
        ))}
      </article>
      {ctl.plan && <Plan />}
    </>
  );
}

function Cell({ slot, candidate, items, filled }: {
  slot: OutpatientSlot; candidate?: { value: CellValue; evidence: Evidence[] }; items: Suggestion[]; filled: boolean;
}) {
  const ctl = useVisit();
  const [value, setValue] = useState<CellValue>("");
  const edit = ctl.editingCell === slot.name;
  const relevant = ctl.isRelevant(slot);
  const previous = ctl.cellValues[slot.name];
  const decision = ctl.cellReviews.get(slot.name);
  const key = slot.name + "#1";
  const legacy = ctl.fields.get(key);
  const legacySpec = ctl.catalog[slot.name];
  const priorValue = ctl.decisions.get(key)?.value ?? legacy?.f.value;
  const current = previous ?? candidate?.value;
  const id = "vf-cell-" + slot.name;
  const reviewKey = `outpatient:${slot.name}`;
  const useLegacy = Boolean(legacy && legacy.f.status !== "unknown" && legacySpec && !ctl.hasOutpatientDraft(slot.name));
  const begin = () => {
    if (ctl.reviewEditing) return;
    const fallback = slot.kind === "medications" ? [{ name: "" }] : slot.kind === "multi" ? [] : "";
    const status = ctl.decisions.get(key)?.status ?? legacy?.f.status;
    const fromLegacy = slot.kind === "choice" && (status === "positive" || status === "negative") ? (status === "positive" ? "Có" : "Không") : priorValue;
    setValue(current ?? fromLegacy ?? fallback);
    ctl.setCellEditing(slot.name);
  };
  const save = () => {
    const prepared = slot.kind === "number" && value !== "" ? Number(value) : value;
    if (typeof prepared === "number" && !Number.isFinite(prepared)) return;
    const empty = prepared === "" || (Array.isArray(prepared) && !prepared.length);
    ctl.reviewCell(slot.name, empty ? "reject" : "clear", empty ? undefined : prepared);
    ctl.setCellEditing(null);
  };
  return (
    <div className={`vf-slot ${filled ? "" : "empty"} ${ctl.selected === reviewKey ? "sel" : ""}`} tabIndex={candidate && relevant ? 0 : undefined}
      data-review-key={reviewKey}
      onKeyDown={candidate && relevant && !ctl.reviewEditing ? (e) => {
        if (e.target !== e.currentTarget || e.ctrlKey || e.metaKey || e.altKey) return;
        const k = e.key.toLowerCase();
        if (k === "a" || k === "x") {
          if (previous !== undefined) return;
          ctl.reviewCell(slot.name, k === "a" ? "accept" : "reject");
          ctl.revealNext(reviewKey);
        } else if (k === "s") begin();
        else if (k === "n") ctl.revealNext(reviewKey);
        else return;
        e.preventDefault();
      } : undefined}>
      <span className="vf-lbl">{slot.label}</span>
      <div className="vf-entries">
        {!relevant ? <p className="vf-fine">Chưa áp dụng</p> : edit ? (
          <form className="vf-cell-form" onSubmit={(e) => { e.preventDefault(); save(); }}>
            <CellInput id={id} slot={slot} value={value} setValue={setValue} />
            <div className="vf-row">
              <button className="vf-btn primary" type="submit">Lưu mục</button>
              <button className="vf-btn" type="button" onClick={() => ctl.setCellEditing(null)}>Hủy</button>
            </div>
          </form>
        ) : (
          <>
            {useLegacy && <><FieldEntry entryKey={key} entry={legacy!} spec={legacySpec!} /><Sources evidence={legacy!.f.evidence} /></>}
            {!useLegacy && candidate && previous === undefined ? (
              <div className="vf-review-line">
                <div>
                  {decision !== "reject" && current !== undefined && (
                    <p className={decision === "accept" ? "vf-cell verified" : "vf-cell draft"}>
                      {display(current)} <small>{decision === "accept" ? "Đã xác nhận" : "Nháp từ hội thoại"}</small>
                    </p>
                  )}
                  {decision === "reject" && <small className="vf-fine">Đã bỏ</small>}
                </div>
                <ReviewActions selected={decision} disabled={ctl.reviewEditing}
                  onAction={(action) => (action === "edit" ? begin() : ctl.reviewCell(slot.name, decision === action ? "clear" : action))} />
              </div>
            ) : (
              <>
                {decision !== "reject" && current !== undefined && (
                  <p className={decision === "accept" || previous !== undefined ? "vf-cell verified" : "vf-cell draft"}>
                    {display(current)} <small>{previous !== undefined ? "Bác sĩ nhập" : decision === "accept" ? "Đã xác nhận" : "Nháp từ hội thoại"}</small>
                  </p>
                )}
                {decision === "reject" && <small className="vf-fine">Đã bỏ</small>}
              </>
            )}
            {candidate && <Sources evidence={candidate.evidence} />}
            {items.map((item) => (
              <p key={item.id} className="vf-cell verified">{ctl.planDecisions.get(item.id)?.text ?? item.text} <small>Gợi ý đã duyệt</small></p>
            ))}
            <div className="vf-row">
              {!useLegacy && (!candidate || previous !== undefined) && (
                <button id={id} type="button" className="vf-btn sm" disabled={ctl.reviewEditing} onClick={begin}>{current !== undefined ? "Sửa" : "Nhập"}</button>
              )}
              {previous !== undefined && <button type="button" className="vf-btn sm" onClick={() => ctl.reviewCell(slot.name, "clear")}>Hoàn tác</button>}
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function CellInput({ slot, value, setValue, id }: { slot: OutpatientSlot; value: CellValue; setValue: (value: CellValue) => void; id: string }) {
  const ctl = useVisit();
  if (slot.kind === "medications") {
    const rows = value as MedicationRow[];
    return (
      <div id={id} className="vf-col">
        {rows.map((row, i) => (
          <fieldset className="vf-med-row" key={i}>
            <legend>Thuốc {i + 1}</legend>
            {Object.entries(ctl.outpatientCatalog!.medication_columns).map(([k, label]) => (
              <label key={k}>{label}
                <input className="vf-input" required={k === "name"} maxLength={300} value={row[k] ?? ""}
                  onChange={(e) => setValue(rows.map((old, j) => (j === i ? { ...old, [k]: e.target.value } : old)))} />
              </label>
            ))}
            <button className="vf-btn sm" type="button" onClick={() => setValue(rows.filter((_, j) => j !== i))}>Xóa dòng</button>
          </fieldset>
        ))}
        <button className="vf-btn sm" type="button" disabled={rows.length >= 50} onClick={() => setValue([...rows, { name: "" }])}>Thêm thuốc</button>
      </div>
    );
  }
  if (slot.kind === "choice") {
    return (
      <select id={id} className="vf-input" value={String(value)} onChange={(e) => setValue(e.target.value)}>
        <option value="">Chọn…</option>{slot.options.map((o) => <option key={o}>{o}</option>)}
      </select>
    );
  }
  if (slot.kind === "multi") {
    const selected = value as string[];
    return (
      <div id={id} className="vf-multi">
        {slot.options.map((o) => (
          <label key={o}>
            <input type="checkbox" checked={selected.includes(o)} onChange={(e) =>
              setValue(!e.target.checked ? selected.filter((x) => x !== o) : o === "Không" ? [o] : [...selected.filter((x) => x !== "Không"), o])} /> {o}
          </label>
        ))}
      </div>
    );
  }
  const type = slot.kind === "pressure" ? "text" : slot.kind;
  return (
    <input id={id} className="vf-input" type={type} step={type === "number" ? "any" : undefined}
      min={type === "number" && slot.name !== "temperature_c" ? 0 : undefined}
      max={slot.name === "pain_vas" ? 10 : slot.name === "oxygen_saturation" ? 100 : slot.name === "age_years" ? 130 : undefined}
      pattern={slot.kind === "pressure" ? "[1-9][0-9]{0,2}/[1-9][0-9]{0,2}" : undefined}
      placeholder={slot.kind === "pressure" ? "Tâm thu/tâm trương" : undefined}
      maxLength={4000} value={String(value)} onChange={(e) => setValue(e.target.value)} />
  );
}
