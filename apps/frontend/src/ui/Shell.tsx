import { motion } from 'framer-motion'
import { Bell, Bot, CandlestickChart, History, House, LogIn, Power, Settings, Sparkles, WifiOff } from 'lucide-react'
import type { ReactNode } from 'react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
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
  { to: '/ai', icon: Sparkles, key: 'ai', auth: true },
  { to: '/bot', icon: Bot, key: 'bot', auth: true },
  { to: '/history', icon: History, key: 'history', auth: true },
] as const

export type StateTone = 'bull' | 'accent' | 'warn' | 'bear' | 'idle'

/** What the robot is doing, in one phrase: the mode decides, the engine state can override it. */
export function robotState(bot: { status: string; mode: string; kill_switch?: unknown } | null | undefined): {
  key: string
  tone: StateTone
} {
  if (!bot) return { key: 'robot.off', tone: 'idle' }
  if (bot.kill_switch || bot.status === 'killed') return { key: 'status.killed', tone: 'bear' }
  if (bot.status === 'error') return { key: 'status.error', tone: 'bear' }
  if (bot.status === 'paused') return { key: 'status.paused', tone: 'warn' }
  if (bot.mode === 'off' || bot.status === 'stopped') return { key: 'robot.off', tone: 'idle' }
  if (bot.status === 'warming_up') return { key: 'status.warming_up', tone: 'accent' }
  return bot.mode === 'auto' ? { key: 'robot.trading', tone: 'bull' } : { key: 'robot.watching', tone: 'accent' }
}

