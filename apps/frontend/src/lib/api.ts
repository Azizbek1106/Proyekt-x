import { apiBase } from './server'
import { useAuth, useStepUp } from './store'
import { netFetch } from './transport'
import type { Tokens } from './types'

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    public params: Record<string, unknown> = {},
  ) {
    super(code)
  }
}

let refreshing: Promise<boolean> | null = null

/** Rotate the refresh token once, shared by all concurrent 401s. */
async function refreshSession(): Promise<boolean> {
  const rt = useAuth.getState().refreshToken
  if (!rt) return false
  if (!refreshing) {
    refreshing = (async () => {
      try {
        const r = await netFetch(`${apiBase()}/auth/refresh`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: rt }),
        })
        if (!r.ok) {
          useAuth.getState().clear()
          return false
        }
        useAuth.getState().setSession((await r.json()) as Tokens)
        return true
      } catch {
        return false
      }
    })()
    void refreshing.finally(() => {
      refreshing = null
    })
  }
  return refreshing
}

async function parseError(res: Response): Promise<ApiError> {
  try {
    const body = (await res.json()) as { detail?: unknown }
    const d = body.detail
    if (d && typeof d === 'object' && !Array.isArray(d) && 'code' in d) {
      const det = d as { code: string; params?: Record<string, unknown> }
      return new ApiError(res.status, det.code, det.params ?? {})
    }
    if (Array.isArray(d)) return new ApiError(res.status, 'validation_error', { fields: d })
  } catch {
    /* not json */
  }
  return new ApiError(res.status, res.status === 429 ? 'rate_limited' : 'unknown', { code: res.status })
}

interface Opts {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  body?: unknown
  auth?: boolean
  signal?: AbortSignal
}

export async function request(path: string, opts: Opts = {}): Promise<Response> {
  const { method = 'GET', body, auth = true, signal } = opts
  const go = () => {
    const headers: Record<string, string> = {}
    if (body !== undefined) headers['Content-Type'] = 'application/json'
    const tok = useAuth.getState().accessToken
    if (auth && tok) headers.Authorization = `Bearer ${tok}`
    return netFetch(apiBase() + path, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal,
    })
  }
  let res: Response
  try {
    res = await go()
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw e
    throw new ApiError(0, 'network')
  }
  if (res.status === 401 && auth && useAuth.getState().refreshToken) {
    if (await refreshSession()) res = await go()
  }
  if (res.status === 403) {
    const err = await parseError(res.clone())
    // real-money action needs a fresh 2FA code → ask once, then retry transparently
    if (err.code === '2fa_step_up_required' && (await useStepUp.getState().request())) res = await go()
  }
  if (!res.ok) throw await parseError(res)
  return res
}

export async function api<T>(path: string, opts: Opts = {}): Promise<T> {
  const res = await request(path, opts)
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

export const get = <T>(path: string, signal?: AbortSignal) => api<T>(path, { signal })
export const post = <T>(path: string, body?: unknown) => api<T>(path, { method: 'POST', body: body ?? {} })
export const put = <T>(path: string, body: unknown) => api<T>(path, { method: 'PUT', body })
export const patch = <T>(path: string, body: unknown) => api<T>(path, { method: 'PATCH', body })

export function qs(params: Record<string, string | number | boolean | null | undefined>): string {
  const u = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== '') u.set(k, String(v))
  const s = u.toString()
  return s ? `?${s}` : ''
}

export async function logout(): Promise<void> {
  const rt = useAuth.getState().refreshToken
  useAuth.getState().clear()
  if (rt) await netFetch(`${apiBase()}/auth/logout`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh_token: rt }),
  }).catch(() => undefined)
}
