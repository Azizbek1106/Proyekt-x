import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type {
  Account,
  BotStatus,
  Deck,
  Notification,
  Position,
  Regime,
  Signal,
  Ticker,
  Tokens,
  User,
} from './types'

/* ───────────────────────── auth ───────────────────────── */

const AUTH_KEY = 'str.auth'

interface Persisted {
  accessToken: string
  refreshToken: string
  user: User
}

function loadAuth(): Persisted | null {
  for (const s of [sessionStorage, localStorage]) {
    try {
      const raw = s.getItem(AUTH_KEY)
      if (raw) return JSON.parse(raw) as Persisted
    } catch {
      /* corrupted — ignore */
    }
  }
  return null
}

interface AuthState {
  accessToken: string | null
  refreshToken: string | null
  user: User | null
  remember: boolean
  setSession: (t: Tokens, remember?: boolean) => void
  setUser: (u: User) => void
  clear: () => void
}

const initial = loadAuth()

export const useAuth = create<AuthState>((set, get) => ({
  accessToken: initial?.accessToken ?? null,
  refreshToken: initial?.refreshToken ?? null,
  user: initial?.user ?? null,
  remember: localStorage.getItem(AUTH_KEY) !== null,
  setSession: (t, remember) => {
    const keep = remember ?? get().remember
    const data: Persisted = { accessToken: t.access_token, refreshToken: t.refresh_token, user: t.user }
    sessionStorage.removeItem(AUTH_KEY)
    localStorage.removeItem(AUTH_KEY)
    ;(keep ? localStorage : sessionStorage).setItem(AUTH_KEY, JSON.stringify(data))
    set({ accessToken: t.access_token, refreshToken: t.refresh_token, user: t.user, remember: keep })
  },
  setUser: (u) => {
    const s = get()
    if (s.accessToken && s.refreshToken) {
      const data: Persisted = { accessToken: s.accessToken, refreshToken: s.refreshToken, user: u }
      ;(s.remember ? localStorage : sessionStorage).setItem(AUTH_KEY, JSON.stringify(data))
    }
    set({ user: u })
  },
  clear: () => {
    sessionStorage.removeItem(AUTH_KEY)
    localStorage.removeItem(AUTH_KEY)
    set({ accessToken: null, refreshToken: null, user: null })
  },
}))

/** Seconds since the last 2FA check, encoded in the access token (`mfa_at` claim). */
export function mfaAgeSeconds(): number | null {
  const tok = useAuth.getState().accessToken
  if (!tok) return null
  try {
    const payload = JSON.parse(atob(tok.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))) as {
      mfa_at?: number
    }
    return payload.mfa_at ? Date.now() / 1000 - payload.mfa_at : null
  } catch {
    return null
  }
}

/* ───────────────────────── live (websocket) ───────────────────────── */

export interface AnalysisPing {
  symbol: string
  regime: Regime
  signals: Signal[]
  time: number
}

export interface LiveCandle {
  symbol: string
  tf: string
  candle: { time: number; open: number; high: number; low: number; close: number; volume: number }
}

export interface Veto {
  symbol: string
  strategy: string
  rejection: { code: string; ok: boolean; params: Record<string, string> } | null
  ts: number
}

interface LiveState {
  wsState: 'connecting' | 'open' | 'closed'
  authed: boolean
  rtt: number | null
  tickers: Record<string, Ticker>
  prevMid: Record<string, string>
  bot: BotStatus | null
  deck: Deck | null
  account: Account | null
  positions: Position[]
  notifications: Notification[]
  lastNotification: Notification | null
  analysis: Record<string, AnalysisPing>
  lastCandle: { symbol: string; tf: string; candle: LiveCandle['candle'] } | null
  heartbeat: number | null
  vetoes: Veto[]
  tradeVersion: number
  setWs: (s: LiveState['wsState']) => void
  apply: (topic: string, data: unknown) => void
  reset: () => void
}

const EMPTY = {
  authed: false,
  rtt: null,
  bot: null,
  deck: null as Deck | null,
  account: null,
  positions: [] as Position[],
  notifications: [] as Notification[],
  lastNotification: null as Notification | null,
  analysis: {} as Record<string, AnalysisPing>,
  lastCandle: null,
  heartbeat: null,
  vetoes: [] as Veto[],
}

