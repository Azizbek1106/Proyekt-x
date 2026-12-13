import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  BarChart3,
  BookOpen,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Dice5,
  Download,
  GraduationCap,
  Info,
  Search,
  ThumbsUp,
} from 'lucide-react'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { get, patch, qs, request } from '@/lib/api'
import { cn, fmtDate, fmtDuration, fmtMoney, fmtNum, fmtPct, fmtPrice, fmtTime, num, pnlClass } from '@/lib/format'
import { errorText, useIsTrader, useLangText, useSymbols } from '@/lib/hooks'
import { useLive, useToasts } from '@/lib/store'
import type { Breakdown, CoachReport, JournalEntry, Paged, Stats, Trade } from '@/lib/types'
import { Checks } from '@/features/chart/OrderTicket'
import { Badge, Button, Empty, Field, Segmented, Skeleton, Stat } from '@/ui/controls'
import { EquityChart } from '@/ui/EquityChart'
import { CardHeader, GlassCard, PageTitle } from '@/ui/Glass'
import { Sheet } from '@/ui/Sheet'

/* ───────────── stats ───────────── */

function CalendarHeat({ days }: { days: Stats['calendar'] }) {
  const { t } = useTranslation()
  const map = new Map(days.map((d) => [d.date, d]))
  const end = new Date()
  const cells: { date: string; profit: number; trades: number }[] = []
  for (let i = 7 * 15 - 1; i >= 0; i--) {
    const d = new Date(end)
    d.setUTCDate(d.getUTCDate() - i)
    const key = d.toISOString().slice(0, 10)
    const x = map.get(key)
    cells.push({ date: key, profit: x ? num(x.profit) : 0, trades: x?.trades ?? 0 })
  }
  const max = Math.max(1, ...cells.map((c) => Math.abs(c.profit)))
  return (
    <GlassCard tilt={false}>
      <CardHeader icon={<CalendarDays className="size-4" />} title={t('history.calendar')} />
      <div className="no-scrollbar overflow-x-auto">
        <div className="grid grid-flow-col grid-rows-7 gap-1" style={{ width: 'max-content' }}>
          {cells.map((c) => {
            const a = c.trades ? 0.18 + (Math.abs(c.profit) / max) * 0.75 : 0
            return (
              <div
                key={c.date}
                title={`${c.date}: ${fmtNum(c.profit, 2, { sign: true })} · ${c.trades}`}
                className="size-3.5 rounded-[4px] ring-1 ring-[var(--hairline)]"
                style={{ background: c.trades ? (c.profit >= 0 ? `rgba(38,166,154,${a})` : `rgba(239,83,80,${a})`) : 'transparent' }}
              />
            )
          })}
        </div>
      </div>
    </GlassCard>
  )
}

function Histogram({ data }: { data: Stats['summary']['r_histogram'] }) {
  const { t } = useTranslation()
  const max = Math.max(1, ...data.map((d) => d.count))
  return (
    <GlassCard tilt={false}>
      <CardHeader icon={<BarChart3 className="size-4" />} title={t('history.distribution')} />
      {data.every((d) => d.count === 0) ? (
        <Empty text={t('app.empty')} />
      ) : (
        <div className="flex h-36 items-end gap-1.5">
          {data.map((d) => {
            const neg = d.bucket.trim().startsWith('<') || d.bucket.trim().startsWith('-')
            return (
              <div key={d.bucket} className="flex h-full flex-1 flex-col items-center justify-end gap-1">
                <span className="tabular text-muted text-[10px]">{d.count || ''}</span>
                <div className={cn('w-full rounded-t-md', neg ? 'bg-bear/70' : 'bg-bull/70')} style={{ height: `${(d.count / max) * 100}%`, minHeight: d.count ? 4 : 0 }} />
                <span className="text-muted text-[9px] whitespace-nowrap">{d.bucket}</span>
              </div>
            )
          })}
        </div>
      )}
    </GlassCard>
  )
}

