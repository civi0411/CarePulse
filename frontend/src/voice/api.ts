/* Unified CarePulse Speech Intake API Client + ClinLoop Safety Bridge. */
import { UnifiedHttpClient, httpRoot } from '../infrastructure/http/httpClient'
import type {
  ApprovedIntakeBundle, DictationResult, ExportResponse, FieldSpec, FormDraft, Health, OutpatientCatalog, OutpatientDraft,
  ReviewDecision, ReviewedVisit, SafetyReview, Sample, Segment, SuggestionDecision, SuggestionRun, Transcript,
} from './types'

const speechHttp = new UnifiedHttpClient('/api/v1/speech')

export const api = {
  health: () => speechHttp.get<Health>('/health'),
  catalog: () => speechHttp.get<FieldSpec[]>('/catalog'),
  samples: () => speechHttp.get<Sample[]>('/samples').catch(() => [] as Sample[]),
  outpatientCatalog: () => speechHttp.get<OutpatientCatalog>('/outpatient/catalog'),
  outpatientDraft: ({ draft, transcript }: DictationResult) =>
    speechHttp.postJson<OutpatientDraft>('/outpatient/drafts', { draft, transcript }),
  suggestions: (visit: ReviewedVisit) => speechHttp.postJson<SuggestionRun>('/outpatient/suggestions', visit),
  exportOutpatient: (visit: ReviewedVisit, plan?: { revision: string; run_id: string; decisions: SuggestionDecision[] }) =>
    speechHttp.postJson<ExportResponse>('/outpatient/exports', { ...visit, plan }),

  /** ASR only, one chunk of a live visit or a whole uploaded file. */
  transcribe(caseId: string, dictationId: string, audio: Blob, filename: string) {
    const fd = new FormData()
    fd.append('case_id', caseId)
    fd.append('dictation_id', dictationId)
    fd.append('audio', audio, filename)
    return speechHttp.postForm<Transcript>('/transcriptions', fd)
  },

  /** Normalize -> extract -> validate the whole (growing) raw transcript. */
  extract(caseId: string, dictationId: string, asrModel: string, segments: Segment[]) {
    return speechHttp.postJson<DictationResult>('/dictations/transcript', {
      case_id: caseId,
      transcript: { dictation_id: dictationId, asr_model: asrModel, segments },
    })
  },

  exportForm(draft: FormDraft, verifiedBy: string, decisions: ReviewDecision[], elapsedS: number) {
    return speechHttp.postJson<ExportResponse>('/exports', {
      draft,
      review: { verified_by: verifiedBy, decisions },
      elapsed_s: elapsedS,
    })
  },

  /** CarePulse lane 1 (0% LLM): safety review of the clinician-approved record and the treatment proposals. */
  intakeReview: (bundle: ApprovedIntakeBundle) =>
    httpRoot.postJson<SafetyReview>('/api/v1/collab/intake-review', bundle),
}
