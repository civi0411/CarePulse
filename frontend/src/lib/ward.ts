// Client cho backend/app/presentation/ward_api.py: hồ sơ ca minh họa, phiếu y lệnh, kế hoạch điều dưỡng.
// Không lưu gì xuống trình duyệt: mọi trạng thái nằm ở backend (bộ nhớ, dữ liệu minh họa).
import { ApiError, type CareNote, type Diagnosis } from './api'
import type { RoleKey } from './roles'

const BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '') + '/api/v1/ward'

// known=false: mã không có trong danh mục ICD-10 của kho tri thức, title lấy từ hồ sơ
export type Dx = { icd10: string; primary?: boolean; title: string; known?: boolean }
export type OrderSummary = {
  status: SheetStatus; lines: number; blocked: number; warnings: number
  confirmed: Record<Signer, number>; fullyConfirmed: number
}
// Vai có ô xác nhận trên dòng y lệnh. Điều dưỡng thực hiện y lệnh (mệnh lệnh bắt buộc), không ký duyệt.
export type Signer = 'doctor_order' | 'doctor_drug'
export const SIGNERS: Signer[] = ['doctor_order', 'doctor_drug']
export const signerOf = (r: RoleKey): Signer | null => (r === 'nurse' ? null : r === 'supervisor' ? 'doctor_order' : r)
export type BodySystemInfo = { id: string; label_vi: string; short_vi: string }
export type CaseBodySystem = { primary: BodySystemInfo; secondary: BodySystemInfo[] }
export type CLSBlockSummary = {
  block_id: 'lis_core' | 'microbiology' | 'imaging' | 'functional_endoscopy' | 'bedside'
  title_vi: string; item_count: number; abnormal_count: number; has_data: boolean; ai_highlights: string[]
}
export type UnifiedParaclinicalDTO = {
  blocks: CLSBlockSummary[]
  lis_core: Lab[]
  microbiology: { organism_name: string; specimen: string; colony_count?: string; antibiotic_name?: string; mic_value?: number; mic_unit?: string; interpretation: 'S' | 'I' | 'R'; guideline_standard?: string; mismatch?: boolean; ai_judgment: string }[]
  imaging: { report_id: string; report_title: string; findings: string; impression: string; performer_name?: string; authority_tier?: string; authority_label_vi?: string; snomed_codes?: string[]; data_json?: Record<string, unknown> }[]
  functional_endoscopy: { report_id: string; report_title: string; findings: string; impression: string; recommendation?: string; performer_name?: string; data_json?: Record<string, unknown> }[]
  bedside: { label: string; value: string; status: 'normal' | 'warning' | 'critical'; ai_judgment: string }[]
}
export type CaseHead = {
  id: string; patientId: string; dischargedAt?: string | null; label: string; room: string; bed: string; sex: string; age: number; treatmentDay: number; admittedAt: string
  allergies: string[]; diagnoses: Dx[]; bodySystem?: CaseBodySystem
}
export type CaseListItem = CaseHead & {
  orders: OrderSummary; mode: 'pathway' | 'manual'; plan: 'saved' | 'none'; openRequests: number
  triageAlerts?: string[]; aiLevel?: 'critical' | 'watch' | 'ok'; hasPharmacyException?: boolean
}