export function StatusDot({ status, tone }: { status?: string; tone?: StateTone }) {
  const t: StateTone =
    tone ??
    (status === 'running'
      ? 'bull'
      : status === 'warming_up'
        ? 'accent'
        : status === 'paused'
          ? 'warn'
          : status === 'killed' || status === 'error'
            ? 'bear'
            : 'idle')
  const color = { bull: 'bg-bull', accent: 'bg-accent', warn: 'bg-amber-400', bear: 'bg-bear', idle: 'bg-slate-500' }[t]
  return (
    <span className="relative flex size-2.5">
      {(t === 'bull' || t === 'accent') && <span className={cn('absolute inline-flex size-full animate-ping rounded-full opacity-40 [animation-duration:2s]', color)} />}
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
  const { t } = useTranslation()
  const nav = useNavigate()
  const user = useAuth((s) => s.user)
  const bot = useLive((s) => s.bot)
  const ws = useLive((s) => s.wsState)
  const notifCount = useLive((s) => s.notifications.length)
  const isTrader = useIsTrader()
  const [killOpen, setKillOpen] = useState(false)
  const [notifOpen, setNotifOpen] = useState(false)
  const [seen, setSeen] = useState(0)
  const unread = Math.max(0, notifCount - seen)
  const state = robotState(bot)
  const iconBtn =
    'text-muted relative grid size-9 place-items-center rounded-xl transition-colors hover:bg-[color-mix(in_oklab,var(--fg)_7%,transparent)] hover:text-[var(--fg)]'

  return (
    <header className="sticky top-0 z-40 bg-[color-mix(in_oklab,var(--bg)_72%,transparent)] pt-[env(safe-area-inset-top)] backdrop-blur-xl">
      <div className="mx-auto flex h-14 max-w-7xl items-center gap-2 px-3 sm:gap-3 sm:px-5">
        <button onClick={() => nav('/')} className="flex min-w-0 items-center gap-2" aria-label="home">
          <img src="/favicon.svg" alt="" className="size-8 rounded-[10px]" />
          <span className="truncate text-[15px] font-bold tracking-tight">
            CIBER <span className="text-grad">TRADE</span>
          </span>
        </button>
        {bot && (
          <button
            onClick={() => nav('/settings#account')}
            title={t('acct.title')}
            className={cn(
              'rounded-full px-2 py-0.5 text-[10px] font-bold tracking-wider',
              bot.demo ? 'bg-grad-soft text-accent' : 'bg-bear/15 text-bear',
            )}
          >
            {bot.demo ? t('app.demo') : t('app.real')}
          </button>
        )}
        <TopNav />
        <div className="flex-1" />
        {user && bot && (
          <button onClick={() => nav('/bot')} className="bg-sunken hidden items-center gap-2 rounded-full px-3 py-1.5 text-xs font-medium sm:flex">
            <StatusDot tone={state.tone} />
            {t(state.key)}
          </button>
        )}
        {ws !== 'open' && (
          <span className="flex items-center text-amber-400" title={t('app.offline')}>
            <WifiOff className="size-4 animate-pulse" />
          </span>
        )}
        {user ? (
          <>
            <button
              onClick={() => {
                setNotifOpen(true)
                setSeen(notifCount)
              }}
              className={iconBtn}
              aria-label={t('dashboard.feed')}
            >
              <Bell className="size-[18px]" />
              {unread > 0 && (
                <span className="bg-grad absolute top-1 right-1 grid h-4 min-w-4 place-items-center rounded-full px-1 text-[9px] font-bold text-white">
                  {unread > 9 ? '9+' : unread}
                </span>
              )}
            </button>
            <NavLink
              to="/settings"
              className={({ isActive }) => cn(iconBtn, isActive && 'text-[var(--fg)]')}
              aria-label={t('nav.settings')}
              title={t('nav.settings')}
            >
              <Settings className="size-[18px]" />
            </NavLink>
            {isTrader && (
              <button
                onClick={() => setKillOpen(true)}
                className={cn(
                  'grid size-9 place-items-center rounded-xl transition-colors',
                  bot?.kill_switch ? 'bg-bear text-white' : 'text-bear hover:bg-bear/15',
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
              isActive ? 'bg-grad-soft text-[var(--fg)]' : 'text-muted hover:text-[var(--fg)]',
            )
          }
        >
          {t(`nav.${key}`)}
        </NavLink>
      ))}
    </nav>
  )
}

/** Phones: five tabs; the AI sits in the middle as a raised gradient button. */
function Dock() {
  const { t } = useTranslation()
  const user = useAuth((s) => s.user)
  const items = NAV.filter((n) => user || !n.auth)
  return (
    <nav className="fixed inset-x-0 bottom-0 z-40 border-t border-[var(--hairline)] bg-[color-mix(in_oklab,var(--bg)_82%,transparent)] pb-[env(safe-area-inset-bottom)] backdrop-blur-xl md:hidden">
      <div className="mx-auto flex max-w-lg items-stretch justify-around">
        {items.map(({ to, icon: Icon, key }) =>
          key === 'ai' ? (
            <NavLink key={to} to={to} className="flex min-w-0 flex-1 flex-col items-center gap-1 pb-1.5" aria-label={t(`nav.${key}`)}>
              {({ isActive }) => (
                <>
                  <span
                    className={cn(
                      'bg-grad -mt-5 grid size-14 place-items-center rounded-full text-white ring-4 ring-[var(--bg)] transition-transform duration-200',
                      isActive ? 'scale-105 shadow-[0_10px_30px_-6px_rgba(124,58,237,0.85)]' : 'shadow-[0_8px_24px_-8px_rgba(124,58,237,0.6)]',
                    )}
                  >
                    <Icon className="size-6" strokeWidth={2} />
                  </span>
                  <span className={cn('text-[10px] font-semibold', isActive ? 'text-grad' : 'text-muted')}>{t(`nav.${key}`)}</span>
                </>
              )}
            </NavLink>
          ) : (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                cn(
                  'flex min-w-0 flex-1 flex-col items-center gap-1 pt-2.5 pb-1.5 text-[10px] font-medium transition-colors duration-150',
                  isActive ? 'text-[var(--fg)]' : 'text-muted',
                )
              }
            >
              {({ isActive }) => (
                <>
                  <Icon className={cn('size-[22px]', isActive && 'text-accent')} strokeWidth={isActive ? 2.1 : 1.75} />
                  <span className="max-w-full truncate px-0.5">{t(`nav.${key}`)}</span>
                </>
              )}
            </NavLink>
          ),
        )}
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
          {/* fade in only: an exit animation here re-renders the *new* route inside the leaving page
              (children read the current location) and could leave a page stuck invisible */}
          <motion.div key={loc.pathname} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.15 }}>
            {children}
          </motion.div>
          <Disclaimer />
        </main>
        <Dock />
      </div>
    </div>
  )
}
