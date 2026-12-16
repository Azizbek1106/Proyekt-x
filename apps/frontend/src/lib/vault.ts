/**
 * Exchange keys on the phone, kept in the Android Keystore (capacitor-secure-storage-plugin: an RSA key
 * that never leaves the Keystore encrypts the value; only the ciphertext is stored).
 *
 * Only the APK can keep keys safely. The plugin's web fallback is plain localStorage, so in a browser
 * (GitHub Pages, desktop) the vault refuses to store anything.
 *
 * The keys go from here straight to the on-device backend at start (`bootEnv`). They are never sent to a
 * server, never logged and never shown again in full (only the last 4 characters of the API key).
 * Testnet only: real money is not traded from the phone.
 */
import { isNativeApp } from './server'

const SLOT = 'ct.binance.testnet'
const KEY_RE = /^[A-Za-z0-9]{32,128}$/

export interface ExchangeKeys {
  apiKey: string
  secret: string
}

export function vaultAvailable(): boolean {
  return isNativeApp()
}

export function validKeys(k: ExchangeKeys): boolean {
  return KEY_RE.test(k.apiKey) && KEY_RE.test(k.secret) && k.apiKey !== k.secret
}

async function store() {
  const { SecureStoragePlugin } = await import('capacitor-secure-storage-plugin')
  return SecureStoragePlugin
}

export async function loadKeys(): Promise<ExchangeKeys | null> {
  if (!vaultAvailable()) return null
  try {
    const { value } = await (await store()).get({ key: SLOT })
    const k = JSON.parse(value) as Partial<ExchangeKeys>
    return typeof k.apiKey === 'string' && typeof k.secret === 'string' ? { apiKey: k.apiKey, secret: k.secret } : null
  } catch {
    return null // nothing saved (the plugin throws for a missing item) or unreadable
  }
}

export async function saveKeys(k: ExchangeKeys): Promise<void> {
  if (!vaultAvailable()) throw new Error('vault_unavailable')
  const clean = { apiKey: k.apiKey.trim(), secret: k.secret.trim() }
  if (!validKeys(clean)) throw new Error('invalid_keys')
  await (await store()).set({ key: SLOT, value: JSON.stringify(clean) })
}

export async function removeKeys(): Promise<void> {
  if (!vaultAvailable()) return
  try {
    await (await store()).remove({ key: SLOT })
  } catch {
    /* already gone */
  }
}

/** "…abcd": enough to recognise the key, never enough to use it. */
export function keyHint(k: ExchangeKeys | null): string | null {
  return k ? `…${k.apiKey.slice(-4)}` : null
}

/** Settings for the on-device backend: Binance testnet when keys are saved, else the demo account. */
export async function bootEnv(): Promise<Record<string, string>> {
  const k = await loadKeys()
  if (!k) return {}
  return { BROKER: 'binance', BINANCE_TESTNET: 'true', BINANCE_API_KEY: k.apiKey, BINANCE_API_SECRET: k.secret }
}