export type Vital = { key: string; label: string; value: number; unit: string; ref: string; flag: 'normal' | 'abnormal' }
export type LabFreshness = { weight: number; status: 'FRESH' | 'STALE_BY_AGE' | 'STALE_BY_INTERVENTION'; invalidated_by_mar: string[] }
export type DrugLabInterference = { drug: string; direction: string; is_artifact: boolean; mechanism: string; clinical_action: string; source_id: string }
export type Lab = {
  loinc: string; name: string; value: number; unit: string; min: number | null; max: number | null
  flag: 'high' | 'low' | 'normal'; previous: number | null; note: string
  freshness?: LabFreshness; drug_interferences?: DrugLabInterference[]
}
export type PanelInterpretation = {
  panel_id: string
  panel_name_vi: string
  detected_syndromes: string[]
  severity: 'NORMAL' | 'WARNING' | 'CRITICAL'
  calculations: Record<string, unknown>
  clinical_findings: string[]
  recommended_next_checks: string[]
  source_id?: string
}
export type UnmaskingAlert = { masked_condition: string; masking_drug: string; evidence_summary: string; recommended_action: string; severity: string }
export type DoubleFaultAlert = {
  lab_key: string; drug_name: string; is_artifact: boolean; interference_type: string
  orthogonal_guard_passed: boolean; guard_reason: string; source_id: string
  orthogonal_evi_tests?: { test_name: string; loinc: string; reason: string }[]
}
export type AkiOliguriaAlert = {
  triggered: boolean; stage: string; urine_output_ml_hr: number; ml_per_kg_hr: number
  weight_kg: number; weight_assumed?: boolean; message: string; recommended_actions: string[]
}
export type PrescribingCascadeAlert = {
  cascade_id: string; culprit_drug: string; iatrogenic_manifestation: string
  downstream_order_or_risk: string; root_cause_recommendation: string; severity: string; source_id: string
}
export type EarlyWarningAdvisory = {
  model_id: string; prediction_label: string; probability: number
  shap_top_features: string[]; tier: string; suggested_action: string; display_color: string
}
export type ConformalGateStatus = {
  prediction_set: string[]; abstain_diagnosis: boolean; stratum_used: string
  calibration_n: number; pooled_to_parent: boolean; q_hat: number
  lane1_safety_untouched: boolean; clinician_notice: string
}
export type TransferTrigger = {
  trigger_type: string; target_department: string; urgency: string
  rationale: string; mandatory_orders: string[]
}
export type ClinicalRadar = {
  orphan_anomalies: string[]; unmasking_alerts: UnmaskingAlert[]; double_fault_alerts: DoubleFaultAlert[]
  prescribing_cascades?: PrescribingCascadeAlert[]
  conformal_gate?: ConformalGateStatus | null
  early_warning?: EarlyWarningAdvisory | null
  transfer_recommendation?: TransferTrigger | null
  stale_by_intervention: (LabFreshness & { loinc: string; name: string; value: number; unit: string })[]
  aki_oliguria_alert?: AkiOliguriaAlert | null
  cross_specialty_consult?: {
    mdt_triggered: boolean; trigger_reasons: string[]; conflict_entropy: number
    trade_offs: { conflict_id: string; specialty_a: string; specialty_b: string; conflict_axis: string; reconciled_strategy: string; monitoring_thresholds: string[]; source_id: string }[]
  } | null
}
export type StructuredDiagnosis = {
  primary_condition: { icd10: string; title: string; status: 'CONFIRMED' | 'PROBABLE' | 'SUSPECTED'; status_label_vi: string }
  severity_and_staging: string
  acute_complications: string[]
  comorbidities_and_vn_epidemiology: { comorbidities: string[]; epidemiology_notes: string[] }
  differential_board: {
    active_confirmed: { icd10: string; title: string; status: string; basis: string }[]
    consider_further: { icd10: string; title: string; reason: string }[]
    must_not_miss: { icd10: string; title: string; rule_out: string }[]
  }
  hide_uncalibrated_probability: boolean
}
export type WardFeatureConfig = {
  bedside_device_ledger_enabled: boolean
  high_alert_dual_sign_enforced: boolean
  pharmacy_review_mode?: 'self_governed' | 'exception_queue' | 'dual_sign'
  experimental_rd_enabled?: boolean
}
export type Curb65 = { score: number; items: { code: string; label: string; hit: boolean }[]; sources: string[] }
export type StepDown = { met: boolean; items: { label: string; ok: boolean }[]; sources: string[] }
export type Assessment = { curb65?: Curb65; stepDown?: StepDown }
export type RegimenOptionBrief = {
  option_id: string; strategy_label: string; recommended_orders: Record<string, string>[]
  wisca_coverage_range: number[]; safety_tier: string; clinical_rationale: string
  why_choose_this: string[]; trade_offs_and_risks: string[]
}
export type ProductFlowStepBrief = {
  step_number: number; step_code: string; title_vi: string; gate_id?: string | null
  owner_roles: string[]; status: string; summary_vi: string
}
export type RoleFocusedDirectiveBrief = {
  role: string; role_title_vi: string; primary_gate: string; headline_vi: string
  priority_tasks: string[]; safety_watch_items: string[]; permitted_mutations: string[]
}
export type ClinicalBrief = {
  encounter_id: string; encounter_type: 'inpatient' | 'outpatient' | 'emergency'; is_inpatient: boolean
  care_mode_label: string
  product_flow_steps?: ProductFlowStepBrief[]
  role_directives?: Record<string, RoleFocusedDirectiveBrief>
  department_hub?: { department_id: string; display_name_vi: string; lead_focus: string; nursing_core_protocols: string[] } | null
  disease_clusters?: { cluster_id: string; display_name_vi: string; key_safety_traps: string[]; family_education_focus: string[] }[]
  regimen_options?: RegimenOptionBrief[]
  sbar_handover?: { situation: string; background: string; assessment: string; recommendation: string; pending_tasks: string[] }
  nursing_handover_mar?: {
    care_level: string; vital_signs_summary: string; administered_medications_today: string[]; pending_medications_today: string[]
    invasive_lines: { type: string; site: string; status: string }[]; special_care_alerts: string[]
  } | null
  caregiver_instructions?: {
    title: string; daily_medication_schedule: { time_of_day: string; instructions: string }[]
    dietary_rules: string[]; five_red_flags_go_to_hospital_immediately: string[]
  }
  pk_tail_watch?: {
    drug: string; target_trough: string; current_trough?: string; auc_mic_target?: string
    renal_warning?: string; next_sample_time?: string; status: 'OPTIMAL' | 'WARNING' | 'CRITICAL' | 'MONITORING'
  } | null
  bedside_devices?: {
    device_id: string; device_type: string; label: string; current_reading: string
    connection_status: 'CONNECTED' | 'DISCONNECTED' | 'ALERT'; last_sync: string
  }[]
}
export type CaseRecord = CaseHead & {
  department?: string
  weightKg?: number | null
  external_context?: { scope: string; label_vi: string; external_meds: string[]; comorbidities_count: number }
  chiefComplaint: string; history: string; homeMeds: string[]; nursing: { braden?: number; morse?: number }
  vitals: Vital[]; vitalsSource: string; labs: Lab[]; labsSource: string; assessment: Assessment
  sources: Record<string, SourceBrief>; clinicalBrief?: ClinicalBrief; evidenceBundle?: EvidenceBundle
  cls_blocks?: UnifiedParaclinicalDTO
  panel_interpretations?: PanelInterpretation[]; clinical_radar?: ClinicalRadar
  structured_diagnosis?: StructuredDiagnosis; ward_feature_config?: WardFeatureConfig
  audit_sha256?: string
}

