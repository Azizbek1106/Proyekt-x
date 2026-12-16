import { afterEach, describe, expect, it, vi } from 'vitest'
import { bootEnv, keyHint, loadKeys, removeKeys, saveKeys, validKeys } from '@/lib/vault'

// stands in for the Android Keystore plugin
const items = new Map<string, string>()
vi.mock('capacitor-secure-storage-plugin', () => ({
  SecureStoragePlugin: {
    get: ({ key }: { key: string }) =>
      items.has(key) ? Promise.resolve({ value: items.get(key) as string }) : Promise.reject(new Error('Item with given key does not exist')),
    set: ({ key, value }: { key: string; value: string }) => (items.set(key, value), Promise.resolve({ value: true })),
    remove: ({ key }: { key: string }) => Promise.resolve({ value: items.delete(key) }),
  },
}))

const g = globalThis as { Capacitor?: unknown }
const KEY = 'A'.repeat(60) + 'wxyz'
const SECRET = 'b'.repeat(64)

afterEach(() => {
  items.clear()
  delete g.Capacitor
})

describe('vault', () => {
  it('refuses to keep keys in a browser (no secure storage there)', async () => {
    await expect(saveKeys({ apiKey: KEY, secret: SECRET })).rejects.toThrow('vault_unavailable')
    expect(await loadKeys()).toBeNull()
    expect(await bootEnv()).toEqual({})
    expect(items.size).toBe(0)
  })

  it('keeps testnet keys in the app and hands them to the on-device backend at start', async () => {
    g.Capacitor = { isNativePlatform: () => true }
    expect(await bootEnv()).toEqual({}) // nothing saved → the demo account
    await saveKeys({ apiKey: `  ${KEY} `, secret: SECRET })
    const k = await loadKeys()
    expect(k).toEqual({ apiKey: KEY, secret: SECRET })
    expect(keyHint(k)).toBe('…wxyz')
    expect(await bootEnv()).toEqual({ BROKER: 'binance', BINANCE_TESTNET: 'true', BINANCE_API_KEY: KEY, BINANCE_API_SECRET: SECRET })
    await removeKeys()
    expect(await loadKeys()).toBeNull()
  })

  it('checks the key format before saving', async () => {
    g.Capacitor = { isNativePlatform: () => true }
    expect(validKeys({ apiKey: KEY, secret: SECRET })).toBe(true)
    expect(validKeys({ apiKey: 'short', secret: SECRET })).toBe(false)
    expect(validKeys({ apiKey: KEY, secret: KEY })).toBe(false)
    expect(validKeys({ apiKey: KEY, secret: `${SECRET} x` })).toBe(false)
    await expect(saveKeys({ apiKey: 'nope', secret: SECRET })).rejects.toThrow('invalid_keys')
  })
})
