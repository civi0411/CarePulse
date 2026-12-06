import type { RoleKey } from '../../lib/roles'

export type AppRouteTarget = 'ward' | 'pharmacy' | 'voice' | 'knowledge'

/**
 * Pure Domain Policy (SRP) — Single source of truth cho phân quyền hành động trên UI.
 * Khớp với RBAC token contract phía backend (doctor_order, doctor_drug, nurse, supervisor).
 */
export class RolePolicy {
  constructor(public readonly role: RoleKey) {}

  get isDemoSupervisor(): boolean {
    return this.role === 'supervisor'
  }

  get isDoctor(): boolean {
    return this.role === 'doctor_order' || this.role === 'supervisor'
  }

  get isPharmacist(): boolean {
    return this.role === 'doctor_drug' || this.role === 'supervisor'
  }

  get isNurse(): boolean {
    return this.role === 'nurse' || this.role === 'supervisor'
  }

  canEditDiagnosis(): boolean {
    return this.isDoctor
  }

  canTransferDepartment(): boolean {
    return this.isDoctor
  }

  canOrderCls(): boolean {
    return this.isDoctor
  }

  canSignOrders(): boolean {
    return this.isDoctor
  }

  canResolveNurseRequests(): boolean {
    return this.isDoctor
  }

  canDischargePatient(): boolean {
    return this.isDoctor
  }

  canOverrideHardStop(): boolean {
    return this.isDoctor
  }

  canApprovePharmacyException(): boolean {
    return this.isPharmacist
  }

  canRecordVitalsAndMar(): boolean {
    return this.isNurse
  }

  canEditCarePlan(): boolean {
    return this.isNurse
  }

  canCreateNurseRequest(): boolean {
    return this.isNurse
  }

  canCommentCarePlan(): boolean {
    return this.isDoctor
  }

  defaultLanding(): AppRouteTarget {
    if (this.role === 'doctor_drug') return 'pharmacy'
    return 'ward'
  }
}

export const policyFor = (role: RoleKey): RolePolicy => new RolePolicy(role)