export type RejectedOption = {
  candidate_name: string
  candidate_type: 'drug' | 'route' | 'dose' | 'regimen' | 'diagnostic_hypothesis'
  reason: string
  contraindication_code: string
  trigger_values?: Record<string, unknown>
  source_id: string
  alternative_suggested?: string
}

export type CoverageStatus = {
  pharmacy_gold_covered: boolean
  paraclinical_pending: string[]
  safety_fail_closed: boolean
  fail_closed_reasons: string[]
  stat_break_glass_available: boolean
}

export type HypothesisFalsification = {
  candidate_icd: string
  candidate_name: string
  supporting_evidence: string[]
  refuting_or_missing: string[]
  unexplained_findings: string[]
  falsification_score: number
}

export type FactItem = {
  fact_id: string
  claim: string
  authority_tier: 'TIER_A' | 'TIER_B' | 'TIER_C'
  valid_time?: string
  status: 'confirmed' | 'provisional' | 'refuted'
  source_id: string
  source_ref?: string
}

export type EvidenceBundle = {
  coverage_status: CoverageStatus
  rejected_options: RejectedOption[]
  falsifications: HypothesisFalsification[]
  facts: FactItem[]
  retrieval_mode?: 'NORMAL' | 'DEGRADED' | string
}

export type SheetStatus = 'draft' | 'official' | 'degraded'

export type FiveRights = {
  right_patient: boolean
  right_drug: boolean
  right_dose: boolean
  right_route: boolean
  right_time: boolean
  second_nurse_id?: string | null
  verified_at?: string | null
}

