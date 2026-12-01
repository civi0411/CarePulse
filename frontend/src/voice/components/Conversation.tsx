import { useLayoutEffect, useMemo, useRef, type ReactNode } from "react";
import { useVisit } from "../context";
import { entriesByTurn } from "../lib/fields";
import { SPEAKER_VI, fmtClock } from "../lib/format";
import type { Turn } from "../types";
import { StartCard } from "./Console";

/** Marks the selected entry's quotes inside a turn (case-insensitive, verbatim). Text only, never HTML. */
function Highlighted({ text, quotes }: { text: string; quotes: string[] }) {
  if (!quotes.length) return <>{text}</>;
  const lower = text.toLocaleLowerCase("vi");
  const spans = quotes
    .map((q) => {
      const k = lower.indexOf(q.toLocaleLowerCase("vi"));
      return k >= 0 ? ([k, k + q.length] as const) : null;
    })
    .filter((x): x is readonly [number, number] => x !== null)
    .sort((a, b) => a[0] - b[0]);
  const parts: ReactNode[] = [];
  let cur = 0;
  spans.forEach(([a, b], i) => {
    if (a < cur) return;
    parts.push(text.slice(cur, a), <mark key={i}>{text.slice(a, b)}</mark>);
    cur = b;
  });
  parts.push(text.slice(cur));
  return <>{parts}</>;
}

function TurnRow({ turn, quotes, captured }: { turn: Turn; quotes: string[]; captured: { key: string; label: string }[] }) {
  const ctl = useVisit();
  const who = turn.speaker ? SPEAKER_VI[turn.speaker] : null;
  const text = turn.pending ? "Đang nhận dạng đoạn này…" : (turn.shown ?? turn.text);
  const cls = ["vf-turn", `vf-${turn.speaker || "unknown"}`, turn.speaking && "speaking", turn.pending && "pending",
    turn.failed && "failed", turn.audio && "has-audio", quotes.length && "linked"].filter(Boolean).join(" ");
  return (
    <li className={cls} id={`turn-${turn.id}`} data-id={turn.id} onClick={turn.audio ? () => ctl.playTurn(turn) : undefined}>
      <span className="vf-who">{who ?? fmtClock(turn.start_s)}</span>
      <div className="vf-said-wrap">
        <p className="vf-said" title={turn.shown && turn.shown !== turn.text ? `Nguyên văn: ${turn.text}` : undefined}>
          <Highlighted text={text} quotes={quotes} />
          {turn.speaking && <span className="vf-caret" aria-hidden />}
          {turn.low && <span className="vf-flag-low">nghe lại</span>}
        </p>
        {captured.length > 0 && (
          <div className="vf-captured" aria-label="Đã ghi vào phiếu">
            {captured.map((c) => {
              const target = ctl.mode === "done" ? ctl.outpatientReviewTarget(c.key) : null;
              const action = target ? (target in ctl.cellValues ? "edit" : ctl.cellReviews.get(target)) : ctl.decisions.get(c.key)?.action;
              const on = ctl.selected === (target ? `outpatient:${target}` : c.key);
              return (
                <button key={c.key} type="button" className={`vf-cap ${on ? "on" : ""} ${action ?? ""}`} title={c.label}
                  onClick={(e) => { e.stopPropagation(); ctl.reveal(c.key); }}>
                  {c.label.split(" (")[0]}
                </button>
              );
            })}
          </div>
        )}
      </div>
    </li>
  );
}

export function Conversation() {
  const ctl = useVisit();
  const scroller = useRef<HTMLDivElement>(null);
  const stick = useRef(true); // follow new turns while the doctor is at the bottom
  const evidence = ctl.evidenceFor(ctl.selected);
  const firstSource = evidence[0]?.segment_id;
  const spoken = ctl.turns.filter((t) => !t.pending).length;
  const byTurn = useMemo(() => entriesByTurn(ctl.fields), [ctl.fields]);

  useLayoutEffect(() => {
    const el = scroller.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  }, [ctl.turns, byTurn]);

  useLayoutEffect(() => {
    if (!firstSource) return;
    scroller.current?.querySelector(`[data-id="${CSS.escape(firstSource)}"]`)?.scrollIntoView({ block: "nearest" });
  }, [firstSource]);

  const idle = ctl.turns.length === 0 && ctl.mode === "idle";
  return (
    <>
      <div className="vf-col-head">
        <h2>Hội thoại</h2>
        <span>{spoken > 0 ? `${spoken} lượt nói · văn bản đã chuẩn hóa` : "nhận dạng tiếng Việt chạy nội viện"}</span>
      </div>
      <div className={`vf-turns-scroll ${idle ? "is-idle" : ""}`} ref={scroller}
        onScroll={(e) => { const el = e.currentTarget; stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80; }}>
        {idle ? <StartCard /> : (
          <ol className="vf-turns">
            {ctl.turns.map((t) => (
              <TurnRow key={t.id} turn={t}
                quotes={evidence.filter((e) => e.segment_id === t.id).map((e) => e.quote)}
                captured={(byTurn.get(t.id) ?? []).map((key) => ({ key, label: ctl.catalog[ctl.fields.get(key)!.f.name]?.label_vi ?? key }))} />
            ))}
          </ol>
        )}
      </div>
    </>
  );
}
