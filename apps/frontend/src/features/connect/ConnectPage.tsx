import { motion } from 'framer-motion'
import { Check, CheckCircle2, Server, ShieldAlert, Smartphone, TriangleAlert } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { LANGS } from '@/i18n'
import { deviceAvailable } from '@/lib/device/client'
import { cn } from '@/lib/format'
import { asset, DEVICE, isDeviceMode, isInsecure, normalizeServerUrl, probeServer, serverUrl, setServerUrl, type ServerHealth } from '@/lib/server'
import { useAuth } from '@/lib/store'
import { Badge, Button, Field, Segmented } from '@/ui/controls'
import { Card } from '@/ui/Card'
import { Backdrop, Disclaimer } from '@/ui/Shell'

type Probe = { url: string; health: ServerHealth } | { url: string; error: 'invalid' | 'unreachable' | 'notRobot' }

/** The robot can also run inside the app itself (demo only) when this build carries the Python runtime. */
function DeviceCard({ current }: { current: boolean }) {
  const { t } = useTranslation()
  const points = t('device.points', { returnObjects: true }) as string[]
  const start = () => {
    if (!current) {
      useAuth.getState().clear() // tokens belong to the previous server
      setServerUrl(DEVICE)
    }
    window.location.replace(asset(''))
  }
  return (
    <Card className="w-full max-w-md">
      <div className="mb-3 flex items-start gap-3">
        <div className="bg-accent/12 text-accent mt-0.5 grid size-10 shrink-0 place-items-center rounded-xl">
          <Smartphone className="size-5" />
        </div>
        <div className="min-w-0">
          <h2 className="flex flex-wrap items-center gap-2 text-lg font-semibold">
            {t('device.title')} <Badge tone="info">{t('app.demo')}</Badge>
          </h2>
          <p className="text-muted text-sm">{t('device.subtitle')}</p>
        </div>
      </div>
      <ul className="mb-4 space-y-1.5 text-sm">
        {points.map((p) => (
          <li key={p} className="flex items-start gap-2">
            <Check className="text-accent mt-0.5 size-4 shrink-0" />
            <span>{p}</span>
          </li>
        ))}
      </ul>
      <Button variant="primary" className="w-full" onClick={start}>
        {current ? t('device.continue') : t('device.start')}
      </Button>
    </Card>
  )
}