function BreakdownTable({ title, rows, cur }: { title: string; rows: Breakdown[]; cur: string }) {
  const { t } = useTranslation()
  return (
    <GlassCard tilt={false}>
      <CardHeader title={title} />
      {rows.length === 0 ? (
        <Empty text={t('app.empty')} />
      ) : (
        <table className="tabular w-full text-sm">
          <thead className="text-muted text-left text-[11px] uppercase">
            <tr>
              <th className="pb-2 font-semibold" />
              <th className="pb-2 text-right font-semibold">#</th>
              <th className="pb-2 text-right font-semibold">{t('history.winRate')}</th>
              <th className="pb-2 text-right font-semibold">PF</th>
              <th className="pb-2 text-right font-semibold">P&L</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.key} className="border-hairline border-t">
                <td className="py-1.5 font-semibold">{r.key.replace(/_/g, ' ')}</td>
                <td className="py-1.5 text-right">{r.trades}</td>
                <td className="py-1.5 text-right">{fmtNum(r.win_rate, 0)}%</td>
                <td className="py-1.5 text-right">{r.profit_factor ?? '∞'}</td>
                <td className={cn('py-1.5 text-right font-semibold', pnlClass(r.profit))}>{fmtMoney(r.profit, cur, { sign: true })}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </GlassCard>
  )
}

function StatsView() {
  const { t } = useTranslation()
  const cur = useLive((s) => s.account?.currency ?? 'USD')
  const q = useQuery({ queryKey: ['stats'], queryFn: () => get<Stats>('/trades/stats') })
  const s = q.data?.summary
  if (!q.data || !s)
    return (
      <div className="grid gap-4 md:grid-cols-2">
        <Skeleton className="h-48" />
        <Skeleton className="h-48" />
      </div>
    )
  const ruin = s.risk_of_ruin
  return (
    <div className="space-y-4">
      <GlassCard tilt={false}>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-6">
          <Stat label={t('history.netProfit')} value={fmtMoney(s.total_profit, cur, { sign: true })} tone={pnlClass(s.total_profit)} sub={s.return_pct ? fmtPct(s.return_pct) : undefined} />
          <Stat label={t('history.trades')} value={String(s.trades)} sub={`${s.wins}W / ${s.losses}L`} />
          <Stat label={t('history.winRate')} value={s.win_rate !== null ? `${fmtNum(s.win_rate, 1)}%` : '—'} />
          <Stat label={t('history.profitFactor')} value={s.profit_factor ?? '—'} tone={s.profit_factor ? (num(s.profit_factor) >= 1 ? 'text-bull' : 'text-bear') : undefined} />
          <Stat label={t('history.expectancy')} value={s.expectancy_r !== null ? `${fmtNum(s.expectancy_r, 2, { sign: true })}R` : '—'} tone={pnlClass(s.expectancy_r)} />
          <Stat label={t('history.maxDd')} value={fmtPct(s.max_drawdown_pct, 1, false)} sub={fmtMoney(s.max_drawdown, cur)} />
          <Stat label={t('history.avgWin')} value={fmtMoney(s.avg_win, cur)} tone="text-bull" />
          <Stat label={t('history.avgLoss')} value={fmtMoney(s.avg_loss, cur)} tone="text-bear" />
          <Stat label={t('history.sharpe')} value={fmtNum(s.sharpe, 2)} />
          <Stat label={t('history.streaks')} value={`${s.max_win_streak} / ${s.max_loss_streak}`} />
          <Stat label={t('history.avgDuration')} value={fmtDuration(s.avg_duration_min)} />
          <Stat label="Kelly ¼" value={s.kelly ? fmtPct(num(s.kelly.quarter_capped) * 100, 1, false) : '—'} sub={s.kelly && !s.kelly.reliable ? t('app.preliminary') : undefined} />
        </div>
      </GlassCard>
      <GlassCard tilt={false}>
        <CardHeader title={t('history.equityCurve')} />
        {s.equity_curve.length > 1 ? <EquityChart points={s.equity_curve} baseline={s.equity_curve[0]?.equity} /> : <Empty text={t('app.empty')} />}
      </GlassCard>
      <div className="grid gap-4 lg:grid-cols-2">
        <CalendarHeat days={q.data.calendar} />
        <Histogram data={s.r_histogram} />
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        <BreakdownTable title={t('history.bySymbol')} rows={q.data.by_symbol} cur={cur} />
        <BreakdownTable title={t('history.byStrategy')} rows={q.data.by_strategy} cur={cur} />
        <BreakdownTable title={t('history.byOrigin')} rows={q.data.by_origin} cur={cur} />
      </div>
      <GlassCard tilt={false}>
        <CardHeader icon={<Dice5 className="size-4" />} title={t('history.ruin')} />
        {!ruin ? (
          <Empty text={t('coach.collect_more_data', { have: s.trades, need: 10 })} />
        ) : (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <Stat label={t('history.ruinProb')} value={fmtPct(ruin.probability * 100, 1, false)} tone={ruin.probability > 0.05 ? 'text-bear' : 'text-bull'} />
            <Stat label={t('history.medianEnd', { n: ruin.trades_per_path })} value={`×${fmtNum(ruin.median_final_equity, 2)}`} />
            <Stat label="P5 / P95" value={`×${fmtNum(ruin.p5_final_equity, 2)} / ×${fmtNum(ruin.p95_final_equity, 2)}`} />
            <Stat label={t('history.maxDd')} value={fmtPct(ruin.median_max_drawdown * 100, 1, false)} sub={`${ruin.paths} paths`} />
          </div>
        )}
      </GlassCard>
    </div>
  )
}

/* ───────────── coach ───────────── */

function CoachView() {
  const { t } = useTranslation()
  const q = useQuery({ queryKey: ['coach'], queryFn: () => get<CoachReport>('/coach') })
  const icon = { warn: AlertTriangle, good: ThumbsUp, info: Info }
  const tone = { warn: 'text-amber-400 bg-amber-400/10', good: 'text-bull bg-bull/10', info: 'text-cyan bg-cyan/10' }
  return (
    <GlassCard tilt={false} glow="violet">
      <CardHeader icon={<GraduationCap className="size-4" />} title={t('coach.title')} subtitle={t('coach.subtitle')} right={q.data && !q.data.reliable && <Badge tone="warn">{t('app.preliminary')}</Badge>} />
      {!q.data ? (
        <Skeleton className="h-40" />
      ) : (
        <ul className="space-y-2.5">
          {q.data.insights.map((ins, i) => {
            const Icon = icon[ins.level]
            const params = Object.fromEntries(Object.entries(ins.params).map(([k, v]) => [k, typeof v === 'string' ? v.replace(/_/g, ' ') : v ?? '—']))
            return (
              <li key={i} className="flex gap-3 rounded-2xl bg-[color-mix(in_oklab,var(--fg)_4%,transparent)] p-3">
                <span className={cn('grid size-8 shrink-0 place-items-center rounded-xl', tone[ins.level])}>
                  <Icon className="size-4" />
                </span>
                <div className="min-w-0 text-sm leading-relaxed">
                  {t(`coach.${ins.code}`, params as Record<string, string>)}
                  <div className="text-muted mt-0.5 text-[11px]">n = {ins.sample}</div>
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </GlassCard>
  )
}

/* ───────────── trades ───────────── */

function TradeDetail({ trade, onClose }: { trade: Trade | null; onClose: () => void }) {
  const { t } = useTranslation()
  const lang = useLangText()
  const qc = useQueryClient()
  const isTrader = useIsTrader()
  const [notes, setNotes] = useState('')
  const [tags, setTags] = useState('')
  const [busy, setBusy] = useState(false)
  const [loadedFor, setLoadedFor] = useState<number | null>(null)
  if (trade && loadedFor !== trade.id) {
    setLoadedFor(trade.id)
    setNotes(trade.notes ?? '')
    setTags(trade.tags.join(', '))
  }
  const save = async () => {
    if (!trade) return
    setBusy(true)
    try {
      await patch(`/trades/${trade.id}`, { notes, tags: tags.split(',').map((x) => x.trim()).filter(Boolean) })
      void qc.invalidateQueries({ queryKey: ['trades'] })
      useToasts.getState().push({ level: 'success', title: t('app.saved') })
    } catch (e) {
      useToasts.getState().push({ level: 'error', title: errorText(e) })
    } finally {
      setBusy(false)
    }
  }
  const digits = trade?.entry_price.includes('.') ? trade.entry_price.split('.')[1].length : 2
  return (
    <Sheet open={Boolean(trade)} onClose={onClose} title={trade ? `${trade.symbol} · ${t(`order.${trade.side}`)}` : ''} wide>
      {trade && (
        <div className="space-y-4 text-sm">
          <div className="tabular grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Stat label="P&L" value={fmtNum(trade.profit, 2, { sign: true })} tone={pnlClass(trade.profit)} sub={trade.r_multiple ? `${fmtNum(trade.r_multiple, 2, { sign: true })}R` : undefined} />
            <Stat label={t('analysis.entry')} value={fmtPrice(trade.entry_price, digits)} sub={fmtTime(trade.open_time, true)} />
            <Stat label={t('history.exit')} value={fmtPrice(trade.exit_price, digits)} sub={trade.close_time ? fmtTime(trade.close_time, true) : t('history.open')} />
            <Stat label={t('history.duration')} value={fmtDuration(trade.duration_min)} sub={trade.close_reason ? t(`history.closeReason.${trade.close_reason}`, { defaultValue: trade.close_reason }) : undefined} />
            <Stat label="SL / TP" value={`${fmtPrice(trade.sl, digits)} / ${fmtPrice(trade.tp, digits)}`} />
            <Stat label={t('order.volume')} value={trade.volume} sub={trade.commission !== '0.00' ? `fee ${trade.commission}` : undefined} />
            <Stat label={t('history.origin')} value={t(`history.${trade.origin}`, { defaultValue: trade.origin })} sub={trade.strategy.replace(/_/g, ' ')} />
            <Stat label={t('analysis.confidence')} value={trade.confidence !== null ? `${trade.confidence}%` : '—'} sub={trade.mode} />
          </div>
          {trade.reason?.explanation && (
            <div className="rounded-2xl bg-[color-mix(in_oklab,var(--fg)_4%,transparent)] p-3">
              <div className="mb-1.5 font-semibold">{t('history.reason')}</div>
              <ul className="space-y-1 text-xs">
                {trade.reason.explanation[lang].map((l, i) => (
                  <li key={i}>• {l}</li>
                ))}
              </ul>
            </div>
          )}
          {trade.reason?.risk && (
            <div className="rounded-2xl bg-[color-mix(in_oklab,var(--fg)_4%,transparent)] p-3">
              <div className="mb-1.5 font-semibold">{t('history.riskDecision')}</div>
              <Checks d={trade.reason.risk} />
            </div>
          )}
          <Field label={t('history.notes')}>
            <textarea className="field min-h-20" disabled={!isTrader} value={notes} maxLength={5000} onChange={(e) => setNotes(e.target.value)} />
          </Field>
          <Field label={t('history.tags')} hint={t('history.tagsHint')}>
            <input className="field" disabled={!isTrader} value={tags} onChange={(e) => setTags(e.target.value)} />
          </Field>
          {isTrader && (
            <Button variant="primary" loading={busy} onClick={save}>
              {t('app.save')}
            </Button>
          )}
        </div>
      )}
    </Sheet>
  )
}

function TradesView() {
  const { t } = useTranslation()
  const { data: symbols } = useSymbols()
  const [symbol, setSymbol] = useState('')
  const [result, setResult] = useState<'' | 'win' | 'loss'>('')
  const [origin, setOrigin] = useState('')
  const [status, setStatus] = useState<'' | 'open' | 'closed'>('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [sel, setSel] = useState<Trade | null>(null)
  const [exporting, setExporting] = useState(false)
  const params = { symbol, result, origin, status, search, page, page_size: 25 }
  const q = useQuery({
    queryKey: ['trades', params],
    queryFn: () => get<Paged<Trade>>(`/trades${qs(params)}`),
    placeholderData: keepPreviousData,
  })
  const pages = q.data ? Math.max(1, Math.ceil(q.data.total / q.data.page_size)) : 1

  const exportCsv = async () => {
    setExporting(true)
    try {
      const res = await request('/trades/export.csv')
      const blob = await res.blob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `trades-${new Date().toISOString().slice(0, 10)}.csv`
      a.click()
      URL.revokeObjectURL(url)
    } catch (e) {
      useToasts.getState().push({ level: 'error', title: errorText(e) })
    } finally {
      setExporting(false)
    }
  }

  const reset = <T,>(fn: (v: T) => void) => (v: T) => {
    fn(v)
    setPage(1)
  }

  return (
    <GlassCard tilt={false}>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div className="relative min-w-[160px] flex-1">
          <Search className="text-muted absolute top-1/2 left-3 size-4 -translate-y-1/2" />
          <input className="field !pl-9" placeholder={t('app.search')} value={search} onChange={(e) => reset(setSearch)(e.target.value)} />
        </div>
        <select className="field !w-auto" value={symbol} onChange={(e) => reset(setSymbol)(e.target.value)} aria-label={t('history.symbol')}>
          <option value="">{t('history.symbol')}: {t('app.all')}</option>
          {symbols?.map((s) => (
            <option key={s.symbol}>{s.symbol}</option>
          ))}
        </select>
        <select className="field !w-auto" value={origin} onChange={(e) => reset(setOrigin)(e.target.value)} aria-label={t('history.origin')}>
          <option value="">{t('history.origin')}: {t('app.all')}</option>
          <option value="robot">{t('history.robot')}</option>
          <option value="manual">{t('history.manual')}</option>
        </select>
        <Segmented
          size="sm"
          value={result}
          onChange={reset(setResult)}
          options={[
            { value: '', label: t('app.all') },
            { value: 'win', label: t('history.win') },
            { value: 'loss', label: t('history.loss') },
          ]}
        />
        <Segmented
          size="sm"
          value={status}
          onChange={reset(setStatus)}
          options={[
            { value: '', label: t('app.all') },
            { value: 'open', label: t('history.open') },
            { value: 'closed', label: t('history.closed') },
          ]}
        />
        <Button size="sm" icon={<Download className="size-4" />} loading={exporting} onClick={exportCsv}>
          {t('history.export')}
        </Button>
      </div>
      {!q.data ? (
        <Skeleton className="h-64" />
      ) : q.data.items.length === 0 ? (
        <Empty icon={<BookOpen className="size-8" />} text={t('app.empty')} />
      ) : (
        <div className="-mx-2 overflow-x-auto">
          <table className="tabular w-full min-w-[720px] text-sm">
            <thead className="text-muted text-left text-[11px] uppercase">
              <tr>
                <th className="px-2 pb-2 font-semibold">{t('history.symbol')}</th>
                <th className="px-2 pb-2 font-semibold">{t('analysis.entry')}</th>
                <th className="px-2 pb-2 font-semibold">{t('history.exit')}</th>
                <th className="px-2 pb-2 font-semibold">{t('order.volume')}</th>
                <th className="px-2 pb-2 font-semibold">{t('history.origin')}</th>
                <th className="px-2 pb-2 text-right font-semibold">R</th>
                <th className="px-2 pb-2 text-right font-semibold">P&L</th>
              </tr>
            </thead>
            <tbody>
              {q.data.items.map((tr) => (
                <tr key={tr.id} onClick={() => setSel(tr)} className="border-hairline cursor-pointer border-t transition hover:bg-[color-mix(in_oklab,var(--fg)_4%,transparent)]">
                  <td className="px-2 py-2">
                    <div className="flex items-center gap-1.5 font-semibold">
                      {tr.side === 'buy' ? <ArrowUpRight className="text-bull size-3.5" /> : <ArrowDownRight className="text-bear size-3.5" />}
                      {tr.symbol}
                      {tr.status === 'open' && <Badge tone="info">{t('history.open')}</Badge>}
                      {tr.status === 'orphaned' && <Badge tone="warn">{t('history.orphaned')}</Badge>}
                      {tr.close_reason === 'partial' && <Badge tone="accent">50%</Badge>}
                    </div>
                    <div className="text-muted text-[11px]">{fmtDate(tr.open_time)}</div>
                  </td>
                  <td className="px-2 py-2">
                    <div>{tr.entry_price}</div>
                    <div className="text-muted text-[11px]">{fmtTime(tr.open_time)}</div>
                  </td>
                  <td className="px-2 py-2">
                    <div>{tr.exit_price ?? '—'}</div>
                    <div className="text-muted text-[11px]">{tr.close_reason ? t(`history.closeReason.${tr.close_reason}`, { defaultValue: tr.close_reason }) : ''}</div>
                  </td>
                  <td className="px-2 py-2">{tr.volume}</td>
                  <td className="px-2 py-2">
                    <div>{t(`history.${tr.origin}`, { defaultValue: tr.origin })}</div>
                    <div className="text-muted text-[11px]">{tr.strategy.replace(/_/g, ' ')}</div>
                  </td>
                  <td className={cn('px-2 py-2 text-right', pnlClass(tr.r_multiple))}>{tr.r_multiple ? fmtNum(tr.r_multiple, 2, { sign: true }) : '—'}</td>
                  <td className={cn('px-2 py-2 text-right font-semibold', pnlClass(tr.profit))}>{fmtNum(tr.profit, 2, { sign: true })}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {q.data && q.data.total > q.data.page_size && (
        <div className="mt-4 flex items-center justify-center gap-3 text-sm">
          <Button size="sm" variant="ghost" disabled={page <= 1} onClick={() => setPage(page - 1)} aria-label="prev">
            <ChevronLeft className="size-4" />
          </Button>
          <span className="text-muted">{t('history.page', { page, pages })}</span>
          <Button size="sm" variant="ghost" disabled={page >= pages} onClick={() => setPage(page + 1)} aria-label="next">
            <ChevronRight className="size-4" />
          </Button>
        </div>
      )}
      <TradeDetail trade={sel} onClose={() => setSel(null)} />
    </GlassCard>
  )
}

/* ───────────── journal ───────────── */

function JournalView() {
  const { t } = useTranslation()
  const lang = useLangText()
  const [kind, setKind] = useState('')
  const counts = useQuery({ queryKey: ['journal-counts'], queryFn: () => get<Record<string, number>>('/journal/counts') })
  const q = useQuery({ queryKey: ['journal', kind], queryFn: () => get<JournalEntry[]>(`/journal${qs({ kind, limit: 150 })}`), refetchInterval: 15_000 })
  const kinds = useMemo(() => Object.entries(counts.data ?? {}).sort((a, b) => b[1] - a[1]), [counts.data])
  const [open, setOpen] = useState<number | null>(null)
  return (
    <GlassCard tilt={false}>
      <div className="no-scrollbar mb-4 flex gap-2 overflow-x-auto">
        <button onClick={() => setKind('')} className={cn('shrink-0 rounded-full px-3 py-1.5 text-xs font-semibold ring-1', !kind ? 'bg-violet/15 ring-violet/40' : 'text-muted ring-[var(--hairline)]')}>
          {t('app.all')}
        </button>
        {kinds.map(([k, n]) => (
          <button key={k} onClick={() => setKind(k)} className={cn('shrink-0 rounded-full px-3 py-1.5 text-xs font-semibold ring-1', kind === k ? 'bg-violet/15 ring-violet/40' : 'text-muted ring-[var(--hairline)]')}>
            {k.replace(/_/g, ' ')} <span className="opacity-60">{n}</span>
          </button>
        ))}
      </div>
      {!q.data ? (
        <Skeleton className="h-64" />
      ) : q.data.length === 0 ? (
        <Empty text={t('app.empty')} />
      ) : (
        <ul className="divide-y divide-[var(--hairline)]">
          {q.data.map((e) => {
            const expl = (e.payload.explanation as Record<string, string[]> | undefined)?.[lang]
            return (
              <li key={e.id} className="py-2.5">
                <button className="flex w-full items-start gap-3 text-left" onClick={() => setOpen(open === e.id ? null : e.id)}>
                  <span className="text-muted tabular w-28 shrink-0 text-xs">{fmtTime(e.time, true)}</span>
                  <Badge tone={e.kind.includes('reject') ? 'bear' : e.kind === 'signal' ? 'accent' : e.kind.includes('open') ? 'bull' : 'neutral'}>{e.kind.replace(/_/g, ' ')}</Badge>
                  <span className="min-w-0 flex-1 truncate text-sm">
                    {e.symbol && <b className="mr-1">{e.symbol}</b>}
                    {expl?.[0] ?? ''}
                  </span>
                </button>
                {open === e.id && (
                  <div className="mt-2 ml-0 space-y-2 sm:ml-31">
                    {expl && (
                      <ul className="space-y-0.5 text-xs">
                        {expl.map((l, i) => (
                          <li key={i}>• {l}</li>
                        ))}
                      </ul>
                    )}
                    <pre className="text-muted max-h-64 overflow-auto rounded-xl bg-black/20 p-3 font-mono text-[11px] leading-relaxed whitespace-pre-wrap">{JSON.stringify(e.payload, null, 2)}</pre>
                  </div>
                )}
              </li>
            )
          })}
        </ul>
      )}
    </GlassCard>
  )
}

export default function HistoryPage() {
  const { t } = useTranslation()
  const [tab, setTab] = useState<'stats' | 'trades' | 'journal' | 'coach'>('stats')
  const disclaimer = t('app.disclaimer')
  return (
    <div>
      <PageTitle
        title={t('history.title')}
        right={
          <Segmented
            value={tab}
            onChange={setTab}
            options={[
              { value: 'stats', label: t('history.stats') },
              { value: 'trades', label: t('history.trades') },
              { value: 'journal', label: t('history.journal') },
              { value: 'coach', label: t('history.coach') },
            ]}
          />
        }
      />
      {tab === 'stats' && <StatsView />}
      {tab === 'trades' && <TradesView />}
      {tab === 'journal' && <JournalView />}
      {tab === 'coach' && (
        <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
          <CoachView />
          <GlassCard tilt={false}>
            <p className="text-muted text-xs leading-relaxed">{disclaimer}</p>
          </GlassCard>
        </div>
      )}
    </div>
  )
}