export const useLive = create<LiveState>((set, get) => ({
  wsState: 'closed',
  tickers: {},
  prevMid: {},
  tradeVersion: 0,
  ...EMPTY,
  setWs: (wsState) => set({ wsState }),
  reset: () => set({ ...EMPTY }),
  apply: (topic, data) => {
    switch (topic) {
      case 'hello':
        set({ authed: Boolean((data as { authed: boolean }).authed) })
        break
      case 'tickers': {
        const prev: Record<string, string> = {}
        for (const [k, v] of Object.entries(get().tickers)) prev[k] = v.mid
        set({ tickers: data as Record<string, Ticker>, prevMid: prev })
        break
      }
      case 'bot':
        set({ bot: data as BotStatus })
        break
      case 'deck':
        set({ deck: data as Deck })
        break
      case 'account':
        set({ account: data as Account })
        break
      case 'positions':
        set({ positions: data as Position[] })
        break
      case 'notifications':
        set({ notifications: data as Notification[] })
        break
      case 'notification':
        set({
          notifications: [data as Notification, ...get().notifications].slice(0, 100),
          lastNotification: data as Notification,
        })
        break
      case 'analysis': {
        const a = data as AnalysisPing
        set({ analysis: { ...get().analysis, [a.symbol]: a } })
        break
      }
      case 'candle':
        set({ lastCandle: data as LiveState['lastCandle'] })
        break
      case 'heartbeat':
        set({ heartbeat: (data as { ts: number }).ts })
        break
      case 'veto':
        set({ vetoes: [{ ...(data as Omit<Veto, 'ts'>), ts: Date.now() / 1000 }, ...get().vetoes].slice(0, 30) })
        break
      case 'trade':
        set({ tradeVersion: get().tradeVersion + 1 })
        break
      case 'pong':
        if (typeof data === 'number') set({ rtt: Date.now() - data })
        break
    }
  },
}))

/* ───────────────────────── preferences ───────────────────────── */

export interface ChartLayers {
  ema: boolean
  bb: boolean
  levels: boolean
  zones: boolean
  structure: boolean
  positions: boolean
  signals: boolean
  volume: boolean
  candles3d: boolean
}

interface PrefsState {
  theme: 'dark' | 'light'
  sounds: boolean
  symbol: string | null
  tf: string
  layers: ChartLayers
  set: (p: Partial<Omit<PrefsState, 'set' | 'toggleLayer'>>) => void
  toggleLayer: (k: keyof ChartLayers) => void
}

export const usePrefs = create<PrefsState>()(
  persist(
    (set, get) => ({
      theme: 'dark',
      sounds: true,
      symbol: null,
      tf: '15m',
      layers: {
        ema: true,
        bb: false,
        levels: true,
        zones: false,
        structure: false,
        positions: true,
        signals: true,
        volume: true,
        candles3d: true,
      },
      set: (p) => set(p),
      toggleLayer: (k) => set({ layers: { ...get().layers, [k]: !get().layers[k] } }),
    }),
    {
      name: 'str.prefs',
      // v2 (calmer chart): reset chart layers once so zones/structure start hidden
      version: 2,
      migrate: (saved, version) => {
        const p = (saved ?? {}) as Partial<PrefsState>
        return (version < 2 ? { ...p, layers: undefined } : p) as PrefsState
      },
      // new chart layers get their defaults even when older saved prefs lack them
      merge: (saved, current) => {
        const p = (saved ?? {}) as Partial<PrefsState>
        return { ...current, ...p, layers: { ...current.layers, ...(p.layers ?? {}) } }
      },
    },
  ),
)

/* ───────────────────────── toasts ───────────────────────── */

export interface Toast {
  id: string
  level: 'info' | 'success' | 'warning' | 'error' | 'trade' | 'signal' | 'critical'
  title: string
  body?: string
}

interface ToastState {
  toasts: Toast[]
  push: (t: Omit<Toast, 'id'>) => void
  dismiss: (id: string) => void
}

export const useToasts = create<ToastState>((set, get) => ({
  toasts: [],
  push: (t) => {
    const id = Math.random().toString(36).slice(2)
    set({ toasts: [...get().toasts, { ...t, id }].slice(-4) })
    setTimeout(() => get().dismiss(id), t.level === 'critical' || t.level === 'error' ? 8000 : 4500)
  },
  dismiss: (id) => set({ toasts: get().toasts.filter((x) => x.id !== id) }),
}))

/* ───────────────────────── 2FA step-up ───────────────────────── */

interface StepUpState {
  open: boolean
  resolver: ((ok: boolean) => void) | null
  request: () => Promise<boolean>
  finish: (ok: boolean) => void
}

export const useStepUp = create<StepUpState>((set, get) => ({
  open: false,
  resolver: null,
  request: () =>
    new Promise<boolean>((resolve) => {
      get().resolver?.(false)
      set({ open: true, resolver: resolve })
    }),
  finish: (ok) => {
    get().resolver?.(ok)
    set({ open: false, resolver: null })
  },
}))
