import { useQuery } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import {
  Activity,
  ArrowDownRight,
  ArrowUpRight,
  Bot,
  ChevronRight,
  Gauge,
  Radar,
  ShieldAlert,
  ShieldCheck,
  Wallet,
  X,
} from 'lucide-react'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { get, post } from '@/lib/api'
import { cn, fmtMoney, fmtNum, fmtPct, fmtPrice, fmtTime, num, pnlClass, timeAgo } from '@/lib/format'
import { errorText, notifText, useDigits, useFlash, useIsTrader, useLangText, useSymbols } from '@/lib/hooks'
import { useAuth, useLive, useToasts } from '@/lib/store'
import type { BotMode, Position, ScanRow, Stats } from '@/lib/types'
import { Badge, Button, Empty, ProgressBar, Segmented, Skeleton, Stat } from '@/ui/controls'
import { CardHeader, GlassCard } from '@/ui/Glass'
import { Ring, Sparkline } from '@/ui/Ring'
import { StatusDot } from '@/ui/Shell'

function greeting(t: (k: string) => string) {
  const h = new Date().getHours()
  return h < 12 ? t('dashboard.goodMorning') : h < 18 ? t('dashboard.goodAfternoon') : t('dashboard.goodEvening')
}

function EquityHero() {
  const { t } = useTranslation()
  const account = useLive((s) => s.account)
  const stats = useQuery({ queryKey: ['stats', 'dash'], queryFn: () => get<Stats>('/trades/stats'), staleTime: 30_000 })
  const flash = useFlash(account ? num(account.equity) : null)
  const curve = useMemo(() => {
    const pts = stats.data?.summary.equity_curve.map((p) => p.equity) ?? []
    return account ? [...pts, num(account.equity)] : pts
  }, [stats.data, account])

  if (!account?.equity) return <Skeleton className="h-[188px] rounded-3xl md:col-span-2" />
  const riskUsed = num(account.risk_cap) > 0 ? (num(account.open_risk) / num(account.risk_cap)) * 100 : 0
  const cur = account.currency || 'USD'
  return (
    <GlassCard className="md:col-span-2" glow="violet">
      <CardHeader icon={<Wallet className="size-4" />} title={t('dashboard.equity')} subtitle={`${account.broker} · 1:${account.leverage}`} right={<Badge tone={account.is_demo ? 'info' : 'bear'}>{account.is_demo ? t('app.demo') : t('app.real')}</Badge>} />
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className={cn('tabular text-4xl font-bold tracking-tight sm:text-5xl', flash === 'up' && 'flash-up', flash === 'down' && 'flash-down')}>
            {fmtMoney(account.equity, cur)}
          </div>
          <div className={cn('tabular mt-1 flex items-center gap-1 text-sm font-semibold', pnlClass(account.day_pnl))}>
            {num(account.day_pnl) >= 0 ? <ArrowUpRight className="size-4" /> : <ArrowDownRight className="size-4" />}
            {fmtMoney(account.day_pnl, cur, { sign: true })} ({fmtPct(account.day_pnl_pct)}) <span className="text-muted font-normal">· {t('dashboard.dayPnl')}</span>
          </div>
        </div>
        <Sparkline values={curve} width={220} height={64} className="max-w-full shrink" />
      </div>
      <div className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <Stat label={t('dashboard.balance')} value={fmtMoney(account.balance, cur)} />
        <Stat label={t('dashboard.freeMargin')} value={fmtMoney(account.free_margin, cur)} />
        <div className="col-span-2">
          <div className="text-muted mb-1 flex flex-wrap justify-between gap-x-2 text-[11px] font-medium tracking-wide uppercase">
            <span>{t('dashboard.openRisk')}</span>
            <span className="tabular normal-case">
              {fmtMoney(account.open_risk, cur)} {t('dashboard.riskCap', { cap: fmtMoney(account.risk_cap, cur) })}
            </span>
          </div>
          <ProgressBar value={riskUsed} tone={riskUsed > 80 ? 'bear' : riskUsed > 50 ? 'warn' : 'bull'} className="mt-2" />
        </div>
      </div>
    </GlassCard>
  )
}

