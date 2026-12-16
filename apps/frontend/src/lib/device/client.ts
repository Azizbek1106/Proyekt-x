/**
 * App side of the on-device robot: starts the worker once, then serves `fetch` and WebSocket look-alikes
 * for URLs that start with `device://`. Everything else in the app keeps using the normal API client.
 */
import { DEVICE_ORIGIN } from '../server'
import type { Tokens } from '../types'
import { bootEnv } from '../vault'
import type { BootStep, BrokerError, DeviceManifest, FromWorker, ToWorker } from './protocol'

type Progress = (step: BootStep, pct: number) => void
interface Reply {
  status: number
  headers: [string, string][]
  body: string
}

let worker: Worker | null = null
let ready: Promise<void> | null = null
let seq = 0
const pending = new Map<number, (r: Reply) => void>()
const sockets = new Map<number, DeviceSocket>()
const listeners = new Set<Progress>()
let lastProgress: { step: BootStep; pct: number } = { step: 'python', pct: 0 }
let brokerError: BrokerError | null = null

/** Why the exchange account was not used at the last start (the demo account runs instead). */
export function deviceBrokerError(): BrokerError | null {
  return brokerError
}

function send(m: ToWorker): void {
  worker?.postMessage(m)
}

/** Has this build got the Python runtime? (It is added for the Android app only.) */
export async function deviceAvailable(): Promise<boolean> {
  try {
    const r = await fetch(`${import.meta.env.BASE_URL}device/manifest.json`, { cache: 'no-store' })
    // check the content, not the type: an SPA fallback answers index.html, old Androids send no JSON type
    const m = r.ok ? (JSON.parse(await r.text()) as Partial<DeviceManifest>) : null
    return Boolean(m?.pyodide && Array.isArray(m.packages) && m.backend)
  } catch {
    return false
  }
}

export function onBootProgress(cb: Progress): () => void {
  listeners.add(cb)
  cb(lastProgress.step, lastProgress.pct)
  return () => listeners.delete(cb)
}

export function bootDevice(): Promise<void> {
  if (ready) return ready
  ready = new Promise<void>((resolve, reject) => {
    const w = new Worker(new URL('./worker.ts', import.meta.url), { type: 'module' })
    worker = w
    w.onmessage = (ev: MessageEvent<FromWorker>) => {
      const m = ev.data
      switch (m.type) {
        case 'progress':
          lastProgress = { step: m.step, pct: m.pct }
          for (const l of listeners) l(m.step, m.pct)
          break
        case 'ready':
          brokerError = m.brokerError
          lastProgress = { step: 'start', pct: 100 }
          for (const l of listeners) l('start', 100)
          resolve()
          break
        case 'error':
          reject(new Error(m.message))
          break
        case 'http':
          pending.get(m.id)?.(m)
          pending.delete(m.id)
          break
        case 'ws': {
          const s = sockets.get(m.id)
          if (m.kind === 'message') s?.receive(m.data)
          else s?.closed()
          break
        }
      }
    }
    w.onerror = (e) => reject(new Error(e.message || 'worker failed to start'))
    bootEnv()
      .catch(() => ({})) // an unreadable vault must not keep the demo account from starting
      .then((env) => send({ type: 'boot', env }))
  })
  // a failed start can be retried from scratch
  ready.catch(() => {
    worker?.terminate()
    worker = null
    ready = null
  })
  // keep the database safe when the app goes to the background
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') send({ type: 'flush' })
  })
  window.addEventListener('pagehide', () => send({ type: 'flush' }))
  return ready
}

export async function deviceFetch(url: string, init: RequestInit = {}): Promise<Response> {
  await bootDevice()
  const u = new URL(url)
  const id = ++seq
  const headers: Record<string, string> = {}
  new Headers(init.headers).forEach((v, k) => (headers[k] = v))
  const reply = await new Promise<Reply>((resolve, reject) => {
    pending.set(id, resolve)
    init.signal?.addEventListener('abort', () => {
      pending.delete(id)
      reject(new DOMException('Aborted', 'AbortError'))
    })
    send({
      type: 'http',
      id,
      method: init.method ?? 'GET',
      url: u.pathname + u.search,
      headers,
      body: typeof init.body === 'string' ? init.body : null,
    })
  })
  const noBody = [101, 204, 205, 304].includes(reply.status)
  return new Response(noBody ? null : reply.body, { status: reply.status, headers: reply.headers })
}

