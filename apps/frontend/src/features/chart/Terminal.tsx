/* Trading-terminal widgets around the chart: watchlist, 24h stats, order book, quick trade, bottom panel. */
import { useQueries, useQuery } from '@tanstack/react-query'
import { ArrowDownRight, ArrowUpRight, BookOpen, Eye, History as HistoryIcon, Layers3 } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { get, qs } from '@/lib/api'
import { cn, fmtNum, fmtPct, fmtPrice, num, pnlClass, timeAgo } from '@/lib/format'
import { useFlash, useSymbols } from '@/lib/hooks'
import { useLive } from '@/lib/store'
import type { Candle, Paged, Side, Trade } from '@/lib/types'
import { Card, CardHeader } from '@/ui/Card'
import { Badge, Empty, Segmented, Skeleton } from '@/ui/controls'
import { PositionRow } from '@/ui/PositionRow'
import { Sparkline } from '@/ui/Ring'

/* ——— last 24h of hourly candles per symbol (sparklines + 24h stats) ——— */
export function useDayCandles(symbols: string[]): Record<string, Candle[]> {
  const results = useQueries({
    queries: symbols.map((symbol) => ({
      queryKey: ['day', symbol],
      queryFn: () => get<{ candles: Candle[] }>(`/market/candles${qs({ symbol, tf: '1h', limit: 25 })}`),
      refetchInterval: 60_000,
      staleTime: 30_000,
    })),
  })
  const stamp = results.map((r) => r.dataUpdatedAt).join()
  return useMemo(() => {
    const out: Record<string, Candle[]> = {}
    symbols.forEach((s, i) => {
      const c = results[i]?.data?.candles
      if (c) out[s] = c.slice(-24)
    })
    return out
  }, [symbols.join(), stamp]) // eslint-disable-line react-hooks/exhaustive-deps
}

export interface DayStats {
  high: number
  low: number
  volume: number
  /** where the current price sits inside the 24h range, 0..100 */
  position: number
  rangePct: number
}

export function dayStats(candles: Candle[] | undefined, price: number): DayStats | null {
  if (!candles || candles.length === 0) return null
  let high = -Infinity
  let low = Infinity
  let volume = 0
  for (const c of candles) {
    high = Math.max(high, c.high)
    low = Math.min(low, c.low)
    volume += c.volume
  }
  if (Number.isFinite(price)) {
    high = Math.max(high, price)
    low = Math.min(low, price)
  }
  const span = high - low
  const position = span > 0 && Number.isFinite(price) ? ((price - low) / span) * 100 : 50
  return { high, low, volume, position, rangePct: low > 0 ? (span / low) * 100 : 0 }
}

function compact(v: number): string {
  if (v >= 1e9) return `${(v / 1e9).toFixed(2)}B`
  if (v >= 1e6) return `${(v / 1e6).toFixed(2)}M`
  if (v >= 1e3) return `${(v / 1e3).toFixed(1)}K`
  return v.toFixed(v < 10 ? 2 : 0)
}

/* ——— watchlist (desktop, left column) ——— */
export function Watchlist({ active, day }: { active: string; day: Record<string, Candle[]> }) {
  const { t } = useTranslation()
  const nav = useNavigate()
  const { data: symbols } = useSymbols()
  const tickers = useLive((s) => s.tickers)
  return (
    <Card className="!p-0">
      <div className="flex items-center gap-2 px-4 pt-4 pb-2">
        <Eye className="text-accent size-4" />
        <h3 className="text-sm font-semibold">{t('chart.watchlist')}</h3>
      </div>
      <ul className="pb-2">
        {(symbols ?? []).map((s) => {
          const tk = tickers[s.symbol]
          const on = s.symbol === active
          const closes = (day[s.symbol] ?? []).map((c) => c.close)
          if (tk && closes.length) closes[closes.length - 1] = num(tk.mid)
          return (
            <li key={s.symbol}>
              <button
                onClick={() => nav(`/chart/${s.symbol}`)}
                className={cn(
                  'relative grid w-full grid-cols-[1fr_auto] items-center gap-x-2 px-4 py-2.5 text-left transition-colors',
                  on ? 'bg-accent/8' : 'hover:bg-[color-mix(in_oklab,var(--fg)_4%,transparent)]',
                )}
              >
                {on && <span className="bg-accent absolute inset-y-2 left-0 w-0.5 rounded-full" />}
                <span className="min-w-0">
                  <span className="block truncate text-sm font-semibold">{s.symbol}</span>
                  <span className="text-muted block text-[11px] capitalize">{s.asset_class}</span>
                </span>
                <span className="text-right">
                  <span className="tabular block text-sm">{tk ? fmtPrice(tk.mid, s.digits) : '—'}</span>
                  <span className={cn('tabular block text-[11px]', pnlClass(tk?.change_pct))}>{tk ? fmtPct(tk.change_pct) : ''}</span>
                </span>
                <Sparkline values={closes} width={176} height={22} className="col-span-2 mt-1.5 w-full opacity-90" />
              </button>
            </li>
          )
        })}
      </ul>
    </Card>
  )
}

