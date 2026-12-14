import { motion } from 'framer-motion'
import { Cpu, TriangleAlert } from 'lucide-react'
import type { ReactNode } from 'react'
import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { bootDevice, deviceSession, onBootProgress, resetDevice } from '@/lib/device/client'
import type { BootStep } from '@/lib/device/protocol'
import { asset, setServerUrl } from '@/lib/server'
import { useAuth } from '@/lib/store'
import { live } from '@/lib/ws'
import { Card } from '@/ui/Card'
import { Button, ProgressBar } from '@/ui/controls'
import { Backdrop, Disclaimer } from '@/ui/Shell'

type State = { kind: 'boot' } | { kind: 'ready' } | { kind: 'error'; message: string }

/**
 * Device mode: start the robot inside the app (Python in WebAssembly), sign in to it, then show the app.
 * First start takes a while (≈10–30 s on a phone); the browser caches the runtime for later.
 */
export function DeviceGate({ children }: { children: ReactNode }) {
  const { t } = useTranslation()
  const user = useAuth((s) => s.user)
  const [state, setState] = useState<State>({ kind: 'boot' })
  const [step, setStep] = useState<{ step: BootStep; pct: number }>({ step: 'python', pct: 0 })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => onBootProgress((s, pct) => setStep({ step: s, pct })), [])

  // the account is ensured whenever there is none (first start, expired refresh token, reset)
  useEffect(() => {
    if (state.kind === 'error' || (user && state.kind === 'ready')) return
    void (async () => {
      try {
        await bootDevice()
        if (!useAuth.getState().user) useAuth.getState().setSession(await deviceSession(), true)
        setState({ kind: 'ready' })
        live.start()
      } catch (e) {
        setState({ kind: 'error', message: e instanceof Error ? e.message : String(e) })
      }
    })()
  }, [user, attempt, state.kind])

  const retry = useCallback(() => {
    setState({ kind: 'boot' })
    setAttempt((a) => a + 1)
  }, [])

  if (state.kind === 'ready' && user) return <>{children}</>

  const lost = state.kind === 'error' && state.message === 'device_account_lost'
  return (
    <div className="relative min-h-full">
      <Backdrop />
      <div className="relative z-10 flex min-h-dvh flex-col items-center justify-center px-4 py-10">
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.3 }} className="mb-7 flex flex-col items-center text-center">
          <img src={asset('favicon.svg')} alt="" className="mb-4 size-12 rounded-xl" />
          <h1 className="text-2xl font-semibold tracking-tight">CIBER TRADE</h1>
        </motion.div>

        <Card className="w-full max-w-md">
          {state.kind !== 'error' ? (
            <div aria-live="polite">
              <div className="mb-4 flex items-start gap-3">
                <div className="bg-accent/12 text-accent mt-0.5 grid size-10 shrink-0 place-items-center rounded-xl">
                  <Cpu className="size-5" />
                </div>
                <div className="min-w-0">
                  <h2 className="text-lg font-semibold">{t('device.starting')}</h2>
                  <p className="text-muted text-sm">{t(`device.step.${step.step}`)}</p>
                </div>
              </div>
              <ProgressBar value={Math.max(step.pct, 2)} />
              <p className="text-muted mt-3 text-xs">{t('device.firstStart')}</p>
            </div>
          ) : (
            <div role="alert">
              <div className="mb-3 flex items-start gap-3">
                <TriangleAlert className="text-bear mt-0.5 size-5 shrink-0" />
                <div className="min-w-0">
                  <h2 className="font-semibold">{lost ? t('device.lostTitle') : t('device.failed')}</h2>
                  <p className="text-muted mt-1 text-sm">{lost ? t('device.lostHint') : t('device.failedHint')}</p>
                  {!lost && <p className="text-muted mt-2 font-mono text-xs break-all">{state.message}</p>}
                </div>
              </div>
              <div className="flex flex-wrap gap-2 pt-1">
                {lost ? (
                  <Button
                    variant="danger"
                    onClick={async () => {
                      await resetDevice()
                      retry()
                    }}
                  >
                    {t('device.reset')}
                  </Button>
                ) : (
                  <Button variant="primary" onClick={retry}>
                    {t('app.retry')}
                  </Button>
                )}
                <Button
                  variant="ghost"
                  onClick={() => {
                    useAuth.getState().clear()
                    setServerUrl(null)
                    window.location.replace(asset('connect'))
                  }}
                >
                  {t('device.useServer')}
                </Button>
              </div>
            </div>
          )}
        </Card>
        <div className="mt-6 max-w-md">
          <Disclaimer />
        </div>
      </div>
    </div>
  )
}
