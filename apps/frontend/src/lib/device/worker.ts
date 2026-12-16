/// <reference lib="webworker" />
/**
 * The on-device robot: the regular Python backend, running in WebAssembly (Pyodide) inside this worker.
 * The UI thread stays smooth while the engine and analysis run here. Data lives in IndexedDB (/data).
 */
import type { BrokerError, DeviceManifest, FromWorker, ToWorker } from './protocol'

declare const self: DedicatedWorkerGlobalScope

interface PyProxy {
  toJs(): unknown
  destroy(): void
}
interface DeviceServerProxy {
  request_js(method: string, url: string, headers: string, body: string | undefined): Promise<PyProxy>
  ws_open(path: string, emit: (conn: number, kind: string, data: string) => void): number
  ws_send(conn: number, data: string): void
  ws_close(conn: number): void
}
interface EmscriptenFS {
  mkdirTree(path: string): void
  writeFile(path: string, data: string | Uint8Array): void
  mount(type: unknown, opts: object, path: string): void
  syncfs(populate: boolean, cb: (err: unknown) => void): void
  filesystems: { IDBFS: unknown }
}
interface Pyodide {
  FS: EmscriptenFS
  loadPackage(names: string[], opts?: { messageCallback?: (m: string) => void; errorCallback?: (m: string) => void }): Promise<unknown>
  runPythonAsync(code: string): Promise<unknown>
  pyimport(name: string): { server: DeviceServerProxy }
  toPy(value: unknown): unknown
  globals: { get(name: string): unknown; set(name: string, value: unknown): void }
}
type LoadPyodide = (opts: { indexURL: string; stdout?: (s: string) => void; stderr?: (s: string) => void }) => Promise<Pyodide>

const BASE = new URL(`${import.meta.env.BASE_URL}device/`, self.location.origin).href

let py: Pyodide | null = null
let server: DeviceServerProxy | null = null
let booting: Promise<void> | null = null
const conns = new Map<number, number>() // app socket id → python connection id
const queued: ToWorker[] = []

const post = (m: FromWorker) => self.postMessage(m)
const progress = (step: Extract<FromWorker, { type: 'progress' }>['step'], pct: number) => post({ type: 'progress', step, pct })

let syncing = false
async function syncfs(populate: boolean): Promise<void> {
  if (!py || syncing) return
  syncing = true
  try {
    await new Promise<void>((resolve) =>
      py!.FS.syncfs(populate, (err) => {
        if (err) console.warn('syncfs', err)
        resolve()
      }),
    )
  } finally {
    syncing = false
  }
}

async function fetchOk(url: string, init?: RequestInit): Promise<Response> {
  const r = await fetch(url, init)
  if (!r.ok) throw new Error(`${url.slice(BASE.length) || url}: HTTP ${r.status}`)
  return r
}

async function boot(env: Record<string, string>): Promise<void> {
  const t0 = performance.now()
  progress('python', 3)
  const manifest = (await (await fetchOk(BASE + 'manifest.json', { cache: 'no-store' })).json()) as DeviceManifest
  const mod = (await import(/* @vite-ignore */ BASE + 'pyodide/pyodide.mjs')) as { loadPyodide: LoadPyodide }
  py = await mod.loadPyodide({ indexURL: BASE + 'pyodide/', stdout: () => undefined, stderr: (s) => console.warn(s) })

  progress('packages', 25)
  await py.loadPackage(manifest.packages, { messageCallback: () => undefined, errorCallback: (m) => console.warn(m) })

  progress('code', 60)
  py.FS.mkdirTree('/tmp/wheels')
  for (const w of manifest.wheels)
    py.FS.writeFile(`/tmp/wheels/${w}`, new Uint8Array(await (await fetchOk(`${BASE}wheels/${w}`)).arrayBuffer()))
  const bundle = (await (await fetchOk(BASE + manifest.backend)).json()) as { files: Record<string, string> }
  for (const [path, src] of Object.entries(bundle.files)) {
    const full = `/robot/apps/backend/${path}`
    py.FS.mkdirTree(full.slice(0, full.lastIndexOf('/')))
    py.FS.writeFile(full, src)
  }
  py.FS.mkdirTree('/data')
  py.FS.mount(py.FS.filesystems.IDBFS, {}, '/data')
  await syncfs(true) // bring back the database and secret key saved last time

  progress('start', 80)
  py.globals.set('boot_env', py.toPy(env)) // exchange keys, if any: handed over once, then dropped
  await py.runPythonAsync(`
import importlib, os, site, sys, zipfile
sp = site.getsitepackages()[0]
for w in sorted(os.listdir('/tmp/wheels')):
    zipfile.ZipFile('/tmp/wheels/' + w).extractall(sp)
importlib.invalidate_caches()
sys.path.insert(0, '/robot/apps/backend')
import json
from app.device import server
try:
    await server.start('/data', dict(boot_env))
finally:
    del boot_env
boot_result = json.dumps(server.broker_error)
`)
  server = py.pyimport('app.device').server
  const brokerError = JSON.parse(String(py.globals.get('boot_result'))) as BrokerError | null
  await syncfs(false)
  setInterval(() => void syncfs(false), 15_000)
  post({ type: 'ready', ms: Math.round(performance.now() - t0), brokerError })
}

async function handle(m: ToWorker): Promise<void> {
  const srv = server
  if (!srv) {
    queued.push(m)
    return
  }
  switch (m.type) {
    case 'http': {
      try {
        // undefined → None (JS null would arrive as pyodide's jsnull)
        const res = await srv.request_js(m.method, m.url, JSON.stringify(m.headers), m.body ?? undefined)
        const [status, headers, body] = res.toJs() as [number, string, string]
        res.destroy()
        post({ type: 'http', id: m.id, status, headers: JSON.parse(headers) as [string, string][], body })
      } catch (e) {
        console.error(e)
        post({ type: 'http', id: m.id, status: 500, headers: [], body: '{"detail":{"code":"internal_error","params":{}}}' })
      }
      break
    }
    case 'ws-open': {
      const conn = srv.ws_open(m.path, (_c, kind, data) => post({ type: 'ws', id: m.id, kind: kind as 'message' | 'close', data }))
      conns.set(m.id, conn)
      break
    }
    case 'ws-send': {
      const conn = conns.get(m.id)
      if (conn !== undefined) srv.ws_send(conn, m.data)
      break
    }
    case 'ws-close': {
      const conn = conns.get(m.id)
      conns.delete(m.id)
      if (conn !== undefined) srv.ws_close(conn)
      break
    }
    case 'flush':
      await syncfs(false)
      break
    default:
      break
  }
}

self.onmessage = (ev: MessageEvent<ToWorker>) => {
  const m = ev.data
  if (m.type === 'boot') {
    booting ??= boot(m.env)
      .then(() => {
        for (const q of queued.splice(0)) void handle(q)
      })
      .catch((e: unknown) => {
        console.error(e)
        post({ type: 'error', message: e instanceof Error ? e.message : String(e) })
      })
    return
  }
  void handle(m)
}
