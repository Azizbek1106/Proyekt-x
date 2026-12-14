import { useQuery } from '@tanstack/react-query'
import { Activity, ArrowDownRight, ArrowUpRight, ChevronRight, History, Pause, Play, Radio, Sparkles } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { AiOrb } from '@/features/ai/AiPage'
import { get, post, qs } from '@/lib/api'
import { cn, fmtMoney, fmtNum, fmtPct, fmtTime, num, pnlClass } from '@/lib/format'
import { errorText, useFlash, useIsTrader } from '@/lib/hooks'
import { useLive, useToasts } from '@/lib/store'
import type { BotMode, Candle, Paged, ScanRow, Stats, Trade } from '@/lib/types'
import { Card, CardHeader } from '@/ui/Card'
import { Button, Empty, ProgressBar, Skeleton } from '@/ui/controls'
import { PositionRow } from '@/ui/PositionRow'
import { Sparkline } from '@/ui/Ring'
import { robotState, StatusDot } from '@/ui/Shell'

function BalanceHero() {
  const { t } = useTranslation()
  const account = useLive((s) => s.account)
  const stats = useQuery({ queryKey: ['stats', 'dash'], queryFn: () => get<Stats>('/trades/stats'), staleTime: 30_000 })
  const flash = useFlash(account ? num(account.equity) : null)
  const curve = useMemo(() => {
    const pts = stats.data?.summary.equity_curve.map((p) => p.equity) ?? []
    return account ? [...pts, num(account.equity)] : pts
  }, [stats.data, account])

  const hasMoved = curve.length > 2 && Math.max(...curve) - Math.min(...curve) > 1e-9
  if (!account?.equity) return <Skeleton className="h-[210px] rounded-[22px]" />
  const cur = account.currency || 'USD'
  const riskUsed = num(account.risk_cap) > 0 ? (num(account.open_risk) / num(account.risk_cap)) * 100 : 0
  const up = num(account.day_pnl) >= 0
  return (
    <Card className="border-grad overflow-hidden">
      <div className="bg-grad-soft pointer-events-none absolute inset-0 opacity-70" />
      <div className="relative">
        <div className="text-muted text-xs font-medium">{t('home.balance')}</div>
        <div className={cn('tabular mt-1.5 text-[40px] leading-none font-bold tracking-tight', flash === 'up' && 'flash-up', flash === 'down' && 'flash-down')}>
          {fmtMoney(account.equity, cur)}
        </div>
        <div className="mt-2.5 flex items-center gap-2">
          <span className={cn('tabular inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold', up ? 'bg-bull/15 text-bull' : 'bg-bear/15 text-bear')}>
            {up ? <ArrowUpRight className="size-3.5" /> : <ArrowDownRight className="size-3.5" />}
            {fmtMoney(account.day_pnl, cur, { sign: true })} · {fmtPct(account.day_pnl_pct)}
          </span>
          <span className="text-muted text-xs">{t('home.today')}</span>
        </div>
        {hasMoved && <Sparkline values={curve} width={600} height={56} className="mt-4 h-14 w-full" />}
        <div className="mt-4 grid grid-cols-2 gap-4">
          <div>
            <div className="text-muted text-[11px]">{t('dashboard.freeMargin')}</div>
            <div className="tabular text-sm font-semibold">{fmtMoney(account.free_margin, cur)}</div>
          </div>
          <div>
            <div className="text-muted flex justify-between text-[11px]">
              <span>{t('dashboard.openRisk')}</span>
              <span className="tabular">{fmtNum(riskUsed, 0)}%</span>
            </div>
            <ProgressBar value={riskUsed} tone={riskUsed > 80 ? 'bear' : riskUsed > 50 ? 'warn' : 'accent'} className="mt-2" />
          </div>
        </div>
      </div>
    </Card>
  )
}

function RobotHero() {
  const { t } = useTranslation()
  const nav = useNavigate()
  const bot = useLive((s) => s.bot)
  const isTrader = useIsTrader()
  const [busy, setBusy] = useState(false)
  if (!bot) return <Skeleton className="h-[210px] rounded-[22px]" />

  const state = robotState(bot)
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
  const locked = !isTrader || busy || Boolean(bot.kill_switch)
  const trading = bot.mode === 'auto'

  return (
    <Card tone={bot.kill_switch ? 'bear' : null}>
      <div className="flex items-center gap-4">
        <AiOrb size={60} live={trading && bot.status === 'running'} idle={bot.mode === 'off'} />
        <div className="min-w-0 flex-1">
          <div className="text-muted text-xs font-medium">{t('home.robot')}</div>
          <div className="mt-0.5 flex items-center gap-2">
            <StatusDot tone={state.tone} />
            <span className="truncate text-lg font-bold tracking-tight">{t(state.key)}</span>
          </div>
          <div className="text-muted mt-0.5 truncate text-xs">
            {t('home.robotLine', { agents: 15, risk: fmtNum(bot.config.risk_per_trade_pct, 1), n: bot.config.symbols.length })}
          </div>
        </div>
        <button onClick={() => nav('/bot')} className="text-muted hover:text-[var(--fg)]" aria-label={t('bot.title')}>
          <ChevronRight className="size-5" />
        </button>
      </div>
      {bot.status === 'warming_up' && <p className="text-accent mt-3 text-xs">{t('bot.warmup', { s: bot.warmup_left })}</p>}
      <div className="mt-4 grid grid-cols-[1fr_auto] gap-2">
        {trading ? (
          <Button size="lg" className="w-full" icon={<Pause className="size-5" />} disabled={locked} loading={busy} onClick={() => setMode('off')}>
            {t('home.stop')}
          </Button>
        ) : (
          <Button size="lg" variant="primary" className="w-full" icon={<Play className="size-5" />} disabled={locked} loading={busy} onClick={() => setMode('auto')}>
            {t('home.start')}
          </Button>
        )}
        <Button
          size="lg"
          variant={bot.mode === 'signals' ? 'primary' : 'subtle'}
          className="!px-3.5"
          disabled={locked}
          title={t('mode.signals')}
          aria-label={t('mode.signals')}
          onClick={() => setMode(bot.mode === 'signals' ? 'off' : 'signals')}
        >
          <Radio className="size-5" />
        </Button>
      </div>
      <p className="text-muted mt-2.5 text-xs">{t(`mode.${bot.mode}Hint`)}</p>
    </Card>
  )
}

