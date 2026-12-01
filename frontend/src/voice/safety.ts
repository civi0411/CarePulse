/* ClinLoop safety bridge: clinician-approved VoiceForm record → CarePulse lane-1 safety review.
 *
 * Only values the doctor accepted, edited or entered are sent (gate A: nothing unreviewed crosses to CarePulse).
 * Tri-state is honest: an allergy or home-medication question that was not asked/reviewed stays "unknown", never "none".
 * No transcript text is sent — only the reviewed values and the proposal texts that need a drug check. */
import type { VisitController } from "./lib/visit";
import type { ApprovedIntakeBundle, CellValue, MedicationRow, Status, TriState, Value } from "./types";

type Approved = { value: CellValue | Value; status?: Status };

/** The value the clinician approved for a field (outpatient cell or 53-field entry), or undefined. */
export function approvedValue(ctl: VisitController, name: string): Approved | undefined {
  if (name in ctl.cellValues) return { value: ctl.cellValues[name] };
  if (ctl.cellReviews.get(name) === "accept") {
    const candidate = ctl.outpatientDraft?.candidates[name];
    if (candidate) return { value: candidate.value };
  }
  const key = `${name}#1`;
  const entry = ctl.fields.get(key);
  const decision = ctl.decisions.get(key);
  if (!entry || !decision || decision.editing) return undefined;
  if (decision.action === "accept") return { value: entry.f.value, status: entry.f.status };
  if (decision.action === "edit") return { value: decision.value ?? null, status: decision.status };
  return undefined;
}

const asText = (v: CellValue | Value | undefined) =>
  v === null || v === undefined ? "" : Array.isArray(v) ? v.map((x) => (typeof x === "string" ? x : x.name ?? "")).join("; ") : String(v);

const asNumber = (a: Approved | undefined) => {
  if (!a || a.status === "not_assessed") return null;
  const n = Number(String(a.value ?? "").replace(",", "."));
  return Number.isFinite(n) && String(a.value ?? "").trim() !== "" ? n : null;
};

const splitList = (text: string) =>
  text.split(/[;,\n]|\svà\s/).map((s) => s.trim()).filter((s) => s && !/^(không|chưa ghi nhận|không rõ)$/i.test(s));

function triState(choice: Approved | undefined, freeText: Approved | undefined): TriState {
  const c = asText(choice?.value);
  if (c === "Có") return "present";
  if (c === "Không") return "none_confirmed";
  if (freeText) {
    if (freeText.status === "negative" || /^không\b/i.test(asText(freeText.value))) return "none_confirmed";
    if (asText(freeText.value)) return "present";
  }
  return "unknown";
}

/** Build the ApprovedIntakeBundle v1 for the current plan; null when there is nothing to check yet. */
export function buildIntakeBundle(ctl: VisitController): ApprovedIntakeBundle | null {
  const plan = ctl.plan;
  if (!plan || ctl.stalePlan) return null;
  const allergyChoice = approvedValue(ctl, "allergy_status");
  const allergyText = approvedValue(ctl, "allergies");
  const medChoice = approvedValue(ctl, "home_medication_status");
  const medText = approvedValue(ctl, "current_medications");
  const homeRows = approvedValue(ctl, "home_medications");

  const allergies = [...splitList(asText(approvedValue(ctl, "allergens")?.value)), ...splitList(asText(allergyText?.value))];
  const medications = [
    ...(Array.isArray(homeRows?.value) ? (homeRows!.value as MedicationRow[]).map((r) => [r.name, r.strength].filter(Boolean).join(" ")) : []),
    ...splitList(asText(medText?.value)),
  ].filter(Boolean);

  return {
    schema_version: "1.0",
    case_ref: ctl.caseId,
    specialty: "NEURO_SPINE_OPD",
    egfr: asNumber(approvedValue(ctl, "egfr")),
    weight_kg: asNumber(approvedValue(ctl, "weight_kg")),
    age_years: asNumber(approvedValue(ctl, "age_years")),
    allergy_status: triState(allergyChoice, allergyText),
    allergies: [...new Set(allergies)],
    medication_status: medications.length ? "present" : triState(medChoice, medText),
    medications: [...new Set(medications)],
    proposals: plan.sections.flatMap((s) => s.items.map((item) => ({ suggestion_id: item.id, section: s.section, text: item.text }))),
  };
}
