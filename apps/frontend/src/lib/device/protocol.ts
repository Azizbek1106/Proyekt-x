/** Messages between the app and the on-device robot (a web worker running the backend in Pyodide). */

export type BootStep = 'python' | 'packages' | 'code' | 'start'

export type ToWorker =
  | { type: 'boot' }
  | { type: 'flush' }
  | { type: 'http'; id: number; method: string; url: string; headers: Record<string, string>; body: string | null }
  | { type: 'ws-open'; id: number; path: string }
  | { type: 'ws-send'; id: number; data: string }
  | { type: 'ws-close'; id: number }

export type FromWorker =
  | { type: 'progress'; step: BootStep; pct: number }
  | { type: 'ready'; ms: number }
  | { type: 'error'; message: string }
  | { type: 'http'; id: number; status: number; headers: [string, string][]; body: string }
  | { type: 'ws'; id: number; kind: 'message' | 'close'; data: string }

/** Written by scripts/device-assets.mjs next to the bundled Python runtime. */
export interface DeviceManifest {
  /** Pyodide version */
  pyodide: string
  /** loaded with pyodide.loadPackage (their dependencies come from the bundled lock file) */
  packages: string[]
  /** file names in device/wheels/ */
  wheels: string[]
  /** file name of the backend source bundle (content-hashed) */
  backend: string
}
