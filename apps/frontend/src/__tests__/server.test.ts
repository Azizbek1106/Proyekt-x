import { afterEach, describe, expect, it } from 'vitest'
import { apiBase, DEVICE, isDeviceMode, isInsecure, needsServer, normalizeServerUrl, setServerUrl, wsUrl } from '@/lib/server'

const g = globalThis as { Capacitor?: unknown }

afterEach(() => {
  localStorage.clear()
  delete g.Capacitor
})

describe('normalizeServerUrl', () => {
  it.each([
    ['1-2-3-4.sslip.io', 'https://1-2-3-4.sslip.io'],
    ['  https://My.Host/  ', 'https://my.host'],
    ['https://my.host/api/v1', 'https://my.host'],
    ['http://1.2.3.4:8080', 'http://1.2.3.4:8080'],
    ['1.2.3.4:8080', 'https://1.2.3.4:8080'],
  ])('%s → %s', (input, out) => expect(normalizeServerUrl(input)).toBe(out))

  it.each(['', '   ', 'https://', 'https://user:pass@host', 'ht!tp://x y'])('rejects %j', (input) =>
    expect(normalizeServerUrl(input)).toBeNull(),
  )
})

describe('base URLs', () => {
  it('same origin in the browser', () => {
    expect(apiBase()).toBe('/api/v1')
    expect(wsUrl()).toMatch(/^wss?:\/\/[^/]+\/ws$/)
    expect(needsServer()).toBe(false)
  })

  it('configured server in the Android app', () => {
    g.Capacitor = { isNativePlatform: () => true }
    expect(needsServer()).toBe(true)
    setServerUrl('https://bot.example.com')
    expect(needsServer()).toBe(false)
    expect(apiBase()).toBe('https://bot.example.com/api/v1')
    expect(wsUrl()).toBe('wss://bot.example.com/ws')
    setServerUrl('http://1.2.3.4:8080')
    expect(wsUrl()).toBe('ws://1.2.3.4:8080/ws')
  })

  it('robot inside the app (device mode)', () => {
    g.Capacitor = { isNativePlatform: () => true }
    setServerUrl(DEVICE)
    expect(isDeviceMode()).toBe(true)
    expect(needsServer()).toBe(false)
    expect(apiBase()).toBe('device://robot/api/v1')
    expect(wsUrl()).toBe('device://robot/ws')
  })

  it('flags plain http except localhost', () => {
    expect(isInsecure('http://1.2.3.4:8080')).toBe(true)
    expect(isInsecure('https://1.2.3.4')).toBe(false)
    expect(isInsecure('http://localhost:8000')).toBe(false)
  })
})
