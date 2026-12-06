import type { RoleKey } from '../../lib/roles'

let actingRole: RoleKey = 'supervisor'
const listeners = new Set<() => void>()

export const getActingRole = (): RoleKey => actingRole

export const setActingRole = (role: RoleKey): void => {
  if (actingRole === role) return
  actingRole = role
  listeners.forEach((fn) => fn())
}

export const subscribeActingRole = (fn: () => void): (() => void) => {
  listeners.add(fn)
  return () => {
    listeners.delete(fn)
  }
}

export function resolveBearerToken(role: RoleKey, path?: string): string | undefined {
  if (role === 'supervisor') {
    const p = path || ''
    if (p.includes('/exceptions') || p.includes('/pharmacist')) {
      return import.meta.env.VITE_WARD_TOKEN_DOCTOR_DRUG
    }
    if (
      p.includes('/vitals') ||
      p.includes('/tasks/') ||
      p.endsWith('/careplan') ||
      p.endsWith('/requests')
    ) {
      return import.meta.env.VITE_WARD_TOKEN_NURSE || import.meta.env.VITE_WARD_TOKEN_DOCTOR_ORDER
    }
    return import.meta.env.VITE_WARD_TOKEN_DOCTOR_ORDER
  }
  return import.meta.env[`VITE_WARD_TOKEN_${role.toUpperCase()}`]
}

export function applyAuthHeader(headers: Headers, path?: string): void {
  const token = resolveBearerToken(actingRole, path)
  if (token) headers.set('Authorization', `Bearer ${token}`)
}
