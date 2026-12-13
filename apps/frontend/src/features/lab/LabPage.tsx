import { useQuery } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import { Bot, CheckCircle2, FlaskConical, Play, Swords, User, XCircle } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { get, post } from '@/lib/api'
import { cn, fmtNum, fmtPct, fmtTime, num, pnlClass } from '@/lib/format'
import { errorText, useSymbols } from '@/lib/hooks'
import { useToasts } from '@/lib/store'
import type { BacktestJob, Forecast, ForecastStats, StrategyInfo } from '@/lib/types'
import { Badge, Button, Empty, Field, ProgressBar, Segmented, Skeleton, Slider, Stat } from '@/ui/controls'
import { EquityChart } from '@/ui/EquityChart'
import { CardHeader, GlassCard, PageTitle } from '@/ui/Glass'
import { Ring } from '@/ui/Ring'
import { ForecastForm } from './ForecastForm'

function VersusCard({ stats }: { stats: ForecastStats }) {
  const { t } = useTranslation()
  return (
    <GlassCard glow="violet" tilt={false}>
      <CardHeader icon={<Swords className="size-4" />} title={t('lab.forecasts')} subtitle={t('lab.forecastsHint')} />
      <div className="flex items-center justify-around gap-4 py-2">
        <div className="flex flex-col items-center gap-2">
          <Ring value={stats.hit_rate ?? 0} size={92} stroke={8} colors={['#8b5cf6', '#22d3ee']}>
            <User className="size-6" />
          </Ring>
          <div className="text-center">
            <div className="tabular text-xl font-bold">{stats.hit_rate !== null ? `${fmtNum(stats.hit_rate, 0)}%` : '—'}</div>
            <div className="text-muted text-xs">{t('lab.hitRate')}</div>
          </div>
        </div>
        <div className="text-muted text-2xl font-black">VS</div>
        <div className="flex flex-col items-center gap-2">
          <Ring value={stats.robot_hit_rate ?? 0} size={92} stroke={8} colors={['#26a69a', '#22d3ee']}>
            <Bot className="size-6" />
          </Ring>
          <div className="text-center">
            <div className="tabular text-xl font-bold">{stats.robot_hit_rate !== null ? `${fmtNum(stats.robot_hit_rate, 0)}%` : '—'}</div>
            <div className="text-muted text-xs">{t('lab.robotHitRate')}</div>
          </div>
        </div>
      </div>
      <div className="mt-3 grid grid-cols-3 gap-3 text-center">
        <Stat label={t('lab.avgScore')} value={stats.avg_score !== null ? fmtNum(stats.avg_score, 0) : '—'} />
        <Stat label={t('lab.agreement')} value={stats.robot_agreement !== null ? `${fmtNum(stats.robot_agreement, 0)}%` : '—'} />
        <Stat label="n" value={`${stats.resolved}/${stats.total}`} />
      </div>
    </GlassCard>
  )
}

function Forecasts() {
  const { t } = useTranslation()
  const q = useQuery({ queryKey: ['forecasts'], queryFn: () => get<{ items: Forecast[]; stats: ForecastStats }>('/forecasts'), refetchInterval: 30_000 })
  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <div className="space-y-4">
        {q.data ? <VersusCard stats={q.data.stats} /> : <Skeleton className="h-72" />}
      </div>
      <GlassCard tilt={false}>
        <CardHeader icon={<User className="size-4" />} title={t('chart.forecast')} />
        <ForecastForm />
      </GlassCard>
      <GlassCard tilt={false}>
        <CardHeader title={t('history.title')} />
        {!q.data ? (
          <Skeleton className="h-64" />
        ) : q.data.items.length === 0 ? (
          <Empty text={t('app.empty')} />
        ) : (
          <ul className="max-h-[520px] space-y-2 overflow-y-auto pr-1">
            {q.data.items.map((f) => (
              <li key={f.id} className="rounded-2xl bg-[color-mix(in_oklab,var(--fg)_4%,transparent)] p-3 text-sm">
                <div className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-1.5 font-semibold">
                    {f.symbol}
                    <Badge tone={f.direction === 'buy' ? 'bull' : 'bear'}>{t(`order.${f.direction}`)}</Badge>
                  </span>
                  {f.resolved ? (
                    <Badge tone={f.outcome === 'target' ? 'bull' : f.outcome === 'stop' ? 'bear' : 'neutral'}>
                      {t(`lab.outcome.${f.outcome}`)} · {f.score}
                    </Badge>
                  ) : (
                    <Badge tone="info">{t('lab.pending')}</Badge>
                  )}
                </div>
                <div className="text-muted tabular mt-1 text-xs">
                  {f.entry} → 🎯 {f.target} / ⛔ {f.stop} · {f.horizon_candles}×{f.timeframe} · {fmtTime(f.created_at, true)}
                </div>
                <div className="text-muted mt-1 text-xs">
                  {t('lab.robotSaid', {
                    dir: f.robot_direction ? t(`order.${f.robot_direction}`) : '—',
                    conf: f.robot_confidence !== null ? `(${f.robot_confidence}%)` : '',
                  })}
                </div>
                {f.note && <div className="mt-1 text-xs italic">“{f.note}”</div>}
              </li>
            ))}
          </ul>
        )}
      </GlassCard>
    </div>
  )
}