function RobotCard() {
  const { t } = useTranslation()
  const nav = useNavigate()
  const bot = useLive((s) => s.bot)
  const isTrader = useIsTrader()
  const [busy, setBusy] = useState(false)
  if (!bot) return <Skeleton className="h-[188px] rounded-3xl" />

  const setMode = async (mode: BotMode) => {
    setBusy(true)
    try {
      const st = await post<typeof bot>('/bot/mode', { mode })
      useLive.getState().apply('bot', st)
    } catch (e) {
      useToasts.getState().push({ level: 'error', title: errorText(e) })
    } finally {
      setBusy(false)
    }
  }

  return (
    <GlassCard glow={bot.status === 'killed' ? 'bear' : bot.mode === 'auto' ? 'cyan' : null}>
      <CardHeader
        icon={<Bot className="size-4" />}
        title={t('dashboard.robot')}
        subtitle={`${bot.broker} · ${bot.timeframe}/${bot.htf}`}
        right={
          <button onClick={() => nav('/bot')} className="text-muted hover:text-[var(--fg)]" aria-label={t('bot.title')}>
            <ChevronRight className="size-5" />
          </button>
        }
      />
      <div className="mb-4 flex items-center gap-2.5">
        <StatusDot status={bot.status} />
        <span className="text-lg font-semibold tracking-tight">{t(`status.${bot.status}`, { defaultValue: bot.status })}</span>
        {bot.status === 'warming_up' && <Badge tone="accent">{t('bot.warmup', { s: bot.warmup_left })}</Badge>}
      </div>
      <Segmented<BotMode>
        value={bot.mode}
        onChange={setMode}
        disabled={!isTrader || busy || Boolean(bot.kill_switch)}
        className="w-full"
        options={[
          { value: 'off', label: t('mode.off') },
          { value: 'signals', label: t('mode.signals'), tone: 'accent' },
          { value: 'auto', label: t('mode.auto'), tone: 'bull' },
        ]}
      />
      <p className="text-muted mt-2.5 text-xs">{t(`mode.${bot.mode}Hint`)}</p>
      <div className="text-muted mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs">
        <span>
          {t('bot.lastCycle')}: {bot.last_cycle ? timeAgo(bot.last_cycle) : '—'}
        </span>
        {bot.latency_ms !== null && <span>{t('app.latency', { ms: Math.round(bot.latency_ms) })}</span>}
        {bot.errors > 0 && <span className="text-bear">{t('bot.errors')}: {bot.errors}</span>}
      </div>
    </GlassCard>
  )
}

function GuardianCard() {
  const { t } = useTranslation()
  const g = useLive((s) => s.bot?.guardian)
  if (!g) return <Skeleton className="h-[188px] rounded-3xl" />
  const used = num(g.daily_loss_used_pct)
  const limit = num(g.daily_loss_limit_pct)
  const pct = limit > 0 ? (used / limit) * 100 : 0
  const ok = g.state === 'active'
  return (
    <GlassCard glow={ok ? null : 'bear'}>
      <CardHeader icon={ok ? <ShieldCheck className="text-bull size-4" /> : <ShieldAlert className="text-bear size-4" />} title={t('dashboard.guardian')} subtitle={t(`guardian.${g.state}`)} />
      <div className="flex items-center gap-4">
        <Ring value={pct} size={86} stroke={8} colors={pct > 70 ? ['#ef5350', '#f97316'] : pct > 40 ? ['#f59e0b', '#fbbf24'] : ['#26a69a', '#22d3ee']} label={t('dashboard.dailyLossUsed')}>
          <div>
            <div className="tabular text-sm font-bold">{fmtNum(used, 1)}%</div>
            <div className="text-muted text-[10px]">/ {fmtNum(limit, 0)}%</div>
          </div>
        </Ring>
        <div className="grid flex-1 grid-cols-1 gap-2 text-sm">
          <Row k={t('dashboard.lossStreak')} v={String(g.consecutive_losses)} tone={g.consecutive_losses >= 3 ? 'text-bear' : undefined} />
          <Row k={t('dashboard.riskMultiplier')} v={`×${fmtNum(g.risk_multiplier, 2)}`} tone={num(g.risk_multiplier) < 1 ? 'text-amber-400' : undefined} />
          <Row k={t('dashboard.tradesToday')} v={`${g.trades_today} / ${g.max_trades_per_day}`} />
        </div>
      </div>
      {g.paused_until && <p className="text-bear mt-3 text-xs">{t('dashboard.pausedUntil', { time: new Date(g.paused_until).toLocaleString() })}</p>}
    </GlassCard>
  )
}

function Row({ k, v, tone }: { k: string; v: string; tone?: string }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <span className="text-muted text-xs">{k}</span>
      <span className={cn('tabular font-semibold', tone)}>{v}</span>
    </div>
  )
}