function AiPick() {
  const { t } = useTranslation()
  const nav = useNavigate()
  const scan = useQuery({ queryKey: ['scan'], queryFn: () => get<ScanRow[]>('/analysis/scan'), refetchInterval: 20_000 })
  const pick = useMemo(() => {
    const rows = scan.data ?? []
    const sided = rows.filter((r) => r.council && r.council.stance !== 'wait')
    return [...sided].sort((a, b) => (b.council?.confidence ?? 0) - (a.council?.confidence ?? 0))[0] ?? rows[0]
  }, [scan.data])
  const candles = useQuery({
    queryKey: ['spark', pick?.symbol],
    queryFn: () => get<{ candles: Candle[] }>(`/market/candles${qs({ symbol: pick?.symbol ?? '', tf: '15m', limit: 80 })}`),
    enabled: Boolean(pick?.symbol),
    refetchInterval: 30_000,
  })
  const closes = candles.data?.candles.map((c) => c.close) ?? []
  const stance = pick?.council?.stance ?? 'wait'

  return (
    <Card onClick={() => nav('/ai')}>
      <CardHeader icon={<Sparkles />} title={t('home.aiPick')} right={<ChevronRight className="text-muted size-5" />} />
      {!pick ? (
        scan.isLoading ? <Skeleton className="h-20" /> : <Empty text={t('ai.marketsEmpty')} />
      ) : (
        <div className="flex items-center gap-4">
          <div className="min-w-0">
            <div className="text-lg font-bold">{pick.symbol}</div>
            <div className={cn('text-sm font-semibold', stance === 'buy' ? 'text-bull' : stance === 'sell' ? 'text-bear' : 'text-muted')}>
              {t(`ai.stance.${stance}`)}
              {pick.council && stance !== 'wait' && <span className="text-muted font-normal"> · {pick.council.confidence}%</span>}
            </div>
            <div className="text-muted mt-0.5 text-[11px]">{t('home.aiPickHint')}</div>
          </div>
          <Sparkline values={closes} width={160} height={52} className="ml-auto h-[52px] w-[45%] max-w-[200px]" />
        </div>
      )}
    </Card>
  )
}

function PositionsCard() {
  const { t } = useTranslation()
  const positions = useLive((s) => s.positions)
  const total = positions.reduce((a, p) => a + num(p.unrealized_pnl), 0)
  return (
    <Card>
      <CardHeader
        icon={<Activity />}
        title={t('dashboard.positions')}
        right={positions.length > 0 && <span className={cn('tabular text-sm font-bold', pnlClass(total))}>{fmtNum(total, 2, { sign: true })}</span>}
      />
      {positions.length === 0 ? (
        <p className="text-muted py-2 text-sm">{t('dashboard.noPositions')}</p>
      ) : (
        <ul className="divide-y divide-[var(--hairline)]">
          {positions.map((p) => (
            <PositionRow key={p.id} p={p} />
          ))}
        </ul>
      )}
    </Card>
  )
}

function RecentTrades() {
  const { t } = useTranslation()
  const nav = useNavigate()
  const q = useQuery({
    queryKey: ['trades', 'recent'],
    queryFn: () => get<Paged<Trade>>(`/trades${qs({ status: 'closed', page: 1, page_size: 4 })}`),
    staleTime: 15_000,
  })
  return (
    <Card>
      <CardHeader
        icon={<History />}
        title={t('home.recent')}
        right={
          <button onClick={() => nav('/history')} className="text-muted text-xs font-medium hover:text-[var(--fg)]">
            {t('home.all')}
          </button>
        }
      />
      {!q.data ? (
        <Skeleton className="h-24" />
      ) : q.data.items.length === 0 ? (
        <p className="text-muted py-2 text-sm">{t('home.noTrades')}</p>
      ) : (
        <ul className="divide-y divide-[var(--hairline)]">
          {q.data.items.map((tr) => (
            <li key={tr.id} className="flex items-center justify-between gap-3 py-2.5">
              <div className="min-w-0">
                <div className="flex items-center gap-2 text-sm font-semibold">
                  {tr.symbol}
                  <span className={cn('text-[11px] font-medium', tr.side === 'buy' ? 'text-bull' : 'text-bear')}>{t(`order.${tr.side}`)}</span>
                </div>
                <div className="text-muted text-[11px]">{tr.close_time ? fmtTime(tr.close_time * 1000, true) : ''}</div>
              </div>
              <span className={cn('tabular text-sm font-bold', pnlClass(tr.profit))}>{fmtNum(tr.profit, 2, { sign: true })}</span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

export default function DashboardPage() {
  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
      <BalanceHero />
      <RobotHero />
      <AiPick />
      <PositionsCard />
      <RecentTrades />
    </div>
  )
}
