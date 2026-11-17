export type RoleId = 'doctor' | 'nurse'

export type SourceKind =
  | 'guideline'
  | 'drug-data'
  | 'insurance'
  | 'nursing-taxonomy'
  | 'handbook'
  | 'record'

export interface Source {
  id: string
  kind: SourceKind
  /** Tên ngắn hiện trên chip */
  short: string
  title: string
  /** Phần liên quan trong tài liệu */
  locator: string
  /** Tóm tắt do nhóm viết, không chép nguyên văn */
  summary: string
}

export type Severity = 'danger' | 'watch' | 'info'

export interface Warning {
  id: string
  severity: Severity
  text: string
  suggestion: string
  sourceIds: string[]
}

export interface OrderLine {
  id: string
  category: 'Thuốc' | 'Cận lâm sàng' | 'Oxy'
  title: string
  detail: string
  reason: string
  /** Dữ liệu AI đã đọc để ra dòng này */
  inputs: string[]
  warnings: Warning[]
  sourceIds: string[]
  /** AI đã soát gì về khả năng thực hiện, cho điều dưỡng */
  nurseNote: string
}

export type MeasurementFlag = 'high' | 'low' | 'normal' | 'on-target'

export interface Measurement {
  id: string
  label: string
  value: string
  unit: string
  reference: string
  flag: MeasurementFlag
}

export interface Patient {
  caseCode: string
  age: number
  sex: string
  weightKg: number
  ward: string
  diagnosis: string
  presentation: string
  history: string[]
  allergies: string[]
  currentMeds: string[]
  vitals: Measurement[]
  labs: Measurement[]
}

export type CarePlanKind =
  | 'Chẩn đoán điều dưỡng'
  | 'Can thiệp'
  | 'Giáo dục sức khỏe'

export interface CarePlanItem {
  id: string
  kind: CarePlanKind
  title: string
  detail: string
  goal?: string
  fromOrderIds: string[]
  sourceIds: string[]
  /** Đầu mục cần chỉ định y khoa, không đưa vào kế hoạch điều dưỡng */
  needsMedicalOrder?: boolean
}

export interface FlowStage {
  id: number
  label: string
  actor: 'ai' | 'human' | 'data'
  input: string
  happens: string
  decidedBy: string
  basis: string
}

export interface RoleGuide {
  id: RoleId
  name: string
  job: string
  question: string
  reads: string[]
  processing: string[]
  outputs: string[]
  evidence: string[]
  youDo: string[]
  steps: string[]
  contributes: string[]
}
