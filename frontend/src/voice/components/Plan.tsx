import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { api } from "../api";
import { useVisit } from "../context";
import { buildIntakeBundle } from "../safety";
import type { Action, RagTrace, SafetyReview, SafetyVerdict, Suggestion } from "../types";
import { ReviewActions } from "./FieldEntry";

const SECTION_VI: Record<string, string> = {
  working_diagnosis: "Chẩn đoán làm việc",
  treatment_goals: "Mục tiêu",
  non_pharmacological: "Điều trị không dùng thuốc",
  medication: "Thuốc",
  procedure_indication: "Can thiệp",
  investigations: "Xét nghiệm và thăm dò",
  follow_up: "Theo dõi",
  patient_instructions: "Lời dặn và giáo dục sức khỏe",
};
const TARGET_OUTCOME_VI: Record<string, string> = {
  missing_data: "Thiếu dữ kiện đã duyệt để tìm nguồn",
  no_source: "Chưa truy xuất được đoạn nguồn phù hợp",
  omitted: "Mô hình bỏ qua ô này",
  rejected: "Gợi ý bị loại khi kiểm tra",
  unavailable: "Chưa chạy được bước tạo gợi ý",
};
const VERDICT: Record<SafetyVerdict, { tone: string; label: string }> = {
  BLOCKED: { tone: "crit", label: "ĐÃ LOẠI · lưới an toàn chặn cứng" },
  CAUTION: { tone: "warn", label: "THẬN TRỌNG · cần theo dõi" },
  INSUFFICIENT_DATA: { tone: "warn", label: "THIẾU DỮ LIỆU · không chấm xanh" },
  OK: { tone: "ok", label: "KHÔNG PHÁT HIỆN CẢNH BÁO" },
  NO_DRUG: { tone: "", label: "" },
};
const LAYER_VI: Record<string, string> = {
  DDI: "Tương tác", RENAL: "Thận", HEPATIC: "Gan", ALLERGY: "Dị ứng", PREGNANCY: "Thai kỳ", IV_YSITE: "Tương kỵ", BHYT: "BHYT",
};

type Safety = { status: "idle" | "loading" | "ready" | "error"; review: SafetyReview | null; error: string; key: string };

