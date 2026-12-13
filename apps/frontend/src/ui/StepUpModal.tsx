import { ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { post } from '@/lib/api'
import { errorText } from '@/lib/hooks'
import { useAuth, useStepUp } from '@/lib/store'
import type { Tokens } from '@/lib/types'
import { Button } from './controls'
import { Sheet } from './Sheet'

/** Global 2FA step-up prompt, opened by the API client when a real-money action needs it. */
export function StepUpModal() {
  const { t } = useTranslation()
  const open = useStepUp((s) => s.open)
  const finish = useStepUp((s) => s.finish)
  const [code, setCode] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const submit = async () => {
    setBusy(true)
    setErr(null)
    try {
      const tokens = await post<Tokens>('/auth/2fa/verify', { code: code.trim() })
      useAuth.getState().setSession(tokens)
      setCode('')
      finish(true)
    } catch (e) {
      setErr(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Sheet open={open} onClose={() => finish(false)} title={t('settings.stepUp')}>
      <div className="flex flex-col items-center gap-4 py-2 text-center">
        <span className="bg-accent/12 text-accent grid size-12 place-items-center rounded-xl">
          <ShieldCheck className="size-6" />
        </span>
        <p className="text-muted text-sm">{t('settings.stepUpText')}</p>
        <input
          autoFocus
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={16}
          value={code}
          onChange={(e) => setCode(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && code.length >= 6 && submit()}
          className="field tabular max-w-[220px] text-center text-2xl tracking-[0.4em]"
          placeholder="••••••"
        />
        {err && <p className="text-bear text-sm">{err}</p>}
        <Button variant="primary" size="lg" className="w-full max-w-[220px]" loading={busy} disabled={code.length < 6} onClick={submit}>
          {t('app.confirm')}
        </Button>
      </div>
    </Sheet>
  )
}
