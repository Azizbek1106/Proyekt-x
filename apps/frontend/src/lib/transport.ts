import { DeviceSocket, deviceFetch } from './device/client'

/**
 * fetch / WebSocket that also reach the robot running inside the app (`device://` URLs, see lib/device).
 * Everything else goes to the network as usual.
 */
export function netFetch(url: string, init?: RequestInit): Promise<Response> {
  return url.startsWith('device://') ? deviceFetch(url, init) : fetch(url, init)
}

/** The part of WebSocket the live client uses. */
export interface SocketLike {
  readonly readyState: number
  onopen: ((ev: Event) => void) | null
  onmessage: ((ev: MessageEvent<string>) => void) | null
  onclose: ((ev: CloseEvent) => void) | null
  onerror: ((ev: Event) => void) | null
  send(data: string): void
  close(): void
}

export function openSocket(url: string): SocketLike {
  return url.startsWith('device://') ? new DeviceSocket(url) : new WebSocket(url)
}
