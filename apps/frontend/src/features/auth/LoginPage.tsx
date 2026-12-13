import { AnimatePresence, motion } from 'framer-motion'
import { Eye, EyeOff, KeyRound, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { LANGS } from '@/i18n'
import { ApiError, api } from '@/lib/api'
import { errorText } from '@/lib/hooks'
import { isNativeApp, serverUrl } from '@/lib/server'
import { useAuth } from '@/lib/store'
import type { Lang, Tokens } from '@/lib/types'
import { Button, Field, Segmented } from '@/ui/controls'
import { GlassCard } from '@/ui/Glass'
import { Background, Disclaimer } from '@/ui/Shell'

export default function LoginPage() {
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const loc = useLocation()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [totp, setTotp] = useState('')
  const [needTotp, setNeedTotp] = useState(false)
  const [remember, setRemember] = useState(true)
  const [show, setShow] = useState(false)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setErr(null)
    try {
      const body =
        mode === 'login'
          ? { email, password, totp_code: needTotp ? totp.trim() : undefined }
          : { email, password, language: i18n.language as Lang }
      const tokens = await api<Tokens>(`/auth/${mode}`, { method: 'POST', body, auth: false })
      useAuth.getState().setSession(tokens, remember)
      const from = (loc.state as { from?: string } | null)?.from
      nav(from && from !== '/login' ? from : '/', { replace: true })
    } catch (e2) {
      if (e2 instanceof ApiError && e2.code === 'totp_required') {
        setNeedTotp(true)
        setErr(null)
      } else setErr(errorText(e2))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="relative min-h-full">
      <Background />
      <div className="relative z-10 flex min-h-dvh flex-col items-center justify-center px-4 py-10">
        <motion.div initial={{ opacity: 0, y: -10 }} animate={{ opacity: 1, y: 0 }} className="mb-6 flex flex-col items-center text-center">
          <img src="/favicon.svg" alt="" className="mb-4 size-16 rounded-[22px] shadow-[0_20px_50px_-15px_rgba(139,92,246,0.7)]" />
          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">
            Super Trading <span className="text-gradient">Robot</span>
          </h1>
          <p className="text-muted mt-2 text-sm">{t('app.tagline')}</p>
        </motion.div>

        <GlassCard className="w-full max-w-sm !p-6" tilt={false}>
          <div className="mb-5 flex justify-center">
            <Segmented
              value={mode}
              onChange={(m) => {
                setMode(m)
                setErr(null)
                setNeedTotp(false)
              }}
              options={[
                { value: 'login', label: t('auth.login') },
                { value: 'register', label: t('auth.register') },
              ]}
            />
          </div>
          <form onSubmit={submit} className="space-y-3.5">
            <Field label={t('auth.email')}>
              <input className="field" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </Field>
            <Field label={t('auth.password')} hint={mode === 'register' ? t('auth.passwordRules') : undefined}>
              <div className="relative">
                <input
                  className="field pr-10"
                  type={show ? 'text' : 'password'}
                  autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                  required
                  minLength={mode === 'register' ? 8 : 1}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
                <button type="button" onClick={() => setShow(!show)} className="text-muted absolute top-1/2 right-3 -translate-y-1/2" aria-label="show password">
                  {show ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                </button>
              </div>
            </Field>
            <AnimatePresence>
              {needTotp && (
                <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }}>
                  <Field label={t('auth.totp')} hint={t('auth.totpHint')}>
                    <input
                      autoFocus
                      className="field tabular text-center text-lg tracking-[0.3em]"
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      maxLength={16}
                      value={totp}
                      onChange={(e) => setTotp(e.target.value)}
                    />
                  </Field>
                </motion.div>
              )}
            </AnimatePresence>
            <label className="text-muted flex items-center gap-2 text-sm">
              <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} className="size-4 accent-[var(--color-violet)]" />
              {t('auth.remember')}
            </label>
            {err && (
              <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="text-bear text-sm" role="alert">
                {err}
              </motion.p>
            )}
            <Button
              type="submit"
              variant="primary"
              size="lg"
              className="w-full"
              loading={busy}
              icon={needTotp ? <ShieldCheck className="size-4" /> : <KeyRound className="size-4" />}
            >
              {mode === 'login' ? t('auth.login') : t('auth.register')}
            </Button>
            {mode === 'register' && <p className="text-muted text-center text-xs">{t('auth.firstUserAdmin')}</p>}
          </form>
        </GlassCard>

        <div className="mt-5 flex flex-col items-center gap-3">
          <Link to="/chart" className="text-muted text-sm underline-offset-4 hover:text-[var(--fg)] hover:underline">
            {t('auth.guest')} →
          </Link>
          <div className="flex gap-1">
            {LANGS.map((l) => (
              <button
                key={l.code}
                onClick={() => void i18n.changeLanguage(l.code)}
                className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                  i18n.language === l.code ? 'bg-[color-mix(in_oklab,var(--fg)_12%,transparent)]' : 'text-muted hover:text-[var(--fg)]'
                }`}
              >
                {l.label}
              </button>
            ))}
          </div>
        </div>
        {isNativeApp() && (
          <Link to="/connect" className="text-muted mb-4 text-xs underline-offset-4 hover:text-[var(--fg)] hover:underline">
            {t('connect.server')}: {serverUrl().replace(/^https?:\/\//, '')} · {t('connect.change')}
          </Link>
        )}
        <Disclaimer />
      </div>
    </div>
  )
}
