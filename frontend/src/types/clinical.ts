export type UserRole = 'DOCTOR' | 'NURSE' | 'SYSTEM'

export type TriageLevel = 'P1_CRITICAL' | 'P2_URGENT' | 'P3_STANDARD' | 'P4_NON_URGENT'

export type ClinicalStageId =
  | 'intake'
  | 'workup'
  | 'results'
  | 'diagnosis'
  | 'orders'
  | 'care'
  | 'discharge'

export interface AllergyItem {
  id: string
  allergen: string
  reaction: string
  severity: 'mild' | 'moderate' | 'severe'
}

export interface Patient {
  pid: string
  fullName: string
  dob: string
  age: number
  gender: 'Nam' | 'Nữ'
  phone: string
  address: string
  nationalId: string
  insuranceId: string
  allergies: AllergyItem[]
  chronicConditions: string[]
  currentMedications: string[]
  admissionDate: string
  department: string
  bed: string
}

export interface VitalsMeasurement {
  heartRate: number
  bloodPressureSystolic: number
  bloodPressureDiastolic: number
  respiratoryRate: number
  temperature: number
  spO2: number
  recordedAt: string
  recordedBy: string
}

export interface SymptomItem {
  id: string
  code: string
  label: string
  onsetDays: number
  severity: 'mild' | 'moderate' | 'severe'
  note?: string
}

export interface PhysicalExamData {
  general: string
  cardiovascular: string
  respiratory: string
  abdomen: string
  neurological: string
  other: string
}

export interface LabOrderItem {
  id: string
  code: string
  name: string
  category: 'Huyết học' | 'Sinh hóa' | 'Khí máu' | 'Vi sinh'
  urgency: 'routine' | 'stat'
  status: 'suggested' | 'ordered' | 'completed' | 'cancelled'
  suggestedByAi: boolean
  rationale?: string
  sourceId?: string
  orderedAt?: string
  orderedBy?: string
}

export interface LabResultItem {
  orderId: string
  code: string
  name: string
  value: string | number
  unit: string
  referenceRange: string
  flag: 'NORMAL' | 'HIGH' | 'LOW' | 'CRITICAL'
  previousValue?: string | number
  deltaChange?: string
  releasedAt: string
}

export interface DifferentialDiagnosis {
  icd10: string
  title: string
  probability: number
  evidencePro: string[]
  evidenceContra: string[]
  sourceId: string
}

export interface DiagnosisData {
  status: 'draft' | 'approved_gate3'
  primaryDiagnosis: {
    icd10: string
    title: string
    confidence: number
    curb65Score?: number
    curb65Details?: string
    psiScore?: number
    psiClass?: string
    smartCopScore?: number
    qsofaScore?: number
    rationale: string
    sourceId: string
  }
  differentials: DifferentialDiagnosis[]
  clinicalNotes: string
  signedBy?: string
  signedAt?: string
}

export interface MedicationWarning {
  type: 'DDI' | 'ALLERGY' | 'RENAL' | 'CONTRAINDICATION'
  severity: 'CRITICAL' | 'MAJOR' | 'MODERATE'
  message: string
  sourceId: string
}

export interface MedicationOrderItem {
  id: string
  drugName: string
  activeIngredient: string
  dosage: string
  route: 'IV' | 'PO' | 'SC' | 'IM' | 'Inhalation'
  frequency: string
  duration: string
  reason: string
  safetyStatus: 'SAFE' | 'WARNING' | 'HARD_BLOCK'
  warnings: MedicationWarning[]
  sourceId: string
  status: 'draft' | 'approved_gate4' | 'rejected'
  approvedBy?: string
  approvedAt?: string
}

export interface NursingDiagnosis {
  id: string
  nandaCode: string
  title: string
  status: 'active' | 'resolved'
  targetGoal: string
}

export interface NursingIntervention {
  id: string
  title: string
  type: 'AUTONOMOUS' | 'ORDER_REQUIRED'
  orderRequestId?: string
  frequency: string
  assignedNurse: string
  status: 'pending' | 'in_progress' | 'completed'
}

