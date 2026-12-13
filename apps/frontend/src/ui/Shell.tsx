import { AnimatePresence, motion } from 'framer-motion'
import {
  Bell,
  Bot,
  CandlestickChart,
  FlaskConical,
  History,
  House,
  LogIn,
  Power,
  Settings,
  Wifi,
  WifiOff,
} from 'lucide-react'
import type { ReactNode } from 'react'
import { lazy, Suspense, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import { LANGS } from '@/i18n'
import { post } from '@/lib/api'
import { cn, timeAgo } from '@/lib/format'
import { errorText, notifText, useIsTrader } from '@/lib/hooks'
import { useAuth, useLive, usePrefs, useToasts } from '@/lib/store'
import { Badge, Button, Empty, Toggle } from './controls'
import { HoldButton } from './HoldButton'
import { Sheet } from './Sheet'

const Scene3D = lazy(() => import('./Scene3D'))

const NAV = [
  { to: '/', icon: House, key: 'dashboard', auth: true },
  { to: '/chart', icon: CandlestickChart, key: 'chart', auth: false },
  { to: '/bot', icon: Bot, key: 'bot', auth: true },
  { to: '/history', icon: History, key: 'history', auth: true },
  { to: '/lab', icon: FlaskConical, key: 'lab', auth: true },
  { to: '/settings', icon: Settings, key: 'settings', auth: true },
] as const

export function StatusDot({ status }: { status: string }) {
  const color =
    status === 'running'
      ? 'bg-bull'
      : status === 'warming_up'
        ? 'bg-violet'
        : status === 'paused'
          ? 'bg-amber-400'
          : status === 'killed' || status === 'error'
            ? 'bg-bear'
            : 'bg-slate-400'
  return (
    <span className="relative flex size-2.5">
      {(status === 'running' || status === 'warming_up') && (
        <span className={cn('absolute inline-flex size-full animate-ping rounded-full opacity-60', color)} />
      )}
      <span className={cn('relative inline-flex size-2.5 rounded-full', color)} />
    </span>
  )
}

function KillSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useTranslation()
  const bot = useLive((s) => s.bot)
  const [busy, setBusy] = useState(false)
  const engaged = Boolean(bot?.kill_switch)
  const closeOnKill = bot?.config.close_on_kill ?? true

  const kill = async () => {
    setBusy(true)
    try {
      await post('/bot/kill', { reason: 'ui' })
      useToasts.getState().push({ level: 'critical', title: t('bot.killEngaged') })
      onClose()
    } catch (e) {
      useToasts.getState().push({ level: 'error', title: errorText(e) })
    } finally {
      setBusy(false)
    }
  }
  const rearm = async () => {
    setBusy(true)
    try {
      await post('/bot/rearm')
      onClose()
    } catch (e) {
      useToasts.getState().push({ level: 'error', title: errorText(e) })
    } finally {
      setBusy(false)
    }
  }

  return (
    <Sheet open={open} onClose={onClose} title={t('bot.kill')}>
      <div className="space-y-4 pb-1">
        {engaged ? (
          <>
            <div className="rounded-2xl bg-bear/10 p-4 text-sm">
              <div className="text-bear font-semibold">{t('bot.killEngaged')}</div>
              {bot?.kill_switch?.by && (
                <div className="text-muted mt-1">{t('bot.killBy', { by: bot.kill_switch.by, reason: bot.kill_switch.reason ?? '' })}</div>
              )}
            </div>
            <Button variant="primary" size="lg" className="w-full" loading={busy} onClick={rearm}>
              {t('bot.rearm')}
            </Button>
          </>
        ) : (
          <>
            <p className="text-muted text-sm">{t('bot.killDesc', { close: closeOnKill ? t('bot.killCloses') : '' })}</p>
            <HoldButton onConfirm={kill} disabled={busy}>
              <Power className="size-5" /> {t('bot.killHold')}
            </HoldButton>
          </>
        )}
      </div>
    </Sheet>
  )
}

function NotificationsSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useTranslation()
  const items = useLive((s) => s.notifications)
  const tone = (l: string) =>
    l === 'critical' || l === 'error' ? 'bear' : l === 'warning' ? 'warn' : l === 'trade' ? 'bull' : l === 'signal' ? 'accent' : 'info'
  return (
    <Sheet open={open} onClose={onClose} title={t('dashboard.feed')}>
      {items.length === 0 ? (
        <Empty icon={<Bell className="size-8" />} text={t('app.empty')} />
      ) : (
        <ul className="divide-y divide-[var(--hairline)]">
          {items.map((n) => (
            <li key={n.id} className="flex items-start gap-3 py-2.5">
              <Badge tone={tone(n.level) as never} className="mt-0.5">
                {n.level}
              </Badge>
              <div className="min-w-0 flex-1 text-sm">{notifText(n)}</div>
              <span className="text-muted shrink-0 text-xs">{timeAgo(n.ts)}</span>
            </li>
          ))}
        </ul>
      )}
    </Sheet>
  )
}

function TopBar() {
  const { t, i18n } = useTranslation()
  const nav = useNavigate()
  const user = useAuth((s) => s.user)
  const bot = useLive((s) => s.bot)
  const ws = useLive((s) => s.wsState)
  const rtt = useLive((s) => s.rtt)
  const notifCount = useLive((s) => s.notifications.length)
  const isTrader = useIsTrader()
  const [killOpen, setKillOpen] = useState(false)
  const [notifOpen, setNotifOpen] = useState(false)
  const [seen, setSeen] = useState(0)
  const unread = Math.max(0, notifCount - seen)
  const status = bot?.status ?? 'stopped'
  const lang = LANGS.find((l) => l.code === i18n.language) ?? LANGS[0]
  const nextLang = LANGS[(LANGS.indexOf(lang) + 1) % LANGS.length]

  return (
    <header className="sticky top-0 z-40 px-3 pt-[max(0.6rem,env(safe-area-inset-top))] sm:px-5">
      <div className="glass mx-auto flex max-w-7xl items-center gap-2 rounded-[22px] py-2 pr-2 pl-3 sm:gap-3">
        <button onClick={() => nav('/')} className="flex min-w-0 items-center gap-2" aria-label="home">
          <img src="/favicon.svg" alt="" className="size-8 rounded-xl" />
          <span className="hidden truncate text-[15px] font-bold tracking-tight md:block">{t('app.name')}</span>
        </button>
        {bot && (
          <Badge tone={bot.demo ? 'info' : 'bear'} className="!text-[10px]">
            {bot.demo ? t('app.demo') : t('app.real')}
          </Badge>
        )}
        <div className="flex-1" />
        {user && bot && (
          <button
            onClick={() => nav('/bot')}
            className="hidden items-center gap-2 rounded-full px-2.5 py-1 text-xs font-semibold ring-1 ring-[var(--hairline)] sm:flex"
          >
            <StatusDot status={status} />
            {t(`status.${status}`, { defaultValue: status })}
            <span className="text-muted">· {t(`mode.${bot.mode}`)}</span>
          </button>
        )}
        <span
          className={cn('flex items-center gap-1 text-xs', ws === 'open' ? 'text-bull' : 'text-amber-400')}
          title={ws === 'open' ? t('status.connected') : t('app.offline')}
        >
          {ws === 'open' ? <Wifi className="size-4" /> : <WifiOff className="size-4 animate-pulse" />}
          {ws === 'open' && rtt !== null && <span className="tabular text-muted hidden sm:inline">{rtt}ms</span>}
        </span>
        <button
          onClick={() => void i18n.changeLanguage(nextLang.code)}
          className="text-muted hover:text-[var(--fg)] rounded-lg px-1.5 py-1 text-xs font-bold"
          title={nextLang.label}
          aria-label="language"
        >
          {lang.short}
        </button>
        {user ? (
          <>
            <button
              onClick={() => {
                setNotifOpen(true)
                setSeen(notifCount)
              }}
              className="relative grid size-9 place-items-center rounded-xl hover:bg-white/5"
              aria-label={t('dashboard.feed')}
            >
              <Bell className="size-[18px]" />
              {unread > 0 && (
                <span className="bg-bear absolute top-1 right-1 grid h-4 min-w-4 place-items-center rounded-full px-1 text-[9px] font-bold text-white">
                  {unread > 9 ? '9+' : unread}
                </span>
              )}
            </button>
            {isTrader && (
              <button
                onClick={() => setKillOpen(true)}
                className={cn(
                  'grid size-9 place-items-center rounded-xl text-white transition',
                  bot?.kill_switch ? 'bg-bear animate-pulse' : 'bg-bear/85 hover:bg-bear',
                )}
                aria-label={t('bot.kill')}
                title={t('bot.kill')}
              >
                <Power className="size-[18px]" />
              </button>
            )}
          </>
        ) : (
          <Button size="sm" variant="primary" icon={<LogIn className="size-4" />} onClick={() => nav('/login')}>
            {t('auth.login')}
          </Button>
        )}
      </div>
      <KillSheet open={killOpen} onClose={() => setKillOpen(false)} />
      <NotificationsSheet open={notifOpen} onClose={() => setNotifOpen(false)} />
    </header>
  )
}