export type NursingTaskItem = {
  task_id: string
  encounter_id: string
  order_id?: string | null
  task_type: 'MEDICATION_ADMINISTRATION' | 'VITAL_SIGNS_MONITORING' | 'BLOOD_DRAW_LAB' | 'BEDSIDE_DEVICE_CARE' | 'CARE_PLAN_INTERVENTION'
  title: string
  description?: string
  scheduled_time: string
  status: 'PENDING' | 'COMPLETED' | 'HELD' | 'CANCELLED'
  requires_double_check: boolean
  double_check_nurse_id?: string | null
  executed_by?: string | null
  executed_at?: string | null
  five_rights?: FiveRights | null
  lock_reason?: string | null
  diff_badge?: 'NEW' | 'MODIFIED' | 'STOPPED' | null
  cancel_reason?: string | null
  held_reason?: string | null
  ysite_alert?: { rule: string; severity: 'HARD_BLOCK_NEONATE' | 'FLUSH_NACL_ADULT'; message: string } | null
  soft_blood_culture_reminder?: string | null
}
export type Finding = { level: 'block' | 'warning' | 'info'; kind: string; severity: string; title: string; text: string; action: string; sources: string[] }
export type Note = { text: string; sources: string[] }
export type Comment = { role: RoleKey; text: string; rev: number; n: number; at: string }
export type LineKind = 'drug' | 'lab' | 'monitor' | 'other'
export type OrderLine = {
  id: string; kind: LineKind; origin: 'ai' | 'doctor' | 'nurse_request'; rev: number
  drug: string; ingredient: string; dose: string; route: string; frequency: string; duration: string; text: string; reason: string
  highAlert: boolean; sources: string[]; dataRead: string[]; notes: Note[]
  safety: { status: 'ok' | 'warning' | 'blocked'; findings: Finding[]; nurseNotes: Note[] }
  confirm: Record<Signer, string | null>; edited: boolean  // mã người dùng đã xác nhận ở từng vai ký
  history: { rev: number; at: string; reason: string; changes: Record<string, { from: string; to: string }> }[]
  comments: Comment[]; removed: boolean; removeReason: string; safetyChanged: boolean
  overridden?: boolean; override_reason?: string; override_note?: string; overridden_by?: string
}
export type SourceBrief = { id: string; title: string; ref?: string; issuer?: string; year?: number; scope?: string; access?: string; known: boolean }
export type NurseRequest = { id: string; text: string; status: 'open' | 'accepted' | 'dismissed'; at: string; lineId: string | null; authority: Authority }
export type Sheet = {
  caseId: string; version: number; status: SheetStatus; mode: 'pathway' | 'manual'; degradedReason: string
  pathway: { id: string; title: string; day: number; phase: string; goals: string[]; sources: string[] } | null
  lines: OrderLine[]; homeMedsOutside: string[]; officialAt: string | null; wasOfficial: boolean; assessment: Assessment
  summary: OrderSummary; requests: NurseRequest[]; sources: Record<string, SourceBrief>
  stat_break_the_glass?: boolean; is_outpatient?: boolean; post_audit_tickets?: Record<string, unknown>[]
  safety_version?: number; operating_mode?: string
  evidenceBundle?: EvidenceBundle; audit_sha256?: string
}
export type LineFields = Pick<OrderLine, 'kind' | 'drug' | 'dose' | 'route' | 'frequency' | 'duration' | 'text' | 'reason'>

export type Authority = { authority: 'AUTONOMOUS' | 'ORDER_REQUIRED'; matched: string[] }
export type PlanItem = {
  id: string; code: string; name: string; nameEn: string; evidence: string
  noc: { code: string; name: string; target: number; time: string }[]
  nic: { code: string; name: string; acts: { text: string; custom: boolean }[] }[]
}
export type Plan = { diagnoses: PlanItem[]; custom: string[]; reviewed: boolean; version: number; savedAt: string; orderVersion: number }
export type CarePlanState = {
  locked: boolean; lockReason: string; plan: Plan | null; stale: boolean; approval: string
  suggestions: { facts: { label: string; risk: boolean }[]; diagnoses: Diagnosis[]; contexts: string[]
    fromOrders: { lineId: string; order: string; text: string; sources: string[] }[]; sources: string[] } | null
  requests: NurseRequest[]; comments: { role: RoleKey; text: string; at: string; planVersion: number | null }[]
  moved?: string[]
}
// Lịch sử thao tác (PRD F10): sự kiện từ Event Store chỉ ghi thêm. Payload chỉ có mã, số đếm, trạng thái.
export type ActivityEvent = { id: string; at: string; type: string; aggregate: string; actorRole: string; payload: Record<string, unknown> }