function PositionRow({ p }: { p: Position }) {
  const { t } = useTranslation()
  const digits = useDigits(p.symbol)
  const isTrader = useIsTrader()
  const [confirm, setConfirm] = useState(false)
  const [busy, setBusy] = useState(false)
  const r = num(p.initial_risk) > 0 ? num(p.unrealized_pnl) / num(p.initial_risk) : 0
  const close = async () => {
    if (!confirm) {
      setConfirm(true)
      setTimeout(() => setConfirm(false), 3000)
      return
    }
    setBusy(true)
    try {
      await post(`/bot/positions/${encodeURIComponent(p.id)}/close`)
    } catch (e) {
      useToasts.getState().push({ level: 'error', title: errorText(e) })
    } finally {
      setBusy(false)
      setConfirm(false)
    }
  }
  return (
    <motion.li layout initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex items-center gap-3 py-2.5">
      <div className={cn('grid size-9 shrink-0 place-items-center rounded-xl', p.side === 'buy' ? 'bg-bull/15 text-bull' : 'bg-bear/15 text-bear')}>
        {p.side === 'buy' ? <ArrowUpRight className="size-4" /> : <ArrowDownRight className="size-4" />}
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-1.5 text-sm font-semibold">
          {p.symbol}
          <span className="text-muted tabular text-xs font-normal">{fmtNum(p.volume, p.volume.includes('.') ? Math.min(4, p.volume.split('.')[1].length) : 0)}</span>
          {p.origin === 'manual' && <Badge>{t('history.manual')}</Badge>}
          {p.breakeven_done && <Badge tone="info">BE</Badge>}
          {p.partial_done && <Badge tone="accent">50%</Badge>}
        </div>
        <div className="text-muted tabular truncate text-xs">
          {fmtPrice(p.entry_price, digits)} → {fmtPrice(p.current_price, digits)} · SL {fmtPrice(p.sl, digits)}
          {p.tp && ` · TP ${fmtPrice(p.tp, digits)}`}
        </div>
      </div>
      <div className="text-right">
        <div className={cn('tabular text-sm font-bold', pnlClass(p.unrealized_pnl))}>{fmtNum(p.unrealized_pnl, 2, { sign: true })}</div>
        <div className={cn('tabular text-xs', pnlClass(r))}>{fmtNum(r, 2, { sign: true })}R</div>
      </div>
      {isTrader && (
        <Button size="sm" variant={confirm ? 'danger' : 'ghost'} onClick={close} loading={busy} aria-label={t('app.close')} className={confirm ? '' : 'size-8 !px-0'}>
          {confirm ? t('app.confirm') : <X className="size-4" />}
        </Button>
      )}
    </motion.li>
  )
}

function PositionsCard() {
  const { t } = useTranslation()
  const positions = useLive((s) => s.positions)
  const total = positions.reduce((a, p) => a + num(p.unrealized_pnl), 0)
  return (
    <GlassCard className="md:col-span-2" delay={0.05}>
      <CardHeader
        icon={<Activity className="size-4" />}
        title={t('dashboard.positions')}
        right={positions.length > 0 && <span className={cn('tabular text-sm font-bold', pnlClass(total))}>{fmtNum(total, 2, { sign: true })}</span>}
      />
      {positions.length === 0 ? (
        <Empty text={t('dashboard.noPositions')} />
      ) : (
        <ul className="divide-y divide-[var(--hairline)]">
          {positions.map((p) => (
            <PositionRow key={p.id} p={p} />
          ))}
        </ul>
      )}
    </GlassCard>
  )
}