/* ——— 24h stats strip under the price ——— */
export function MarketStats({ stats, digits, atr, price }: { stats: DayStats | null; digits: number; atr: number | null; price: number }) {
  const { t } = useTranslation()
  if (!stats) return <Skeleton className="h-14 w-full" />
  const vol = atr && price ? (atr / price) * 100 : null
  const tiles = [
    { k: 'high24', v: fmtPrice(stats.high, digits), tone: 'text-bull' },
    { k: 'low24', v: fmtPrice(stats.low, digits), tone: 'text-bear' },
    { k: 'range24', v: fmtPct(stats.rangePct, 2, false) },
    { k: 'volatility', v: vol === null ? '—' : fmtPct(vol, 2, false), tone: 'text-gold' },
    { k: 'volume24', v: compact(stats.volume) },
  ]
  const tile = 'bg-sunken min-w-0 rounded-xl border border-[var(--hairline)] px-2.5 py-1.5'
  return (
    <div className="hidden grid-cols-3 gap-2 sm:grid md:grid-cols-6">
      {tiles.map((x) => (
        <div key={x.k} className={tile}>
          <div className="text-muted truncate text-[11px]" title={t(`chart.${x.k}`)}>
            {t(`chart.${x.k}`)}
          </div>
          <div className={cn('tabular text-[13px] font-semibold whitespace-nowrap', x.tone)}>{x.v}</div>
        </div>
      ))}
      {/* mini gauge: where the price sits between the 24h low and high */}
      <div className={tile} title={t('chart.rangePosition')}>
        <div className="text-muted truncate text-[11px]">{t('chart.rangeShort')}</div>
        <div className="flex items-center gap-2">
          <span className="tabular text-[13px] font-semibold">{Math.round(stats.position)}%</span>
          <div className="relative h-1.5 min-w-6 flex-1 rounded-full bg-gradient-to-r from-bear/70 via-gold/60 to-bull/70">
            <span
              className="absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-white shadow-[0_0_8px_rgba(255,255,255,0.6)]"
              style={{ left: `${stats.position}%` }}
            />
          </div>
        </div>
      </div>
    </div>
  )
}

/* ——— order book (market depth) ——— */
interface Book {
  supported: boolean
  simulated: boolean
  bids: [string, string][]
  asks: [string, string][]
}

export interface Level {
  price: number
  size: number
  total: number
}

/** cumulative totals from the best price outwards */
export function cumulate(rows: [string, string][]): Level[] {
  let total = 0
  return rows.map(([p, s]) => {
    total += num(s)
    return { price: num(p), size: num(s), total }
  })
}

function sizeFmt(v: number): string {
  return v >= 1000 ? compact(v) : fmtNum(v, v < 1 ? 4 : 2)
}