/** First screen of the Android app: run the robot here (demo), or which server runs my robot? */
export default function ConnectPage() {
  const { t, i18n } = useTranslation()
  const device = isDeviceMode()
  const current = device ? '' : serverUrl()
  const [input, setInput] = useState(current.replace(/^https:\/\//, ''))
  const [busy, setBusy] = useState(false)
  const [probe, setProbe] = useState<Probe | null>(null)
  const [canRunHere, setCanRunHere] = useState(device)

  useEffect(() => {
    void deviceAvailable().then((ok) => ok && setCanRunHere(true))
  }, [])

  const check = async (e?: React.FormEvent) => {
    e?.preventDefault()
    const url = normalizeServerUrl(input)
    if (!url) {
      setProbe({ url: input, error: 'invalid' })
      return
    }
    setBusy(true)
    try {
      setProbe({ url, health: await probeServer(url) })
    } catch (err) {
      setProbe({ url, error: err instanceof Error && err.message === 'not_robot' ? 'notRobot' : 'unreachable' })
    } finally {
      setBusy(false)
    }
  }

  const connect = (url: string) => {
    if (url !== current) useAuth.getState().clear() // tokens belong to the previous server
    setServerUrl(url)
    window.location.replace(asset('login')) // fresh start: API client, socket and caches all use the new server
  }

  const ok = probe && 'health' in probe ? probe : null
  const insecure = probe ? isInsecure(probe.url) : false

  return (
    <div className="relative min-h-full">
      <Backdrop />
      <div className="relative z-10 flex min-h-dvh flex-col items-center justify-center px-4 py-10">
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.3 }} className="mb-7 flex flex-col items-center text-center">
          <img src={asset('favicon.svg')} alt="" className="mb-4 size-12 rounded-xl" />
          <h1 className="text-2xl font-semibold tracking-tight">CIBER TRADE</h1>
        </motion.div>

        {canRunHere && (
          <>
            <DeviceCard current={device} />
            <p className="text-muted my-4 max-w-md px-2 text-center text-sm">{t('device.orServer')}</p>
          </>
        )}

        <Card className="w-full max-w-md">
          <div className="mb-4 flex items-start gap-3">
            <div className="bg-accent/12 text-accent mt-0.5 grid size-10 shrink-0 place-items-center rounded-xl">
              <Server className="size-5" />
            </div>
            <div className="min-w-0">
              <h2 className="text-lg font-semibold">{t('connect.title')}</h2>
              <p className="text-muted text-sm">{t('connect.subtitle')}</p>
            </div>
          </div>

          <form onSubmit={check} className="space-y-3">
            <Field label={t('connect.address')}>
              <input
                className="field"
                value={input}
                onChange={(e) => {
                  setInput(e.target.value)
                  setProbe(null)
                }}
                placeholder={t('connect.placeholder')}
                inputMode="url"
                autoCapitalize="none"
                autoCorrect="off"
                spellCheck={false}
                autoFocus={!current && !canRunHere}
              />
            </Field>

            {probe && 'error' in probe && (
              <p role="alert" className="text-bear flex items-start gap-2 text-sm">
                <TriangleAlert className="mt-0.5 size-4 shrink-0" />
                {t(`connect.${probe.error}`)}
              </p>
            )}

            {ok && (
              <motion.div
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                className="rounded-2xl bg-[color-mix(in_oklab,var(--fg)_5%,transparent)] p-3 ring-1 ring-[var(--hairline)]"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <CheckCircle2 className={cn('size-5', ok.health.status === 'ok' ? 'text-bull' : 'text-amber-400')} />
                  <span className="font-semibold">{ok.health.status === 'ok' ? t('connect.found') : t('connect.degraded')}</span>
                  <Badge tone={ok.health.demo_mode ? 'info' : 'bear'}>{ok.health.demo_mode ? t('app.demo') : t('app.real')}</Badge>
                </div>
                <p className="text-muted mt-1 text-sm">
                  {t('connect.broker', { name: ok.health.broker.name })} · {ok.url}
                </p>
              </motion.div>
            )}

            {insecure && (
              <p className="flex items-start gap-2 rounded-2xl bg-amber-400/10 p-3 text-sm text-amber-300">
                <ShieldAlert className="mt-0.5 size-4 shrink-0" />
                {t('connect.insecure')}
              </p>
            )}

            {current && ok && ok.url !== current && <p className="text-muted text-xs">{t('connect.changeWarn')}</p>}

            <div className="flex gap-2 pt-1">
              <Button type="submit" variant={ok ? 'subtle' : 'primary'} className="flex-1" loading={busy} disabled={!input.trim()}>
                {t('connect.check')}
              </Button>
              {ok && (
                <Button type="button" variant="primary" className="flex-1" onClick={() => connect(ok.url)}>
                  {t('connect.connect')}
                </Button>
              )}
            </div>
          </form>

          <div className={cn('border-hairline mt-5 border-t pt-4', canRunHere && 'hidden')}>
            <p className="text-sm font-semibold">{t('connect.noServer')}</p>
            <p className="text-muted mt-1 text-sm">{t('connect.noServerHint')}</p>
          </div>
        </Card>

        <div className="mt-5">
          <Segmented
            size="sm"
            value={i18n.language as (typeof LANGS)[number]['code']}
            onChange={(v) => void i18n.changeLanguage(v)}
            options={LANGS.map((l) => ({ value: l.code, label: l.short }))}
          />
        </div>
        <div className="mt-6 max-w-md">
          <Disclaimer />
        </div>
      </div>
    </div>
  )
}
