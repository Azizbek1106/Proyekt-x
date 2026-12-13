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
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import { LANGS } from '@/i18n'
import { post } from '@/lib/api'
import { cn, timeAgo } from '@/lib/format'
import { errorText, notifText, useIsTrader } from '@/lib/hooks'
import { useAuth, useLive, useToasts } from '@/lib/store'
import { Badge, Button, Empty } from './controls'
import { HoldButton } from './HoldButton'
import { Sheet } from './Sheet'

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
        ? 'bg-accent'
        : status === 'paused'
          ? 'bg-amber-400'
          : status === 'killed' || status === 'error'
            ? 'bg-bear'
            : 'bg-slate-400'
  return (
    <span className="relative flex size-2.5">
      {status === 'running' && <span className={cn('absolute inline-flex size-full animate-ping rounded-full opacity-40 [animation-duration:2s]', color)} />}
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
            <div className="rounded-xl bg-bear/10 p-4 text-sm">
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
    <header className="sticky top-0 z-40 border-b border-[var(--hairline)] bg-[color-mix(in_oklab,var(--bg)_70%,transparent)] pt-[env(safe-area-inset-top)] backdrop-blur-xl">
      <div className="mx-auto flex h-14 max-w-7xl items-center gap-2 px-3 sm:gap-3 sm:px-5">
        <button onClick={() => nav('/')} className="flex min-w-0 items-center gap-2.5" aria-label="home">
          <img src="/favicon.svg" alt="" className="size-7 rounded-lg" />
          <span className="hidden truncate text-[15px] font-semibold lg:block">{t('app.name')}</span>
        </button>
        {bot && (
          <Badge tone={bot.demo ? 'info' : 'bear'} className="!text-[10px] tracking-wide">
            {bot.demo ? t('app.demo') : t('app.real')}
          </Badge>
        )}
        <TopNav />
        <div className="flex-1" />
        {user && bot && (
          <button
            onClick={() => nav('/bot')}
            className="hidden items-center gap-2 rounded-lg px-2.5 py-1.5 text-xs font-medium hover:bg-[color-mix(in_oklab,var(--fg)_6%,transparent)] sm:flex"
          >
            <StatusDot status={status} />
            {t(`status.${status}`, { defaultValue: status })}
            <span className="text-muted">· {t(`mode.${bot.mode}`)}</span>
          </button>
        )}
        <span
          className={cn('flex items-center gap-1 text-xs', ws === 'open' ? 'text-muted' : 'text-amber-500 dark:text-amber-400')}
          title={ws === 'open' ? t('status.connected') : t('app.offline')}
        >
          {ws === 'open' ? <Wifi className="size-4" /> : <WifiOff className="size-4 animate-pulse" />}
          {ws === 'open' && rtt !== null && <span className="tabular hidden sm:inline">{rtt}ms</span>}
        </span>
        <button
          onClick={() => void i18n.changeLanguage(nextLang.code)}
          className="text-muted rounded-lg px-1.5 py-1 text-xs font-semibold hover:text-[var(--fg)]"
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
              className="text-muted relative grid size-9 place-items-center rounded-lg hover:bg-[color-mix(in_oklab,var(--fg)_6%,transparent)] hover:text-[var(--fg)]"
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
                  'grid size-9 place-items-center rounded-lg transition-colors',
                  bot?.kill_switch ? 'bg-bear text-white' : 'bg-bear/12 text-bear hover:bg-bear hover:text-white',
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

/** Desktop: navigation sits in the header as quiet text tabs. */
function TopNav() {
  const { t } = useTranslation()
  const user = useAuth((s) => s.user)
  const items = NAV.filter((n) => user || !n.auth)
  return (
    <nav className="ml-2 hidden items-center gap-0.5 md:flex">
      {items.map(({ to, key }) => (
        <NavLink
          key={to}
          to={to}
          end={to === '/'}
          className={({ isActive }) =>
            cn(
              'rounded-lg px-3 py-1.5 text-sm font-medium transition-colors duration-150',
              isActive
                ? 'bg-[color-mix(in_oklab,var(--fg)_7%,transparent)] text-[var(--fg)]'
                : 'text-muted hover:text-[var(--fg)]',
            )
          }
        >
          {t(`nav.${key}`)}
        </NavLink>
      ))}
    </nav>
  )
}

/** Phones: a plain bottom tab bar. */
function Dock() {
  const { t } = useTranslation()
  const user = useAuth((s) => s.user)
  const items = NAV.filter((n) => user || !n.auth)
  return (
    <nav className="fixed inset-x-0 bottom-0 z-40 border-t border-[var(--hairline)] bg-[color-mix(in_oklab,var(--bg)_78%,transparent)] pb-[env(safe-area-inset-bottom)] backdrop-blur-xl md:hidden">
      <div className="mx-auto flex max-w-lg items-stretch justify-around">
        {items.map(({ to, icon: Icon, key }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              cn(
                'flex min-w-0 flex-1 flex-col items-center gap-1 pt-2 pb-1.5 text-[10px] font-medium transition-colors duration-150',
                isActive ? 'text-accent' : 'text-muted',
              )
            }
          >
            <Icon className="size-[22px]" strokeWidth={1.75} />
            <span className="max-w-full truncate px-0.5">{t(`nav.${key}`)}</span>
          </NavLink>
        ))}
      </div>
    </nav>
  )
}

/** Midnight backdrop with faint light pools and a fine grid (pure CSS — cheap on phones). */
export function Backdrop() {
  return <div className="app-bg" aria-hidden />
}

export function Disclaimer() {
  const { t } = useTranslation()
  return <p className="text-muted mx-auto mt-10 max-w-3xl px-4 text-center text-[11px] leading-relaxed">{t('app.disclaimer')}</p>
}

export function Shell({ children }: { children: ReactNode }) {
  const loc = useLocation()
  return (
    <div className="relative min-h-full">
      <Backdrop />
      <div className="relative z-10 flex min-h-full flex-col">
        <TopBar />
        <main className="mx-auto w-full max-w-7xl flex-1 px-3 pt-5 pb-28 sm:px-5 md:pt-7 md:pb-12">
          <AnimatePresence mode="wait">
            <motion.div
              key={loc.pathname}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.15 }}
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
