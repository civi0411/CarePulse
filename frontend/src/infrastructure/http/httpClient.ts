import { applyAuthHeader } from './authTokenProvider'

export const API_ROOT = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '')

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export function resolveApiHref(url: string): string {
  if (/^https?:\/\//i.test(url)) return url
  return `${API_ROOT}${url.startsWith('/') ? '' : '/'}${url}`
}

async function parseErrorMessage(res: Response, fallback?: string): Promise<string> {
  const text = await res.text()
  try {
    const j = JSON.parse(text) as { detail?: unknown; message?: string }
    if (Array.isArray(j.detail)) {
      const joined = j.detail.map((d: { msg?: string }) => d.msg).filter(Boolean).join('; ')
      if (joined) return joined
    }
    if (typeof j.detail === 'string' && j.detail) return j.detail
    if (typeof j.message === 'string' && j.message) return j.message
  } catch {
    /* non-JSON response */
  }
  return text || fallback || `HTTP ${res.status}`
}

export class UnifiedHttpClient {
  constructor(private readonly basePath: string = '') {}

  private fullUrl(path: string): string {
    const normalizedPath = path.startsWith('/') || !path ? path : `/${path}`
    return `${API_ROOT}${this.basePath}${normalizedPath}`
  }

  async request<T>(path: string, init?: RequestInit, fallbackError?: string): Promise<T> {
    const headers = new Headers(init?.headers)
    applyAuthHeader(headers, `${init?.method ?? 'GET'}:${path}`)
    const res = await fetch(this.fullUrl(path), {
      ...init,
      headers,
      cache: 'no-store',
      credentials: 'omit',
    })
    if (!res.ok) {
      const msg = await parseErrorMessage(res, fallbackError)
      throw new ApiError(res.status, msg)
    }
    return res.json() as Promise<T>
  }

  get<T>(path: string, fallbackError?: string): Promise<T> {
    return this.request<T>(path, undefined, fallbackError)
  }

  postJson<T>(path: string, body: unknown, fallbackError?: string): Promise<T> {
    return this.request<T>(
      path,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      },
      fallbackError,
    )
  }

  postForm<T>(path: string, formData: FormData, fallbackError?: string): Promise<T> {
    return this.request<T>(path, { method: 'POST', body: formData }, fallbackError)
  }
}

export const httpRoot = new UnifiedHttpClient('')