// Cây kế hoạch chăm sóc CP03 (/api/v1/care-plans): tham khảo, chưa đối chiếu với sách
export type Cp03Procedure = { id: string; ten: string; chuyen_khoa: string; so_hoa: string; thu_muc: string; trang_tu: string; trang_den: string; tai_lieu: string }
export type Cp03Tree = {
  quy_trinh: Cp03Procedure; chan_doan_count: number
  chan_doan: { id: string; ten_chan_doan: string; lien_quan: string; ma_nanda: string; ten_nanda_en: string; trang: string
    muc_tieu: { id: string; muc_tieu: string; trang: string
      nhom_can_thiep: { id: string; ten_nhom: string; ma_nic: string; hanh_dong: { id: string; hanh_dong: string; ly_do: string; trang: string }[] }[]
      luong_gia: { id: string; ket_qua: string; ma_noc: string; trang: string }[] }[] }[]
}

export type PlanPayload = {
  diagnoses: { id: string; evidence?: string; noc: { code: string; target: number; time: string }[]; nic: { code: string; acts: string[] }[] }[]
  custom: string[]; reviewed: boolean
}

// Vai đang thao tác chỉ dùng để chọn token. Backend lấy danh tính và vai từ token đã ký, không từ body.
// Token cấp bằng scripts/security/issue_dev_token.py, đặt trong frontend/.env.local (VITE_WARD_TOKEN_<VAI>),
// chỉ dùng khi SSO chưa liên kết; giữ trong bộ nhớ trang, không lưu xuống trình duyệt.
let actingRole: RoleKey = 'supervisor'
export const getActingRole = () => actingRole
export const setActingRole = (role: RoleKey) => { actingRole = role }
const tokenFor = (role: RoleKey, path?: string): string | undefined => {
  if (role === 'supervisor') {
    const p = path || ''
    if (p.includes('/exceptions') || p.includes('/pharmacist')) return import.meta.env.VITE_WARD_TOKEN_DOCTOR_DRUG
    if (p.includes('/vitals') || p.includes('/tasks/') || p.endsWith('/careplan') || p.endsWith('/requests')) {
      return import.meta.env.VITE_WARD_TOKEN_NURSE || import.meta.env.VITE_WARD_TOKEN_DOCTOR_ORDER
    }
    return import.meta.env.VITE_WARD_TOKEN_DOCTOR_ORDER
  }
  return import.meta.env[`VITE_WARD_TOKEN_${role.toUpperCase()}`]
}
// Token của vai đang thao tác (nếu có), dùng chung cho mọi API cần biết vai
export const setAuth = (headers: Headers, path?: string) => {
  const t = tokenFor(actingRole, path)
  if (t) headers.set('Authorization', `Bearer ${t}`)
}

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (init.body) headers.set('Content-Type', 'application/json')
  setAuth(headers, `${init.method || 'GET'}:${path}`)
  const res = await fetch(`${BASE}${path}`, { ...init, headers, cache: 'no-store', credentials: 'omit' })
  if (!res.ok) {
    const detail = await res.json().then((j) => (typeof j.detail === 'string' ? j.detail : 'Yêu cầu không hợp lệ')).catch(() => res.statusText)
    throw new ApiError(res.status, detail)
  }
  return res.json() as Promise<T>
}
const post = <T,>(path: string, body: unknown) => call<T>(path, { method: 'POST', body: JSON.stringify(body) })
const p = (cid: string) => `/patients/${encodeURIComponent(cid)}`

export type ClsEventRequest = {
  tier: 'TIER_A_CERTIFIED' | 'TIER_B_PRELIMINARY' | 'TIER_C_AI_MODEL'
  modality: 'blood_lab' | 'microbiology_ast' | 'imaging' | 'ecg' | 'pathology' | 'bedside'
  code: string
  name: string
  value?: number
  unit?: string
  text_value?: string
  data_payload?: Record<string, unknown>
  status?: 'final' | 'preliminary' | 'corrected' | 'retracted'
  supersedes_fact_id?: string
}

