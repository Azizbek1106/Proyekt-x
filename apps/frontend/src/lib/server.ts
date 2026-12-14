/**
 * Where the backend lives.
 *
 * In the browser the SPA is served by the backend itself (same origin) → base is ''.
 * In the Android app the UI is bundled inside the APK, so the user enters their server's address once
 * (e.g. https://1-2-3-4.sslip.io). Only the address is stored on the phone — never keys or passwords.
 * Or the app runs the robot itself ("device" mode, demo only): the backend runs in a web worker and
 * requests go to `device://robot/...` (see lib/device).
 */
const KEY = 'str.server'
export const DEVICE = 'device'
export const DEVICE_ORIGIN = 'device://robot'

interface CapacitorGlobal {
  isNativePlatform?: () => boolean
  getPlatform?: () => string
}

export function isNativeApp(): boolean {
  const cap = (globalThis as { Capacitor?: CapacitorGlobal }).Capacitor
  return !!cap?.isNativePlatform?.()
}

export function serverUrl(): string {
  try {
    return localStorage.getItem(KEY) ?? ''
  } catch {
    return ''
  }
}

export function setServerUrl(url: string | null): void {
  if (url) localStorage.setItem(KEY, url)
  else localStorage.removeItem(KEY)
}

/** The robot runs inside this app (demo only, no server). */
export function isDeviceMode(): boolean {
  return serverUrl() === DEVICE
}

/** Built for static hosting (GitHub Pages): no backend at this origin, like the Android app. */
export function isStaticHost(): boolean {
  return import.meta.env.VITE_STATIC === '1'
}

/** The UI is not served by a backend: the user picks a server or runs the robot here. */
export function isStandaloneUi(): boolean {
  return isNativeApp() || isStaticHost()
}

/** The app can't work until it knows the server (browser builds served by the backend always can). */
export function needsServer(): boolean {
  return isStandaloneUi() && !serverUrl()
}

/** Public file URL that also works when the app lives under a sub-path (e.g. /Proyekt-x/). */
export function asset(path: string): string {
  return `${import.meta.env.BASE_URL}${path.replace(/^\//, '')}`
}

/**
 * Accepts what people type: "1.2.3.4:8080", "my.host", "https://my.host/", "https://my.host/api/v1".
 * Returns a clean origin (scheme://host[:port]) or null if it can't be a server address.
 */
export function normalizeServerUrl(input: string): string | null {
  let s = input.trim()
  if (!s || /\s/.test(s)) return null
  if (!/^https?:\/\//i.test(s)) s = `https://${s}`
  try {
    const u = new URL(s)
    if (u.username || u.password) return null
    if (!/^(([a-z0-9-]+\.)*[a-z0-9-]+|\[[0-9a-f:.]+\])$/i.test(u.hostname)) return null
    return `${u.protocol}//${u.host}`.toLowerCase()
  } catch {
    return null
  }
}

export function isInsecure(url: string): boolean {
  return url.startsWith('http://') && !/^http:\/\/(localhost|127\.0\.0\.1)(:|$)/.test(url)
}

export function apiBase(): string {
  return `${isDeviceMode() ? DEVICE_ORIGIN : serverUrl()}/api/v1`
}

export function wsUrl(): string {
  if (isDeviceMode()) return `${DEVICE_ORIGIN}/ws`
  const s = serverUrl()
  if (s) return `${s.replace(/^http/, 'ws')}/ws`
  const proto = location.protocol === 'https:' ? 'wss' : 'ws'
  return `${proto}://${location.host}/ws`
}

export interface ServerHealth {
  status: string
  demo_mode: boolean
  broker: { name: string; connected: boolean }
  engine: { status: string }
}

/** Unauthenticated probe used by the connect screen. */
export async function probeServer(url: string, timeoutMs = 8000): Promise<ServerHealth> {
  const ctrl = new AbortController()
  const t = setTimeout(() => ctrl.abort(), timeoutMs)
  try {
    const r = await fetch(`${url}/health`, { signal: ctrl.signal, cache: 'no-store' })
    if (!r.ok) throw new Error(`http_${r.status}`)
    const body = (await r.json()) as Partial<ServerHealth>
    if (typeof body.demo_mode !== 'boolean' || !body.broker) throw new Error('not_robot')
    return body as ServerHealth
  } finally {
    clearTimeout(t)
  }
}
