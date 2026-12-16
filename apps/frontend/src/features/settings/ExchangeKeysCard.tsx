import { KeyRound, ShieldCheck, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { deviceBrokerError } from '@/lib/device/client'
import { cn } from '@/lib/format'
import { useLive } from '@/lib/store'
import { type ExchangeKeys, keyHint, loadKeys, removeKeys, saveKeys, validKeys, vaultAvailable } from '@/lib/vault'
import { Card, CardHeader } from '@/ui/Card'
import { Button, Field } from '@/ui/controls'

const input = 'bg-sunken w-full rounded-xl px-3 py-2.5 font-mono text-sm ring-1 ring-[var(--border)] outline-none focus:ring-accent/60'

/** On the phone: Binance **testnet** keys (test money) kept in the Android Keystore.
 *  The AI then trades on Binance's test exchange with stops held by the exchange. Real money is not
 *  traded from the phone. Keys are never shown again in full and never leave the phone. */
export function ExchangeKeysCard() {
  const { t } = useTranslation()
  const broker = useLive((s) => s.bot?.broker)
  const [saved, setSaved] = useState<ExchangeKeys | null | undefined>(undefined)
  const [form, setForm] = useState<ExchangeKeys>({ apiKey: '', secret: '' })
  const [tradeOnly, setTradeOnly] = useState(false)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const available = vaultAvailable()
  const startErr = deviceBrokerError()

  useEffect(() => {
    void loadKeys().then(setSaved)
  }, [])

  const restart = () => window.location.reload() // the on-device backend reads the keys at start

  async function onSave() {
    setErr(null)
    setBusy(true)
    try {
      await saveKeys(form)
      setForm({ apiKey: '', secret: '' })
      restart()
    } catch (e) {
      setErr(e instanceof Error && e.message === 'invalid_keys' ? t('keys.invalid') : t('keys.saveFailed'))
      setBusy(false)
    }
  }

  async function onRemove() {
    setBusy(true)
    await removeKeys()
    restart()
  }

  const clean = { apiKey: form.apiKey.trim(), secret: form.secret.trim() }
  const active = broker === 'binance-testnet'

  return (
    <Card id="keys">
      <CardHeader icon={<KeyRound className="size-4" />} title={t('keys.title')} />
      <p className="text-muted text-xs">{t('keys.intro')}</p>

      {!available ? (
        <p className="bg-sunken mt-3 rounded-xl p-3 text-xs">{t('keys.apkOnly')}</p>
      ) : saved === undefined ? null : saved ? (
        <>
          <div className="mt-3 flex items-center gap-2 text-sm">
            <span className={cn('size-2 shrink-0 rounded-full', active ? 'bg-bull' : startErr ? 'bg-bear' : 'bg-amber-400')} />
            <span className={cn(startErr && !active && 'text-bear')}>
              {active ? t('keys.active', { hint: keyHint(saved) }) : startErr ? t(`keys.err.${startErr.code}`, { defaultValue: t('keys.err.failed') }) : t('keys.waiting')}
            </span>
          </div>
          {startErr && !active && <p className="text-muted mt-1 text-[11px]">{t('keys.fallback')}</p>}
          <div className="mt-3 flex flex-wrap gap-2">
            <Button size="sm" icon={<Trash2 className="size-4" />} loading={busy} onClick={() => void onRemove()}>
              {t('keys.remove')}
            </Button>
            {startErr && !active && (
              <Button size="sm" variant="subtle" onClick={restart}>
                {t('keys.retry')}
              </Button>
            )}
          </div>
        </>
      ) : (
        <div className="mt-3 space-y-3">
          <ol className="text-muted list-decimal space-y-0.5 pl-4 text-[11px] leading-snug">
            <li>{t('keys.how1')}</li>
            <li>{t('keys.how2')}</li>
            <li>{t('keys.how3')}</li>
          </ol>
          <Field label="API Key">
            <input className={input} value={form.apiKey} autoComplete="off" autoCapitalize="off" spellCheck={false} onChange={(e) => setForm({ ...form, apiKey: e.target.value })} />
          </Field>
          <Field label="Secret Key">
            <input className={input} type="password" value={form.secret} autoComplete="off" autoCapitalize="off" spellCheck={false} onChange={(e) => setForm({ ...form, secret: e.target.value })} />
          </Field>
          <label className="flex items-start gap-2 text-xs">
            <input type="checkbox" className="mt-0.5" checked={tradeOnly} onChange={(e) => setTradeOnly(e.target.checked)} />
            <span>{t('keys.tradeOnly')}</span>
          </label>
          {err && <p className="text-bear text-xs">{err}</p>}
          <Button variant="primary" className="w-full" icon={<ShieldCheck className="size-4" />} loading={busy} disabled={!tradeOnly || !validKeys(clean)} onClick={() => void onSave()}>
            {t('keys.save')}
          </Button>
        </div>
      )}
      <p className="text-muted border-hairline mt-4 border-t pt-3 text-[11px]">{t('keys.safety')}</p>
    </Card>
  )
}