export type ClsTriggerResult = {
  encounter_id: string
  event_id: string
  processed_at: string
  status: 'SUCCESS_COMMITTED' | 'PENDING_CLINICIAN_CONFIRM' | 'BLOCKED_BY_SAFETY' | 'RETRACTED_STALE'
  diagnosis_diff?: {
    action: string
    target_department?: string
    reason?: string
    confidence?: number
  }
  order_diffs: {
    action: string
    drug: string
    proposed_change?: string
    reason?: string
    confidence_level?: string
  }[]
  safety_alerts: {
    level?: string
    title?: string
    message?: string
  }[]
  nursing_mar_diffs?: {
    instruction_type: string
    reason?: string
    target_tasks?: string[]
  }[]
  toast_notification?: string
}

export const ward = {
  patients: () => call<CaseListItem[]>('/patients'),
  record: (cid: string) => call<CaseRecord>(p(cid)),
  orders: (cid: string) => call<Sheet>(`${p(cid)}/orders`),
  addLine: (cid: string, line: LineFields, expected_version?: number) =>
    post<Sheet>(`${p(cid)}/orders/lines`, { line, expected_version }),
  editLine: (cid: string, lid: string, changes: Partial<LineFields>, reason: string, expected_version?: number) =>
    post<Sheet>(`${p(cid)}/orders/lines/${lid}/edit`, { changes, reason, expected_version }),
  removeLine: (cid: string, lid: string, reason: string, expected_version?: number) =>
    post<Sheet>(`${p(cid)}/orders/lines/${lid}/remove`, { reason, expected_version }),
  confirm: (cid: string, lid: string, value = true, expected_version?: number) =>
    post<Sheet>(`${p(cid)}/orders/lines/${lid}/confirm`, { value, expected_version }),
  comment: (cid: string, lid: string, text: string) => post<Sheet>(`${p(cid)}/orders/lines/${lid}/comment`, { text }),
  statBreakTheGlass: (cid: string, reason: string, expected_version?: number) =>
    post<Sheet>(`${p(cid)}/orders/stat-break-the-glass`, { reason, expected_version }),
  fhir: (cid: string) => call<Record<string, unknown>>(`${p(cid)}/orders/export/fhir`),
  printed: (cid: string) => post<{ ok: boolean }>(`${p(cid)}/orders/export/print`, {}),
  careplan: (cid: string) => call<CarePlanState>(`${p(cid)}/careplan`),
  savePlan: (cid: string, plan: PlanPayload) => post<CarePlanState>(`${p(cid)}/careplan`, { plan }),
  commentPlan: (cid: string, text: string) => post<CarePlanState>(`${p(cid)}/careplan/comment`, { text }),
  request: (cid: string, text: string) => post<CarePlanState>(`${p(cid)}/requests`, { text }),
  resolve: (cid: string, rid: string, accept: boolean) => post<Sheet>(`${p(cid)}/requests/${rid}/resolve`, { accept }),
  classify: (text: string) => post<Authority>('/classify', { text }),
  viewed: (cid: string) => post<{ ok: boolean }>(`${p(cid)}/viewed`, {}),
  activity: (cid: string) => call<ActivityEvent[]>(`${p(cid)}/activity`),
  tasks: (cid: string) => call<NursingTaskItem[]>(`${p(cid)}/tasks`),
  completeTask: (cid: string, tid: string, fiveRights?: FiveRights, secondNurseId?: string, expected_version?: number) =>
    post<NursingTaskItem>(`${p(cid)}/tasks/${tid}/complete`, { five_rights: fiveRights, second_nurse_id: secondNurseId, expected_version }),
  holdTask: (cid: string, tid: string, reason: string, expected_version?: number) =>
    post<NursingTaskItem>(`${p(cid)}/tasks/${tid}/hold`, { reason, expected_version }),
  overrideHardStop: (cid: string, lid: string, reason_code: string, note = '', expected_safety_version?: number) =>
    post<Sheet>(`${p(cid)}/orders/${lid}/override`, { reason_code, note, expected_safety_version }),
  updateDiagnosis: (cid: string, icd10: string, title: string, reason = '', comorbidities?: string[]) =>
    post<{ ok: boolean; sheet: Sheet }>(`${p(cid)}/diagnosis`, { icd10, title, reason, comorbidities }),
  applyRegimen: (cid: string, option_id: string) =>
    post<Sheet>(`${p(cid)}/orders/apply-regimen`, { option_id }),
  confirmAllSafe: (cid: string, dwell_time_ms: number, expected_version?: number, expected_safety_version?: number) =>
    post<{ sheet: Sheet; confirmed_count: number; confirmed_items: string[]; skipped_count: number; dwell_time_ms: number }>(
      `${p(cid)}/orders/confirm-all-safe`,
      { dwell_time_ms, expected_version, expected_safety_version },
    ),
  recordVitals: (cid: string, body: { temp?: number; hr?: number; sbp?: number; dbp?: number; rr?: number; spo2?: number; urine_output_ml_hr?: number; weight_kg?: number }) =>
    post<{ record: CaseRecord; aki_alert: AkiOliguriaAlert | null }>(`${p(cid)}/vitals`, body),
  sendFeedback: (cid: string, body: { target_type: 'regimen' | 'diagnosis' | 'step_down' | 'care_note' | 'panel'; target_id: string; rating: 'up' | 'down'; note?: string }) =>
    post<{ ok: boolean; feedback_id: string; gate_id: string; action: string }>(`${p(cid)}/feedback`, body),
  note: (cid: string) => call<{ note: CareNote; headline: string }>(`${p(cid)}/note`),
  postClsEvent: (cid: string, event: ClsEventRequest) => post<ClsTriggerResult>(`${p(cid)}/cls-event`, event),
  discharge: (cid: string) => post<{ ok: boolean; encounter_id: string; ttl_hours: number }>(`${p(cid)}/discharge`, {}),
  transfer: (cid: string, to_department: string, reason: string) =>
    post<{ record: CaseRecord; from_department: string; to_department: string; sbar: Record<string, unknown> }>(`${p(cid)}/transfer`, { to_department, reason }),
  killSwitches: () => call<{ switches: Record<string, boolean | { enabled: boolean; raw_state?: boolean; description?: string }>; audit_trail: { timestamp: string; action: string; feature_name: string; updated_by: string; reason: string }[] }>('/governance/kill-switches'),
  setKillSwitch: (feature_name: string, enabled: boolean, reason?: string) =>
    post<{ ok: boolean; feature_name: string; enabled: boolean; changed: boolean }>(`/governance/kill-switches/${feature_name}`, { enabled, reason }),
  reset: () => post<{ ok: boolean }>('/reset', {}),
}