/** The subset of WebSocket the live client uses, served by the worker. */
export class DeviceSocket {
  readyState: number = WebSocket.CONNECTING
  onopen: ((ev: Event) => void) | null = null
  onmessage: ((ev: MessageEvent<string>) => void) | null = null
  onclose: ((ev: CloseEvent) => void) | null = null
  onerror: ((ev: Event) => void) | null = null
  private readonly id = ++seq

  constructor(url: string) {
    sockets.set(this.id, this)
    bootDevice().then(
      () => {
        if (this.readyState !== WebSocket.CONNECTING) return
        send({ type: 'ws-open', id: this.id, path: new URL(url).pathname })
        this.readyState = WebSocket.OPEN
        this.onopen?.(new Event('open'))
      },
      () => this.closed(),
    )
  }

  send(data: string): void {
    if (this.readyState === WebSocket.OPEN) send({ type: 'ws-send', id: this.id, data })
  }

  close(): void {
    if (this.readyState >= WebSocket.CLOSING) return
    send({ type: 'ws-close', id: this.id })
    this.closed()
  }

  receive(data: string): void {
    this.onmessage?.(new MessageEvent('message', { data }))
  }

  closed(): void {
    if (this.readyState === WebSocket.CLOSED) return
    this.readyState = WebSocket.CLOSED
    sockets.delete(this.id)
    this.onclose?.(new CloseEvent('close', { code: 1000, wasClean: true }))
  }
}

const CRED_KEY = 'str.device.account'

function randomSecret(): string {
  const b = crypto.getRandomValues(new Uint8Array(24))
  return Array.from(b, (x) => x.toString(16).padStart(2, '0')).join('')
}

/**
 * The phone has one owner, so the app signs itself in to its own robot: a local account with a random
 * password that never leaves the device. (On a server you register and log in as usual.)
 * Throws `device_account_lost` when the robot has data but this app lost the account (start over).
 */
let signingIn: Promise<Tokens> | null = null
export function deviceSession(): Promise<Tokens> {
  signingIn ??= signIn().finally(() => {
    signingIn = null
  })
  return signingIn
}

async function signIn(): Promise<Tokens> {
  let cred = JSON.parse(localStorage.getItem(CRED_KEY) ?? 'null') as { email: string; password: string } | null
  if (!cred) {
    cred = { email: 'owner@robot.app', password: randomSecret() }
    localStorage.setItem(CRED_KEY, JSON.stringify(cred))
  }
  const saved = (localStorage.getItem('str.lang') ?? '').slice(0, 2)
  const lang = ['uz', 'ru', 'en'].includes(saved) ? saved : 'uz'
  const call = (path: string) =>
    deviceFetch(`${DEVICE_ORIGIN}/api/v1/auth/${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...cred, language: lang }),
    })
  const code = async (r: Response) => {
    try {
      return ((await r.json()) as { detail?: { code?: string } }).detail?.code ?? `http_${r.status}`
    } catch {
      return `http_${r.status}`
    }
  }
  let r = await call('login')
  if (r.ok) return (await r.json()) as Tokens
  const why = await code(r)
  if (why !== 'invalid_credentials') throw new Error(why)
  r = await call('register')
  if (r.ok) return (await r.json()) as Tokens
  throw new Error(r.status === 409 || r.status === 403 ? 'device_account_lost' : await code(r))
}

/** Wipes the on-device robot (database, journal, settings) — used by "start over". */
export async function resetDevice(): Promise<void> {
  worker?.terminate()
  worker = null
  ready = null
  localStorage.removeItem(CRED_KEY)
  await new Promise<void>((resolve) => {
    const req = indexedDB.deleteDatabase('/data')
    req.onsuccess = req.onerror = req.onblocked = () => resolve()
  })
}
