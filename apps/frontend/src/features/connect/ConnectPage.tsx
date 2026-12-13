import { motion } from 'framer-motion'
import { CheckCircle2, Server, ShieldAlert, TriangleAlert } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { LANGS } from '@/i18n'
import { cn } from '@/lib/format'
import { isInsecure, normalizeServerUrl, probeServer, serverUrl, setServerUrl, type ServerHealth } from '@/lib/server'
import { useAuth } from '@/lib/store'
import { Badge, Button, Field, Segmented } from '@/ui/controls'
import { GlassCard } from '@/ui/Glass'
import { Background, Disclaimer } from '@/ui/Shell'

type Probe = { url: string; health: ServerHealth } | { url: string; error: 'invalid' | 'unreachable' | 'notRobot' }

/** First screen of the Android app: which server runs my robot? */
export default function ConnectPage() {
  const { t, i18n } = useTranslation()
  const current = serverUrl()
  const [input, setInput] = useState(current.replace(/^https:\/\//, ''))
  const [busy, setBusy] = useState(false)
  const [probe, setProbe] = useState<Probe | null>(null)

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
    window.location.replace('/login') // fresh start: API client, socket and caches all use the new server
  }

  const ok = probe && 'health' in probe ? probe : null
  const insecure = probe ? isInsecure(probe.url) : false

  return (
    <div className="relative min-h-full">
      <Background />
      <div className="relative z-10 flex min-h-dvh flex-col items-center justify-center px-4 py-10">
        <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="mb-6 flex flex-col items-center text-center">
          <img src="/favicon.svg" alt="" className="mb-4 size-16 rounded-[22px] shadow-[0_20px_50px_-15px_rgba(139,92,246,0.7)]" />
          <h1 className="text-3xl font-bold tracking-tight">
            Super Trading <span className="text-gradient">Robot</span>
          </h1>
        </motion.div>

        <GlassCard className="w-full max-w-md" tilt={false}>
          <div className="mb-4 flex items-start gap-3">
            <div className="bg-accent mt-0.5 grid size-10 shrink-0 place-items-center rounded-2xl text-white">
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
                autoFocus={!current}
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

          <div className="border-hairline mt-5 border-t pt-4">
            <p className="text-sm font-semibold">{t('connect.noServer')}</p>
            <p className="text-muted mt-1 text-sm">{t('connect.noServerHint')}</p>
          </div>
        </GlassCard>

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