function Dock() {
  const { t } = useTranslation()
  const user = useAuth((s) => s.user)
  const items = NAV.filter((n) => user || !n.auth)
  return (
    <nav className="fixed inset-x-0 bottom-0 z-40 flex justify-center px-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
      <div className="glass-strong flex items-center gap-1 rounded-[26px] p-1.5">
        {items.map(({ to, icon: Icon, key }) => (
          <NavLink key={to} to={to} end={to === '/'} className="relative">
            {({ isActive }) => (
              <span
                className={cn(
                  'relative flex flex-col items-center gap-0.5 rounded-[20px] px-3 py-1.5 text-[10px] font-semibold transition-colors duration-300 sm:flex-row sm:gap-2 sm:px-4 sm:py-2 sm:text-sm',
                  isActive ? 'text-[var(--fg)]' : 'text-muted hover:text-[var(--fg)]',
                )}
              >
                {isActive && (
                  <motion.span
                    layoutId="dock-pill"
                    className="absolute inset-0 -z-10 rounded-[20px] bg-[color-mix(in_oklab,var(--fg)_9%,transparent)] ring-1 ring-[var(--hairline)]"
                    transition={{ type: 'spring', stiffness: 400, damping: 32 }}
                  />
                )}
                <Icon className={cn('size-5', isActive && 'text-violet dark:text-[#b49cff]')} />
                <span>{t(`nav.${key}`)}</span>
              </span>
            )}
          </NavLink>
        ))}
      </div>
    </nav>
  )
}

export function Background() {
  const effects = usePrefs((s) => s.effects3d)
  const theme = usePrefs((s) => s.theme)
  const status = useLive((s) => s.bot?.status ?? 'stopped')
  return (
    <>
      <div className="ambient" />
      {effects && (
        <Suspense fallback={null}>
          <Scene3D status={status} light={theme === 'light'} />
        </Suspense>
      )}
    </>
  )
}

export function Disclaimer() {
  const { t } = useTranslation()
  return <p className="text-muted mx-auto mt-10 max-w-3xl px-4 text-center text-[11px] leading-relaxed opacity-80">{t('app.disclaimer')}</p>
}

export function Shell({ children }: { children: ReactNode }) {
  const loc = useLocation()
  return (
    <div className="relative min-h-full">
      <Background />
      <div className="relative z-10 flex min-h-full flex-col">
        <TopBar />
        <main className="mx-auto w-full max-w-7xl flex-1 px-3 pt-5 pb-36 sm:px-5">
          <AnimatePresence mode="wait">
            <motion.div
              key={loc.pathname}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.3, ease: [0.25, 0.1, 0.25, 1] }}
            >
              {children}
            </motion.div>
          </AnimatePresence>
          <Disclaimer />
        </main>
        <Dock />
      </div>
    </div>
  )
}

export function QuickToggles() {
  const { t } = useTranslation()
  const p = usePrefs()
  return (
    <div className="space-y-1">
      <Toggle checked={p.effects3d} onChange={(v) => p.set({ effects3d: v })} label={t('settings.effects3d')} />
      <Toggle checked={p.sounds} onChange={(v) => p.set({ sounds: v })} label={t('settings.sounds')} />
    </div>
  )
}