function Backtest() {
  const { t } = useTranslation()
  const { data: symbols } = useSymbols()
  const strategies = useQuery({ queryKey: ['strategies'], queryFn: () => get<StrategyInfo[]>('/bot/strategies') })
  const [symbol, setSymbol] = useState('')
  const [tf, setTf] = useState('15m')
  const [bars, setBars] = useState(3000)
  const [equity, setEquity] = useState(1000)
  const [risk, setRisk] = useState(1)
  const [minConf, setMinConf] = useState(60)
  const [sel, setSel] = useState<string[] | null>(null)
  const [jobId, setJobId] = useState<string | null>(null)
  const [starting, setStarting] = useState(false)

  useEffect(() => {
    if (!symbol && symbols?.length) setSymbol(symbols[0].symbol)
  }, [symbols, symbol])
  useEffect(() => {
    if (sel === null && strategies.data) setSel(strategies.data.filter((s) => !s.experimental).map((s) => s.name))
  }, [strategies.data, sel])

  const job = useQuery({
    queryKey: ['backtest', jobId],
    queryFn: () => get<BacktestJob>(`/backtest/${jobId}`),
    enabled: Boolean(jobId),
    refetchInterval: (q) => (q.state.data?.status === 'running' || !q.state.data ? 700 : false),
  })

  const start = async () => {
    setStarting(true)
    try {
      const r = await post<{ id: string }>('/backtest', { symbol, timeframe: tf, bars, start_equity: equity, risk_pct: risk, min_confidence: minConf, strategies: sel })
      setJobId(r.id)
    } catch (e) {
      useToasts.getState().push({ level: 'error', title: errorText(e) })
    } finally {
      setStarting(false)
    }
  }

  const res = job.data?.status === 'done' ? job.data.result : undefined
  const m = res?.metrics
  const running = job.data?.status === 'running'

  return (
    <div className="grid gap-4 lg:grid-cols-[340px_1fr]">
      <GlassCard tilt={false} className="self-start">
        <CardHeader icon={<FlaskConical className="size-4" />} title={t('lab.backtest')} subtitle={t('lab.backtestHint')} />
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-2.5">
            <Field label={t('history.symbol')}>
              <select className="field" value={symbol} onChange={(e) => setSymbol(e.target.value)}>
                {symbols?.map((s) => (
                  <option key={s.symbol}>{s.symbol}</option>
                ))}
              </select>
            </Field>
            <Field label={t('chart.timeframe')}>
              <select className="field" value={tf} onChange={(e) => setTf(e.target.value)}>
                {['5m', '15m', '1h', '4h'].map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </Field>
          </div>
          <Slider label={t('lab.bars')} value={bars} min={400} max={8000} step={100} onChange={setBars} />
          <Slider label={t('lab.startEquity')} value={equity} min={10} max={100000} step={10} onChange={setEquity} format={(v) => `$${v.toLocaleString()}`} />
          <Slider label={t('order.risk')} value={risk} min={0.1} max={2} step={0.1} onChange={setRisk} format={(v) => `${v.toFixed(1)}%`} />
          <Slider label={t('bot.minConfidence')} value={minConf} min={40} max={100} step={1} onChange={setMinConf} format={(v) => `${v}%`} />
          <div className="flex flex-wrap gap-1.5">
            {strategies.data?.map((s) => {
              const on = sel?.includes(s.name)
              return (
                <button
                  key={s.name}
                  onClick={() => setSel(on ? (sel ?? []).filter((x) => x !== s.name) : [...(sel ?? []), s.name])}
                  className={cn('rounded-full px-2.5 py-1 text-xs font-semibold ring-1', on ? 'bg-violet/15 ring-violet/40' : 'text-muted ring-[var(--hairline)]')}
                >
                  {s.name.replace(/_/g, ' ')}
                </button>
              )
            })}
          </div>
          <Button variant="primary" size="lg" className="w-full" loading={starting || running} disabled={!symbol || !sel?.length} onClick={start} icon={<Play className="size-4" />}>
            {running ? t('lab.running', { p: Math.round((job.data?.progress ?? 0) * 100) }) : t('lab.run')}
          </Button>
          {running && <ProgressBar value={(job.data?.progress ?? 0) * 100} />}
          {job.data?.status === 'error' && <p className="text-bear text-xs">{job.data.error}</p>}
        </div>
      </GlassCard>

      <div className="space-y-4">
        {!m || !res ? (
          <GlassCard tilt={false}>
            <Empty icon={<FlaskConical className="size-8" />} text={t('lab.backtestHint')} />
          </GlassCard>
        ) : (
          <>
            <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
              <GlassCard tilt={false} glow={m.eligible_for_live ? 'bull' : 'bear'}>
                <div className={cn('mb-4 flex items-center gap-2 rounded-2xl px-3 py-2 text-sm font-semibold', m.eligible_for_live ? 'bg-bull/10 text-bull' : 'bg-bear/10 text-bear')}>
                  {m.eligible_for_live ? <CheckCircle2 className="size-4" /> : <XCircle className="size-4" />}
                  {m.eligible_for_live ? t('lab.eligible') : t('lab.notEligible')}
                </div>
                <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-5">
                  <Stat label={t('history.netProfit')} value={fmtNum(m.net_profit, 2, { sign: true })} tone={pnlClass(m.net_profit)} sub={fmtPct(m.return_pct)} />
                  <Stat label={t('history.trades')} value={String(m.trades)} sub={m.win_rate !== null ? `${fmtNum(m.win_rate, 1)}%` : undefined} />
                  <Stat label={t('history.profitFactor')} value={m.profit_factor !== null ? String(m.profit_factor) : '∞'} tone={num(m.profit_factor as string) >= 1 ? 'text-bull' : 'text-bear'} />
                  <Stat label={t('history.maxDd')} value={`${fmtNum(m.max_drawdown_pct, 1)}%`} />
                  <Stat label={t('history.expectancy')} value={m.expectancy_r !== null ? `${fmtNum(m.expectancy_r, 2, { sign: true })}R` : '—'} tone={pnlClass(m.expectancy_r)} />
                  <Stat label={t('history.sharpe')} value={fmtNum(m.sharpe, 2)} />
                  <Stat label={t('lab.sortino')} value={fmtNum(m.sortino, 2)} />
                  <Stat label={t('history.ruinProb')} value={m.monte_carlo ? `${fmtNum(m.monte_carlo.probability * 100, 1)}%` : '—'} />
                  <Stat label={t('lab.exitReasons')} value={Object.entries(m.exit_reasons).map(([k, v]) => `${k}:${v}`).join(' ') || '—'} className="col-span-2" />
                </div>
              </GlassCard>
            </motion.div>
            <GlassCard tilt={false}>
              <CardHeader title={t('history.equityCurve')} />
              <EquityChart points={res.equity_curve} baseline={equity} height={260} />
            </GlassCard>
            <div className="grid gap-4 md:grid-cols-2">
              <GlassCard tilt={false}>
                <CardHeader title={t('lab.gate')} />
                <ul className="space-y-2 text-sm">
                  {Object.entries(m.gate).map(([k, ok]) => (
                    <li key={k} className="flex items-center gap-2">
                      {ok ? <CheckCircle2 className="text-bull size-4" /> : <XCircle className="text-bear size-4" />}
                      {t(`lab.gateKeys.${k}`, { defaultValue: k })}
                    </li>
                  ))}
                </ul>
                <p className="text-muted mt-3 text-[11px]">{m.disclaimer}</p>
              </GlassCard>
              <GlassCard tilt={false}>
                <CardHeader title={t('history.trades')} subtitle={`${res.trades.length}`} />
                <ul className="tabular max-h-64 space-y-1 overflow-y-auto pr-1 text-xs">
                  {res.trades
                    .slice()
                    .reverse()
                    .map((tr, i) => (
                      <li key={i} className="flex items-center justify-between gap-2">
                        <span className={tr.side === 'buy' ? 'text-bull' : 'text-bear'}>{tr.side === 'buy' ? '▲' : '▼'}</span>
                        <span className="text-muted flex-1 truncate">
                          {fmtTime(tr.entry_time, true)} · {tr.strategy.replace(/_/g, ' ')} · {tr.reason}
                        </span>
                        <span className={pnlClass(tr.r)}>{fmtNum(tr.r, 2, { sign: true })}R</span>
                      </li>
                    ))}
                </ul>
              </GlassCard>
            </div>
          </>
        )}
      </div>
    </div>
  )
}

export default function LabPage() {
  const { t } = useTranslation()
  const [tab, setTab] = useState<'versus' | 'backtest'>('versus')
  return (
    <div>
      <PageTitle
        title={t('lab.title')}
        right={
          <Segmented
            value={tab}
            onChange={setTab}
            options={[
              { value: 'versus', label: t('lab.forecasts') },
              { value: 'backtest', label: t('lab.backtest') },
            ]}
          />
        }
      />
      {tab === 'versus' ? <Forecasts /> : <Backtest />}
    </div>
  )
}