export function OrderBook({ symbol, digits, rows = 10, className }: { symbol: string; digits: number; rows?: number; className?: string }) {
  const { t } = useTranslation()
  const q = useQuery({
    queryKey: ['book', symbol, rows],
    queryFn: () => get<Book>(`/market/orderbook${qs({ symbol, depth: rows })}`),
    enabled: Boolean(symbol),
    refetchInterval: 1500,
  })
  const bids = useMemo(() => cumulate(q.data?.bids ?? []), [q.data])
  const asks = useMemo(() => cumulate(q.data?.asks ?? []), [q.data])
  const max = Math.max(bids.at(-1)?.total ?? 0, asks.at(-1)?.total ?? 0, 1e-12)
  const bidSum = bids.at(-1)?.total ?? 0
  const askSum = asks.at(-1)?.total ?? 0
  const buyShare = bidSum + askSum > 0 ? (bidSum / (bidSum + askSum)) * 100 : 50
  // mid and spread from the same snapshot as the ladder (the live ticker can be a tick ahead)
  const mid = bids[0] && asks[0] ? (bids[0].price + asks[0].price) / 2 : null
  const spread = bids[0] && asks[0] ? asks[0].price - bids[0].price : null
  const flash = useFlash(mid)

  const row = (l: Level, side: 'bid' | 'ask') => (
    <div key={`${side}${l.price}`} className="relative grid grid-cols-3 items-center px-3 py-[3px] text-xs">
      <span
        aria-hidden
        className={cn('absolute inset-y-px right-0 rounded-l-sm', side === 'bid' ? 'bg-bull/12' : 'bg-bear/12')}
        style={{ width: `${(l.total / max) * 100}%` }}
      />
      <span className={cn('tabular relative font-medium', side === 'bid' ? 'text-bull' : 'text-bear')}>{fmtPrice(l.price, digits)}</span>
      <span className="tabular relative text-right">{sizeFmt(l.size)}</span>
      <span className="tabular text-muted relative text-right">{sizeFmt(l.total)}</span>
    </div>
  )

  return (
    <Card className={cn('!p-0', className)}>
      <div className="flex items-center justify-between gap-2 px-4 pt-4 pb-2">
        <div className="flex items-center gap-2">
          <BookOpen className="text-accent size-4" />
          <h3 className="text-sm font-semibold">{t('chart.orderBook')}</h3>
        </div>
        {q.data?.simulated && (
          <Badge tone="warn" className="cursor-help">
            <span title={t('chart.simulatedHint')}>{t('chart.simulated')}</span>
          </Badge>
        )}
      </div>
      {q.isLoading ? (
        <div className="space-y-1.5 px-4 pb-4">
          {Array.from({ length: 8 }, (_, i) => (
            <Skeleton key={i} className="h-4" />
          ))}
        </div>
      ) : !q.data?.supported ? (
        <Empty icon={<Layers3 className="size-7" />} text={t('chart.depthUnsupported')} />
      ) : (
        <div className="pb-3">
          <div className="text-muted grid grid-cols-3 px-3 pb-1 text-[10px] tracking-wide uppercase">
            <span>{t('chart.price')}</span>
            <span className="text-right">{t('chart.size')}</span>
            <span className="text-right">{t('chart.total')}</span>
          </div>
          <div>{[...asks].reverse().map((l) => row(l, 'ask'))}</div>
          <div className="my-1 flex items-baseline justify-between border-y border-[var(--hairline)] bg-[color-mix(in_oklab,var(--fg)_3%,transparent)] px-3 py-1.5">
            <span className={cn('tabular text-base font-semibold', flash === 'up' && 'flash-up', flash === 'down' && 'flash-down')}>
              {mid === null ? '—' : fmtPrice(mid, digits + 1).replace(/0$/, '')}
            </span>
            <span className="text-muted tabular text-[11px]">
              {t('chart.spread')} {spread === null ? '—' : fmtPrice(spread, digits)}
            </span>
          </div>
          <div>{bids.map((l) => row(l, 'bid'))}</div>
          <div className="mt-2 px-3">
            <div className="flex h-1.5 overflow-hidden rounded-full">
              <div className="bg-bull" style={{ width: `${buyShare}%` }} />
              <div className="bg-bear flex-1" />
            </div>
            <div className="tabular mt-1 flex justify-between text-[11px]">
              <span className="text-bull">{Math.round(buyShare)}% {t('order.buy')}</span>
              <span className="text-bear">
                {t('order.sell')} {100 - Math.round(buyShare)}%
              </span>
            </div>
          </div>
        </div>
      )}
    </Card>
  )
}