export const STATUS_LABEL: Record<SheetStatus, string> = { draft: 'Bản nháp', official: 'Chính thức', degraded: 'Bác sĩ tự kê' }
export const KIND_LABEL: Record<LineKind, string> = { drug: 'Thuốc', lab: 'Xét nghiệm', monitor: 'Theo dõi', other: 'Khác' }

// Cây NANDA-I · NOC · NIC của CP03 (backend/app/presentation/api_v1/routers/care_plans_router.py)
const CP_BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '') + '/api/v1/care-plans'
async function cp<T>(path: string): Promise<T> {
  const res = await fetch(`${CP_BASE}${path}`, { cache: 'no-store', credentials: 'omit' })
  if (!res.ok) throw new ApiError(res.status, 'Không tải được quy trình CP03')
  return res.json() as Promise<T>
}
export const cp03 = {
  list: () => cp<{ procedures: Cp03Procedure[] }>('').then((r) => r.procedures.filter((x) => x.so_hoa !== 'chua' && x.thu_muc)),
  tree: (id: string) => cp<Cp03Tree>(`/${encodeURIComponent(id)}`),
}
// Gợi ý quy trình CP03 gần nhất theo mã ICD-10 chính. Điều dưỡng tự chọn lại nếu không phù hợp.
export const CP03_BY_ICD: Record<string, string> = { 'J44.1': 'qt01', 'I50.9': 'qt03', 'I21.9': 'qt03', 'I20.0': 'qt04' }