/** Asks CarePulse lane 1 to check the approved record + every proposal whenever the plan or the reviewed record changes. */
function useSafetyReview(): Safety {
  const ctl = useVisit();
  const bundle = buildIntakeBundle(ctl);
  const key = bundle ? JSON.stringify(bundle) : "";
  const [state, setState] = useState<Safety>({ status: "idle", review: null, error: "", key: "" });
  useEffect(() => {
    if (!bundle) return;
    let alive = true;
    setState((s) => ({ ...s, status: "loading", key }));
    api.intakeReview(bundle)
      .then((review) => { if (alive) setState({ status: "ready", review, error: "", key }); })
      .catch((e: Error) => { if (alive) setState({ status: "error", review: null, error: e.message, key }); });
    return () => { alive = false; };
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  return state.key === key ? state : { status: bundle ? "loading" : "idle", review: null, error: "", key };
}

export function Plan() {
  const ctl = useVisit();
  const panel = useRef<HTMLDivElement>(null);
  const safety = useSafetyReview();
  const sections = ctl.plan?.sections ?? [];
  const trace = ctl.plan?.trace;
  const firstReason = sections[0]?.reason;
  const sharedReason = firstReason && sections.every((s) => s.status === "insufficient_data" && s.reason === firstReason && !s.items.length)
    ? firstReason : null;

  useLayoutEffect(() => { panel.current?.scrollIntoView({ block: "start" }); }, [ctl.plan?.run_id]);

  return (
    <section className="vf-plan" ref={panel} aria-label="Gợi ý điều trị">
      <div className="vf-plan-head">
        <div>
          <h2>Kế hoạch điều trị & chăm sóc · gợi ý theo từng mục</h2>
          <p>Gợi ý từ hồ sơ đã duyệt, kèm thẻ phanh an toàn của CarePulse. Bác sĩ nhận, sửa hoặc bỏ từng ý (Cổng B).</p>
        </div>
        <SafetyStatus safety={safety} />
      </div>
      {safety.review && <Coverage review={safety.review} />}
      {ctl.stalePlan && <p className="vf-alert warn" role="status">Hồ sơ đã đổi. Bấm “Chốt hồ sơ & đề xuất điều trị” để cập nhật gợi ý và soát lại an toàn.</p>}
      {sharedReason && !ctl.stalePlan && <p className="vf-alert info" role="status">{sharedReason}</p>}
      {!sharedReason && (
        <div className="vf-plan-grid">
          {sections.map((section) => (
            <div key={section.section} className="vf-plan-section">
              <h3>{SECTION_VI[section.section] ?? section.section}</h3>
              {section.reason && <p className="vf-fine">{section.reason}</p>}
              {trace && !section.reason && !ctl.stalePlan && <TargetStatuses trace={trace} names={section.targets} />}
              {section.items.map((item) => <PlanItem key={item.id} item={item} section={section.section} safety={safety} />)}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

function SafetyStatus({ safety }: { safety: Safety }) {
  if (safety.status === "loading") return <span className="vf-badge sky">Đang soát an toàn Làn 1…</span>;
  if (safety.status === "error") return <span className="vf-badge crit" title={safety.error}>Chưa soát được an toàn · gợi ý thuốc tạm khóa</span>;
  if (!safety.review) return null;
  return <span className="vf-badge ok">SafetyReview v1 · {safety.review.elapsed_ms} ms · {safety.review.ruleset_version} · 0% LLM</span>;
}

function Coverage({ review }: { review: SafetyReview }) {
  return (
    <div className={`vf-coverage ${review.coverage.status === "OK" ? "ok" : "warn"}`}>
      <b>Độ phủ dữ liệu:</b>
      {review.coverage.status === "OK" ? <span>✓ Dị ứng · ✓ Thuốc đang dùng · ✓ eGFR</span>
        : review.coverage.missing.map((m) => <span key={m}>○ {m}</span>)}
      {review.active_medications.length > 0 && <span>Thuốc đang dùng đã chuẩn hóa: {review.active_medications.join(", ")}</span>}
    </div>
  );
}

function TargetStatuses({ trace, names }: { trace: RagTrace; names: readonly string[] }) {
  const rows = names.flatMap((name) => {
    const outcome = trace.target_outcomes?.[name];
    return !outcome || outcome === "accepted" ? [] : [{ name, message: TARGET_OUTCOME_VI[outcome] ?? outcome }];
  });
  if (!rows.length) return null;
  return <ul className="vf-fine">{rows.map(({ name, message }) => <li key={name}>{message}</li>)}</ul>;
}

function PlanItem({ item, section, safety }: { item: Suggestion; section: string; safety: Safety }) {
  const ctl = useVisit();
  const decision = ctl.planDecisions.get(item.id);
  const [edit, setEdit] = useState(false);
  const [text, setText] = useState("");
  const slots = ctl.outpatientCatalog?.forms.flatMap((form) => form.groups.flatMap((g) => g.fields)) ?? [];
  const label = slots.find((slot) => slot.name === item.target)?.label;
  const sourceLabels = item.field_ids.map((id) => {
    const name = id.split(":")[0];
    return ctl.catalog[name]?.label_vi ?? slots.find((slot) => slot.name === name)?.label ?? name;
  });
  const review = safety.review?.proposals.find((p) => p.suggestion_id === item.id);
  const verdict = review?.verdict;
  const drugSection = section === "medication";
  // Fail-closed: a drug proposal cannot be accepted while the safety review is missing, and never when blocked.
  const unchecked = drugSection && safety.status !== "ready";
  const blocked = verdict === "BLOCKED";
  const allow: Action[] = blocked || unchecked ? ["reject"] : ["accept", "edit", "reject"];
  const v = verdict ? VERDICT[verdict] : null;

  return (
    <article className={`vf-plan-item ${blocked ? "blocked" : ""}`}>
      <div className="vf-row between">
        <span className="vf-target">→ {label ?? item.target}</span>
        {item.demo && <span className="vf-badge violet">Mô phỏng · cần bác sĩ duyệt</span>}
      </div>
      <p className={blocked ? "struck" : ""}>{item.text}</p>
      {unchecked && <div className="vf-brake warn"><b>CHƯA SOÁT AN TOÀN</b> Gợi ý thuốc tạm khóa cho tới khi lưới an toàn CarePulse trả kết quả.</div>}
      {v && v.label && (
        <div className={`vf-brake ${v.tone}`}>
          <b>{v.label}{review!.drugs.length ? ` · ${review!.drugs.join(", ")}` : ""}</b>
          {review!.alerts.slice(0, 4).map((a, i) => (
            <div key={i} className="vf-alert-line">
              <span className={`vf-sev ${a.severity === "CRITICAL" ? "crit" : "warn"}`}>{LAYER_VI[a.layer] ?? a.layer}</span>
              <span>{a.message_vi}{a.detail_vi ? ` — ${a.detail_vi.slice(0, 220)}` : ""}</span>
              <span className="vf-src">nguồn: {a.source_id}</span>
            </div>
          ))}
          {verdict === "INSUFFICIENT_DATA" && <div className="vf-alert-line"><span>Thiếu: {safety.review?.coverage.missing.join("; ")}</span></div>}
          {blocked && <div className="vf-fine">Cảnh báo nguy kịch là bất biến: AI không được hạ mức hay ghi đè. Bác sĩ chỉ có thể bỏ gợi ý này.</div>}
        </div>
      )}
      <details className="vf-details">
        <summary>Căn cứ</summary>
        <p>{item.rationale}</p>
        <p>Dữ kiện hồ sơ: {sourceLabels.join(", ")}</p>
        <p>{item.citation.source_url?.startsWith("https://")
          ? <a href={item.citation.source_url} target="_blank" rel="noreferrer">{item.citation.title}</a>
          : item.citation.title} · {item.citation.version}</p>
        <blockquote>{item.citation.excerpt}</blockquote>
      </details>
      {decision && <p className={`vf-decided ${decision.action}`}>{decision.action === "reject" ? "✕ Bác sĩ bỏ" : decision.action === "edit" ? `✎ Bác sĩ sửa: ${decision.text}` : "✓ Bác sĩ nhận"}</p>}
      {edit ? (
        <form className="vf-col" onSubmit={(e) => {
          e.preventDefault();
          if (!text.trim()) return;
          ctl.decidePlan({ suggestion_id: item.id, action: "edit", text: text.trim() });
          setEdit(false);
        }}>
          <textarea className="vf-input" aria-label="Nội dung bác sĩ sửa" required maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} />
          <div className="vf-row">
            <button type="submit" className="vf-btn primary" disabled={ctl.stalePlan || ctl.outpatientBusy}>Lưu</button>
            <button type="button" className="vf-btn" onClick={() => setEdit(false)}>Hủy</button>
          </div>
        </form>
      ) : (
        <ReviewActions selected={decision?.action} disabled={ctl.stalePlan || ctl.outpatientBusy} allow={allow}
          onAction={(action) => (action === "edit" ? (setText(decision?.text ?? item.text), setEdit(true)) : ctl.decidePlan({ suggestion_id: item.id, action }))} />
      )}
    </article>
  );
}