/* ——— quick buy / sell (opens the order ticket — risk checks still apply) ——— */
export function QuickTrade({ symbol, digits, onPick }: { symbol: string; digits: number; onPick: (side: Side) => void }) {
  const { t } = useTranslation()
  const tk = useLive((s) => s.tickers[symbol])
  const btn = (side: Side) => (
    <button
      onClick={() => onPick(side)}
      className={cn(
        'btn-3d flex flex-1 flex-col items-center rounded-xl px-3 py-2 text-white transition active:translate-y-px',
        side === 'buy' ? 'bg-bull [--btn-glow:rgba(16,185,129,0.55)]' : 'bg-bear [--btn-glow:rgba(239,68,68,0.55)]',
      )}
    >
      <span className="flex items-center gap-1 text-[11px] font-semibold tracking-wider uppercase opacity-90">
        {side === 'buy' ? <ArrowUpRight className="size-3.5" /> : <ArrowDownRight className="size-3.5" />}
        {t(`order.${side}`)}
      </span>
      <span className="tabular text-base font-bold">{tk ? fmtPrice(side === 'buy' ? tk.ask : tk.bid, digits) : '—'}</span>
    </button>
  )
  return (
    <div className="flex gap-2">
      {btn('sell')}
      {btn('buy')}
    </div>
  )
}

/* ——— bottom panel: open positions / latest closed trades ——— */
export function BottomPanel() {
  const { t } = useTranslation()
  const positions = useLive((s) => s.positions)
  const [tab, setTab] = useState<'positions' | 'trades'>('positions')
  const trades = useQuery({
    queryKey: ['trades', 'recent'],
    queryFn: () => get<Paged<Trade>>(`/trades${qs({ status: 'closed', page: 1, page_size: 8 })}`),
    enabled: tab === 'trades',
    refetchInterval: 30_000,
  })
  return (
    <Card>
      <CardHeader
        icon={<HistoryIcon className="size-4" />}
        title={
          <Segmented
            value={tab}
            onChange={setTab}
            size="sm"
            options={[
              { value: 'positions', label: `${t('dashboard.positions')} · ${positions.length}` },
              { value: 'trades', label: t('chart.recentTrades') },
            ]}
          />
        }
      />
      {tab === 'positions' ? (
        positions.length === 0 ? (
          <Empty text={t('dashboard.noPositions')} />
        ) : (
          <ul className="divide-y divide-[var(--hairline)]">
            {positions.map((p) => (
              <PositionRow key={p.id} p={p} />
            ))}
          </ul>
        )
      ) : trades.isLoading ? (
        <Skeleton className="h-24" />
      ) : !trades.data?.items.length ? (
        <Empty text={t('app.empty')} />
      ) : (
        <ul className="divide-y divide-[var(--hairline)] text-sm">
          {trades.data.items.map((tr) => (
            <li key={tr.id} className="flex items-center gap-3 py-2">
              <span className={cn('grid size-7 shrink-0 place-items-center rounded-lg', tr.side === 'buy' ? 'bg-bull/12 text-bull' : 'bg-bear/12 text-bear')}>
                {tr.side === 'buy' ? <ArrowUpRight className="size-3.5" /> : <ArrowDownRight className="size-3.5" />}
              </span>
              <span className="min-w-0 flex-1 truncate font-medium">{tr.symbol}</span>
              {tr.r_multiple !== null && <span className="text-muted tabular text-xs">{fmtNum(tr.r_multiple, 2, { sign: true })}R</span>}
              <span className={cn('tabular w-20 text-right font-semibold', pnlClass(tr.profit))}>{fmtNum(tr.profit, 2, { sign: true })}</span>
              <span className="text-muted hidden w-16 text-right text-xs sm:inline">{tr.close_time ? timeAgo(tr.close_time) : ''}</span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}
