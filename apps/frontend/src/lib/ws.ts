import { wsUrl } from './server'
import { useAuth, useLive } from './store'
import { openSocket, type SocketLike } from './transport'

/**
 * Resilient WebSocket client: exponential backoff with full jitter, heartbeat ping,
 * stale-connection detection and token re-auth on login/logout.
 * The token is sent as the first message, never in the URL (URLs end up in logs).
 */
class LiveSocket {
  private ws: SocketLike | null = null
  private attempt = 0
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null
  private pingTimer: ReturnType<typeof setInterval> | null = null
  private lastMsg = 0
  private stopped = true
  private sub: { symbol: string; tf: string } | null = null
  private token: string | null = null

  start(): void {
    if (!this.stopped) return
    this.stopped = false
    this.token = useAuth.getState().accessToken
    useAuth.subscribe((s) => {
      // reconnect only when the *identity* changes (login/logout), not on every refresh rotation
      const had = Boolean(this.token)
      const has = Boolean(s.accessToken)
      this.token = s.accessToken
      if (had !== has) this.restart()
    })
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible' && this.ws?.readyState !== WebSocket.OPEN) this.restart()
    })
    window.addEventListener('online', () => this.restart())
    this.connect()
  }

  subscribe(symbol: string, tf: string): void {
    this.sub = { symbol, tf }
    this.send({ type: 'subscribe', symbol, tf })
  }

  private send(msg: unknown): void {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(msg))
  }

  private restart(): void {
    if (this.stopped) return
    this.attempt = 0
    this.cleanup()
    useLive.getState().reset()
    this.connect()
  }

  private cleanup(): void {
    if (this.reconnectTimer) clearTimeout(this.reconnectTimer)
    if (this.pingTimer) clearInterval(this.pingTimer)
    this.reconnectTimer = null
    this.pingTimer = null
    if (this.ws) {
      this.ws.onclose = null
      this.ws.onmessage = null
      this.ws.onerror = null
      this.ws.close()
      this.ws = null
    }
  }

  private connect(): void {
    const live = useLive.getState()
    live.setWs('connecting')
    const ws = openSocket(wsUrl())
    this.ws = ws

    ws.onopen = () => {
      this.attempt = 0
      this.lastMsg = Date.now()
      const token = useAuth.getState().accessToken
      ws.send(JSON.stringify(token ? { type: 'auth', token } : { type: 'guest' }))
      if (this.sub) ws.send(JSON.stringify({ type: 'subscribe', ...this.sub }))
      useLive.getState().setWs('open')
      this.pingTimer = setInterval(() => {
        if (Date.now() - this.lastMsg > 30_000) {
          ws.close() // stale: no data for 30 s → force reconnect
          return
        }
        this.send({ type: 'ping', ts: Date.now() })
      }, 10_000)
    }

    ws.onmessage = (ev: MessageEvent<string>) => {
      this.lastMsg = Date.now()
      try {
        const m = JSON.parse(ev.data) as { topic: string; data: unknown }
        useLive.getState().apply(m.topic, m.data)
      } catch {
        /* ignore malformed */
      }
    }

    ws.onclose = () => {
      if (this.pingTimer) clearInterval(this.pingTimer)
      this.pingTimer = null
      useLive.getState().setWs('closed')
      this.scheduleReconnect()
    }
    ws.onerror = () => ws.close()
  }

  private scheduleReconnect(): void {
    if (this.stopped) return
    const cap = Math.min(15_000, 500 * 2 ** this.attempt)
    const delay = cap / 2 + Math.random() * (cap / 2) // jitter avoids thundering herd after server restart
    this.attempt += 1
    this.reconnectTimer = setTimeout(() => this.connect(), delay)
  }
}

export const live = new LiveSocket()