export interface EmarRecord {
  id: string
  medicationOrderId: string
  drugName: string
  dose: string
  route: string
  scheduledTime: string
  administeredTime?: string
  status: 'scheduled' | 'administered' | 'held' | 'refused'
  administeredBy?: string
  witnessBy?: string
  notes?: string
  // Cảnh báo an toàn điều dưỡng (Kế thừa CP03 - M3)
  isHighAlert?: boolean
  highAlertReason?: string
  isLasa?: boolean
  lasaPair?: string
  safetyWarnings?: string[]
}

export type DongPhieuLoai =
  | 'nhan_benh'
  | 'theo_doi'
  | 'dem'
  | 'ban_giao_tua'
  | 'nhan_ca'
  | 'thu_thuat'
  | 'sua_ho_so'

export interface DongPhieuChamSoc {
  id: string
  ngay: string
  gio: string
  loai: DongPhieuLoai
  theo_doi_dien_bien: string[]
  thuc_hien_y_lenh_cham_soc: string[]
  ky_ten?: string
  lien_ket?: {
    chan_doan?: string[]
    hanh_dong?: string[]
    luong_gia?: string[]
  }
}

export interface PhieuChamSocDoc {
  ten_phieu: 'PHIẾU CHĂM SÓC'
  mau_so: 'MS: 09/BV-01'
  phieu_so: string
  dong: DongPhieuChamSoc[]
}

export interface ProcedureDoc {
  id: string
  code: string
  title: string
  category: string
  effectiveDate: string
  steps: { order: number; title: string; content: string }[]
}

export interface SbarHandover {
  situation: string
  background: string
  assessment: string
  recommendation: string
  updatedAt: string
  reportedBy: string
}

export interface NursingCareData {
  diagnoses: NursingDiagnosis[]
  interventions: NursingIntervention[]
  emar: EmarRecord[]
  sbar: SbarHandover
  phieuChamSoc: PhieuChamSocDoc
}

export interface DischargeData {
  status: 'in_treatment' | 'evaluating_gate6' | 'ready_gate5' | 'discharged'
  ivToOralSwitch: {
    eligible: boolean
    criteriaChecked: { label: string; passed: boolean }[]
    proposedOralDrug?: string
    approvedBy?: string
    approvedAt?: string
  }
  summaryForm01: {
    dischargeDiagnosis: string
    treatmentCourse: string
    dischargeMeds: string[]
    followUpPlan: string
    signedDoctor?: string
    signedAt?: string
  }
}

export interface Encounter {
  id: string
  patientId: string
  status: 'in_progress' | 'discharged' | 'transferred'
  startedAt: string
  admittedReason: string
  triage: TriageLevel
  currentStage: ClinicalStageId
  intake: {
    symptoms: SymptomItem[]
    vitals: VitalsMeasurement
    physicalExam: PhysicalExamData
    chiefComplaint: string
    notes: string
    completedAt?: string
  }
  workup: {
    labOrders: LabOrderItem[]
  }
  labResults: LabResultItem[]
  diagnosis: DiagnosisData
  medicationOrders: MedicationOrderItem[]
  nursingCare: NursingCareData
  discharge: DischargeData
}

export interface NurseOrderRequest {
  id: string
  encounterId: string
  patientId: string
  patientName: string
  bed: string
  requestedBy: string
  requestedAt: string
  title: string
  detail: string
  clinicalJustification: string
  status: 'pending' | 'approved' | 'rejected'
  resolvedBy?: string
  resolvedAt?: string
  resultingOrderId?: string
}

export interface DomainEvent {
  eventId: string
  timestamp: string
  aggregateId: string
  eventType: string
  actor: {
    id: string
    name: string
    role: UserRole
  }
  payload: Record<string, any>
  provenanceSourceId?: string
}

export interface DailyCarePlan {
  day: number
  dayLabel: string
  phaseTitle: string
  phaseBadge: string
  clinicalGoals: string[]
  monitoringGuide: {
    vitalsFrequency: string
    physicalExamFocus: string
    followUpLabs: string[]
    redFlags: string[]
  }
  suggestedOrders: Omit<MedicationOrderItem, 'id' | 'status'>[]
}