function Opportunities() {
  const { t } = useTranslation()
  const lang = useLangText()
  const nav = useNavigate()
  const live = useLive((s) => s.analysis)
  const q = useQuery({ queryKey: ['scan'], queryFn: () => get<ScanRow[]>('/analysis/scan'), refetchInterval: 15_000 })
  const rows = useMemo(() => {
    const base = q.data ?? []
    // merge live analysis pings (fresher than the last poll)
    return base
      .map((r) => {
        const l = live[r.symbol]
        return l && l.time >= r.time ? { ...r, regime: l.regime, signal: l.signals[0] ?? null, time: l.time } : r
      })
      .sort((a, b) => (b.signal?.confidence ?? -1) - (a.signal?.confidence ?? -1))
  }, [q.data, live])

  return (
    <GlassCard delay={0.08}>
      <CardHeader icon={<Radar className="size-4" />} title={t('dashboard.opportunities')} />
      {q.isLoading ? (
        <div className="space-y-2">
          <Skeleton className="h-12" />
          <Skeleton className="h-12" />
        </div>
      ) : rows.length === 0 ? (
        <Empty text={t('dashboard.noOpportunities')} />
      ) : (
        <ul className="space-y-1.5">
          {rows.map((r) => (
            <li key={r.symbol}>
              <button
                onClick={() => nav(`/chart/${r.symbol}`)}
                className="flex w-full items-center gap-3 rounded-2xl px-2 py-2 text-left transition hover:bg-[color-mix(in_oklab,var(--fg)_5%,transparent)]"
              >
                {r.signal ? (
                  <Ring value={r.signal.confidence} size={40} stroke={4} />
                ) : (
                  <div className="text-muted grid size-10 place-items-center rounded-full ring-1 ring-[var(--hairline)]">
                    <Gauge className="size-4" />
                  </div>
                )}
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-1.5 text-sm font-semibold">
                    {r.symbol}
                    {r.signal && (
                      <Badge tone={r.signal.side === 'buy' ? 'bull' : 'bear'}>
                        {t(`order.${r.signal.side}`)} · R:R {fmtNum(r.signal.rr, 1)}
                      </Badge>
                    )}
                  </div>
                  <div className="text-muted truncate text-xs">
                    {r.regime_label?.[lang] ?? r.regime} · {t(`analysis.${r.htf_bias}`, { defaultValue: r.htf_bias })}
                    {r.signal && ` · ${r.signal.strategy.replace(/_/g, ' ')}`}
                  </div>
                </div>
                <ChevronRight className="text-muted size-4" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </GlassCard>
  )
}

function Markets() {
  const { t } = useTranslation()
  const nav = useNavigate()
  const tickers = useLive((s) => s.tickers)
  const prev = useLive((s) => s.prevMid)
  const { data: symbols } = useSymbols()
  return (
    <GlassCard delay={0.1}>
      <CardHeader icon={<Activity className="size-4" />} title={t('dashboard.markets')} />
      <ul className="space-y-0.5">
        {(symbols ?? []).map((s) => {
          const tk = tickers[s.symbol]
          const dir = tk && prev[s.symbol] ? Math.sign(num(tk.mid) - num(prev[s.symbol])) : 0
          return (
            <li key={s.symbol}>
              <button onClick={() => nav(`/chart/${s.symbol}`)} className="flex w-full items-center justify-between rounded-xl px-2 py-2 text-sm transition hover:bg-[color-mix(in_oklab,var(--fg)_5%,transparent)]">
                <span className="font-semibold">{s.symbol}</span>
                <span className="flex items-center gap-3">
                  <span key={tk?.mid} className={cn('tabular', dir > 0 && 'flash-up', dir < 0 && 'flash-down')}>
                    {tk ? fmtPrice(tk.mid, s.digits) : '—'}
                  </span>
                  <span className={cn('tabular w-16 text-right text-xs font-semibold', pnlClass(tk?.change_pct))}>{tk ? fmtPct(tk.change_pct) : ''}</span>
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </GlassCard>
  )
}

function Feed() {
  const { t } = useTranslation()
  const items = useLive((s) => s.notifications).slice(0, 8)
  const vetoes = useLive((s) => s.vetoes).slice(0, 4)
  return (
    <GlassCard delay={0.12}>
      <CardHeader icon={<Activity className="size-4" />} title={t('dashboard.feed')} right={<Badge tone="bull">● {t('app.live')}</Badge>} />
      {items.length === 0 && vetoes.length === 0 ? (
        <Empty text={t('app.empty')} />
      ) : (
        <ul className="space-y-2.5">
          {vetoes.map((v) => (
            <li key={`v${v.ts}${v.symbol}`} className="flex gap-2 text-xs">
              <ShieldAlert className="text-amber-400 mt-0.5 size-3.5 shrink-0" />
              <span className="min-w-0 flex-1">
                <b>{v.symbol}</b> · {v.strategy.replace(/_/g, ' ')} — {v.rejection ? t(`checks.${v.rejection.code}`, { defaultValue: v.rejection.code }) : ''} ✗
              </span>
              <span className="text-muted">{fmtTime(v.ts)}</span>
            </li>
          ))}
          {items.map((n) => (
            <li key={n.id} className="flex gap-2 text-xs">
              <span
                className={cn(
                  'mt-1 size-1.5 shrink-0 rounded-full',
                  n.level === 'trade' ? 'bg-bull' : n.level === 'signal' ? 'bg-violet' : n.level === 'warning' ? 'bg-amber-400' : n.level === 'info' ? 'bg-cyan' : 'bg-bear',
                )}
              />
              <span className="min-w-0 flex-1">{notifText(n)}</span>
              <span className="text-muted shrink-0">{timeAgo(n.ts)}</span>
            </li>
          ))}
        </ul>
      )}
    </GlassCard>
  )
}

export default function DashboardPage() {
  const { t } = useTranslation()
  const email = useAuth((s) => s.user?.email ?? '')
  return (
    <div>
      <div className="mb-5">
        <h1 className="text-[28px] leading-tight font-bold tracking-tight sm:text-[34px]">
          {greeting(t)}, <span className="text-gradient">{email.split('@')[0]}</span>
        </h1>
        <p className="text-muted mt-1 text-sm">{t('app.tagline')}</p>
      </div>
      <div className="grid gap-4 md:grid-cols-3">
        <EquityHero />
        <RobotCard />
        <PositionsCard />
        <GuardianCard />
        <Opportunities />
        <Markets />
        <Feed />
      </div>
    </div>
  )
}
