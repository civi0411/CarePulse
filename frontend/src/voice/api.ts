/* VoiceForm API client (ported from AITC--VINMEC-V2T frontend/src/api.ts) + the CarePulse safety bridge.
 *
 * The VoiceForm backend lives in `voiceform/` of this repo and runs as its own service (`make voice`). In development Vite proxies `/vf/*` to it (default http://127.0.0.1:8090,
 * env `VITE_V2T_URL`) and strips the prefix, so the browser stays same-origin. In production the reverse proxy must
 * route `/vf/` the same way. Only the base path differs from the source client. */
import { setAuth } from "../lib/ward";
import type {
  ApprovedIntakeBundle, DictationResult, ExportResponse, FieldSpec, FormDraft, Health, OutpatientCatalog, OutpatientDraft,
  ReviewDecision, ReviewedVisit, SafetyReview, Sample, Segment, SuggestionDecision, SuggestionRun, Transcript,
} from "./types";

const V2T = "/vf";

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  setAuth(headers);
  const r = await fetch(path, { ...init, headers });
  let body: unknown = null;
  try {
    body = await r.json();
  } catch {
    /* non-JSON error page */
  }
  if (!r.ok) {
    let msg = (body as { detail?: unknown } | null)?.detail;
    if (Array.isArray(msg)) msg = msg.map((d: { msg?: string }) => d.msg).join("; ");
    throw new Error(typeof msg === "string" && msg ? msg : `HTTP ${r.status}`);
  }
  return body as T;
}

const postJson = <T>(path: string, body: unknown) =>
  call<T>(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const api = {
  health: () => call<Health>(`${V2T}/health/ready`),
  catalog: () => call<FieldSpec[]>(`${V2T}/v2t/v1/catalog`),
  samples: () => call<Sample[]>(`${V2T}/v2t/v1/samples`).catch(() => [] as Sample[]),
  outpatientCatalog: () => call<OutpatientCatalog>(`${V2T}/v2t/v2/outpatient/catalog`),
  outpatientDraft: ({ draft, transcript }: DictationResult) =>
    postJson<OutpatientDraft>(`${V2T}/v2t/v2/outpatient/drafts`, { draft, transcript }),
  suggestions: (visit: ReviewedVisit) => postJson<SuggestionRun>(`${V2T}/v2t/v2/outpatient/suggestions`, visit),
  exportOutpatient: (visit: ReviewedVisit, plan?: { revision: string; run_id: string; decisions: SuggestionDecision[] }) =>
    postJson<ExportResponse>(`${V2T}/v2t/v2/outpatient/exports`, { ...visit, plan }),

  /** ASR only, one chunk of a live visit or a whole uploaded file. */
  transcribe(caseId: string, dictationId: string, audio: Blob, filename: string) {
    const fd = new FormData();
    fd.append("case_id", caseId);
    fd.append("dictation_id", dictationId);
    fd.append("audio", audio, filename);
    return call<Transcript>(`${V2T}/v2t/v1/transcriptions`, { method: "POST", body: fd });
  },

  /** Normalize → extract → validate the whole (growing) raw transcript. */
  extract(caseId: string, dictationId: string, asrModel: string, segments: Segment[]) {
    return postJson<DictationResult>(`${V2T}/v2t/v1/dictations/transcript`, {
      case_id: caseId,
      transcript: { dictation_id: dictationId, asr_model: asrModel, segments },
    });
  },

  exportForm(draft: FormDraft, verifiedBy: string, decisions: ReviewDecision[], elapsedS: number) {
    return postJson<ExportResponse>(`${V2T}/v2t/v1/exports`, {
      draft,
      review: { verified_by: verifiedBy, decisions },
      elapsed_s: elapsedS,
    });
  },

  /** CarePulse lane 1 (0% LLM): safety review of the clinician-approved record and the treatment proposals. */
  intakeReview: (bundle: ApprovedIntakeBundle) => postJson<SafetyReview>("/api/v1/collab/intake-review", bundle),
};
