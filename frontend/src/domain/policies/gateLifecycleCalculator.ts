import type { CaseRecord, Sheet } from '../../lib/ward'

export type GateId = 'GATE_3' | 'GATE_4' | 'GATE_6' | 'GATE_5'
export type GateProgressStatus = 'done' | 'active' | 'blocked' | 'pending'

export interface GateStepSummary {
  id: GateId
  label: string
  owner: string
  status: GateProgressStatus
  detail: string
}

/**
 * Pure Domain Calculator: đồng bộ trạng thái 4 Cổng Kiểm soát Con người
 * (GATE_3 Chẩn đoán -> GATE_4 Y lệnh & Dược -> GATE_6 Xuống thang IV-to-PO -> GATE_5 Xuất viện).
 */
export class GateLifecycleCalculator {
  static evaluate(record: CaseRecord, sheet: Sheet | null, isDischarged = false): GateStepSummary[] {
    const hasDx = record.diagnoses.length > 0
    const hasBlock = Boolean((sheet?.summary.blocked ?? 0) > 0)
    const isOfficial = Boolean(
      sheet?.status === 'official' ||
        ((sheet?.summary.lines ?? 0) > 0 && sheet?.summary.fullyConfirmed === sheet?.summary.lines),
    )
    const hasOrders = (sheet?.lines?.length ?? 0) > 0
    const brief = record.clinicalBrief as { step_down?: { eligible?: boolean } } | undefined
    const ivReady = Boolean(brief?.step_down?.eligible)

    const g3: GateStepSummary = {
      id: 'GATE_3',
      label: 'Cổng 3 · Chẩn đoán',
      owner: 'Bác sĩ',
      status: hasDx ? 'done' : 'active',
      detail: hasDx ? record.diagnoses[0].icd10 : 'Chờ chốt chẩn đoán',
    }

    let g4Status: GateProgressStatus = 'pending'
    let g4Detail = 'Chưa có y lệnh'
    if (hasBlock) {
      g4Status = 'blocked'
      g4Detail = 'Có Hard-Stop / Ngoại lệ Dược'
    } else if (isOfficial) {
      g4Status = 'done'
      g4Detail = 'Đã ký duyệt y lệnh'
    } else if (hasOrders) {
      g4Status = 'active'
      g4Detail = 'Chờ Bác sĩ & Dược sĩ duyệt'
    }

    const g4: GateStepSummary = {
      id: 'GATE_4',
      label: 'Cổng 4 · Y lệnh & Dược',
      owner: 'BS + Dược sĩ',
      status: g4Status,
      detail: g4Detail,
    }

    const g6: GateStepSummary = {
      id: 'GATE_6',
      label: 'Cổng 6 · IV→PO',
      owner: 'Bác sĩ',
      status: isDischarged ? 'done' : ivReady ? 'active' : 'pending',
      detail: ivReady ? 'Đủ tiêu chí xuống thang' : 'Theo dõi ΔLab',
    }

    const g5: GateStepSummary = {
      id: 'GATE_5',
      label: 'Cổng 5 · Xuất viện',
      owner: 'Bác sĩ',
      status: isDischarged ? 'done' : 'pending',
      detail: isDischarged ? 'Đã xuất viện' : 'Đang điều trị',
    }

    return [g3, g4, g6, g5]
  }
}
