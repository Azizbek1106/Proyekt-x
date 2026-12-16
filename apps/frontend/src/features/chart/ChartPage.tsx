import { useQuery } from '@tanstack/react-query'
import { Brain, Check, LogIn, Maximize2, Minimize2, Send, SlidersHorizontal, Target } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router-dom'
import { get, qs } from '@/lib/api'
import { cn, fmtPct, fmtPrice, num, pnlClass } from '@/lib/format'
import { useFlash, useIsTrader, useMediaQuery, useSymbols } from '@/lib/hooks'
import { useAuth, useLive, usePrefs } from '@/lib/store'
import type { Analysis, Candle, Side, Signal } from '@/lib/types'
import { live } from '@/lib/ws'
import { ForecastForm } from '@/features/ai/ForecastForm'
import { Badge, Button, Segmented, Skeleton, Toggle } from '@/ui/controls'
import { Card } from '@/ui/Card'
import { Sheet } from '@/ui/Sheet'
import { AnalysisPanel } from './AnalysisPanel'
import { OrderTicket } from './OrderTicket'
import { BottomPanel, dayStats, MarketStats, OrderBook, QuickTrade, useDayCandles, Watchlist } from './Terminal'
import { TradingChart } from './TradingChart'
import { LAYER_KEYS, type Preset, PRESETS, presetOf } from './views'

const TFS = ['1m', '5m', '15m', '1h', '4h', '1d'] as const

/** "Ko'rinish": pick a view; single layers are one level deeper for those who want them. */
function ViewSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t } = useTranslation()
  const prefs = usePrefs()
  const current = presetOf(prefs.layers)
  return (
    <Sheet open={open} onClose={onClose} title={t('chart.view')}>
      <div className="space-y-2">
        {(Object.keys(PRESETS) as Preset[]).map((p) => (
          <button
            key={p}
            type="button"
            onClick={() => prefs.set({ layers: { ...prefs.layers, ...PRESETS[p] } })}
            className={cn(
              'flex w-full items-center gap-3 rounded-2xl p-3 text-left ring-1 transition-colors',
              current === p ? 'bg-grad-soft ring-accent/40' : 'bg-sunken ring-transparent hover:ring-[var(--border)]',
            )}
          >
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-semibold">{t(`chart.preset.${p}`)}</span>
              <span className="text-muted block text-xs leading-snug">{t(`chart.presetLine.${p}`)}</span>
            </span>
            {current === p && <Check className="text-accent size-5 shrink-0" />}
          </button>
        ))}
      </div>
      <details className="mt-4">
        <summary className="text-muted cursor-pointer text-sm select-none">{t('chart.layersTitle')}</summary>
        <div className="mt-2 divide-y divide-[var(--hairline)]">
          {LAYER_KEYS.map((k) => (
            <div key={k} className="py-2.5">
              <Toggle checked={prefs.layers[k]} onChange={() => prefs.toggleLayer(k)} label={t(`chart.${k}`)} />
            </div>
          ))}
        </div>
      </details>
    </Sheet>
  )
}

function SymbolStrip({ active, onPick }: { active: string; onPick: (s: string) => void }) {
  const { data } = useSymbols()
  const tickers = useLive((s) => s.tickers)
  return (
    <div className="no-scrollbar -mx-3 flex gap-2 overflow-x-auto px-3 pb-1 sm:mx-0 sm:px-0">
      {(data ?? []).map((s) => {
        const tk = tickers[s.symbol]
        const on = s.symbol === active
        return (
          <button
            key={s.symbol}
            onClick={() => onPick(s.symbol)}
            className={cn(
              'surface shrink-0 rounded-xl px-3.5 py-2 text-left transition-colors',
              on ? '!border-accent/70 shadow-[0_0_0_1px_var(--accent)_inset]' : 'text-muted hover:text-[var(--fg)]',
            )}
          >
            <div className="text-sm font-semibold">{s.symbol}</div>
            <div className="tabular flex gap-2 text-xs">
              <span>{tk ? fmtPrice(tk.mid, s.digits) : '—'}</span>
              <span className={pnlClass(tk?.change_pct)}>{tk ? fmtPct(tk.change_pct) : ''}</span>
            </div>
          </button>
        )
      })}
    </div>
  )
}

function PriceHeader({ symbol, digits }: { symbol: string; digits: number }) {
  const { t } = useTranslation()
  const tk = useLive((s) => s.tickers[symbol])
  const flash = useFlash(tk ? num(tk.mid) : null)
  return (
    <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
      <h1 className="text-2xl font-semibold tracking-tight">{symbol}</h1>
      <span className={cn('tabular text-glow text-2xl font-semibold', flash === 'up' && 'flash-up', flash === 'down' && 'flash-down')}>{tk ? fmtPrice(tk.mid, digits) : '—'}</span>
      {tk && (
        <>
          <span className={cn('tabular text-sm font-semibold', pnlClass(tk.change_pct))}>{fmtPct(tk.change_pct)}</span>
          <span className="text-muted tabular hidden text-xs sm:inline">
            {t('chart.bid')} {fmtPrice(tk.bid, digits)} · {t('chart.ask')} {fmtPrice(tk.ask, digits)} · {t('chart.spread')} {fmtPrice(tk.spread, digits)}
          </span>
        </>
      )}
    </div>
  )
}

export default function ChartPage() {
  const { t } = useTranslation()
  const params = useParams()
  const nav = useNavigate()
  const prefs = usePrefs()
  const user = useAuth((s) => s.user)
  const isTrader = useIsTrader()
  const { data: symbols } = useSymbols()
  const symbol = params.symbol ?? prefs.symbol ?? symbols?.[0]?.symbol ?? ''
  const tf = prefs.tf
  const spec = symbols?.find((s) => s.symbol === symbol)
  const digits = spec?.digits ?? 5
  const [tab, setTab] = useState<'analysis' | 'ticket' | 'forecast' | 'book'>('analysis')
  const [prefill, setPrefill] = useState<Signal | null>(null)
  const [preset, setPreset] = useState<{ side: Side; n: number } | null>(null)
  const [viewOpen, setViewOpen] = useState(false)
  const [full, setFull] = useState(false)
  const view = presetOf(prefs.layers)
  const wide = useMediaQuery('(min-width: 1024px)')
  const allSymbols = useMemo(() => (symbols ?? []).map((x) => x.symbol), [symbols])
  const day = useDayCandles(allSymbols)

  useEffect(() => {
    if (symbol && symbol !== prefs.symbol) prefs.set({ symbol })
  }, [symbol])

  useEffect(() => {
    if (symbol) live.subscribe(symbol, tf)
  }, [symbol, tf])

  // full screen: Escape or the back gesture closes it, the page behind does not scroll
  useEffect(() => {
    if (!full) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setFull(false)
    window.addEventListener('keydown', onKey)
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      window.removeEventListener('keydown', onKey)
      document.body.style.overflow = prev
    }
  }, [full])

  const candlesQ = useQuery({
    queryKey: ['candles', symbol, tf],
    queryFn: () => get<{ candles: Candle[] }>(`/market/candles${qs({ symbol, tf, limit: 600 })}`),
    enabled: Boolean(symbol),
    refetchInterval: 60_000,
  })
  const analysisQ = useQuery({
    queryKey: ['analysis', symbol, tf],
    queryFn: () => get<Analysis>(`/analysis/${encodeURIComponent(symbol)}${qs({ tf })}`),
    enabled: Boolean(symbol && user),
    refetchInterval: 20_000,
  })
  const lastCandle = useLive((s) => s.lastCandle)
  const liveCandle = lastCandle && lastCandle.symbol === symbol && lastCandle.tf === tf ? lastCandle.candle : null
  const positions = useLive((s) => s.positions)
  const symPositions = useMemo(() => positions.filter((p) => p.symbol === symbol), [positions, symbol])
  const ticker = useLive((s) => s.tickers[symbol])
  const bestSignal = analysisQ.data?.signals[0] ?? null

  const applySignal = (s: Signal) => {
    setPrefill({ ...s })
    setTab('ticket')
  }
  const quick = (side: Side) => {
    setPreset((p) => ({ side, n: (p?.n ?? 0) + 1 }))
    setTab('ticket')
  }
  const price = ticker ? num(ticker.mid) : NaN
  const stats = dayStats(day[symbol], price)
  // the order book has its own card on wide screens; on phones it is one more tab
  const activeTab = wide && tab === 'book' ? 'analysis' : tab

  const panel = !user ? (
    <div className="flex flex-col items-center gap-3 py-6 text-center">
      <Brain className="text-accent size-8" />
      <p className="text-muted text-sm">{t('auth.noAccount')}</p>
      <Button variant="primary" icon={<LogIn className="size-4" />} onClick={() => nav('/login')}>
        {t('auth.login')}
      </Button>
    </div>
  ) : (
    <>
      {isTrader && (
        <div className="mb-3">
          <QuickTrade symbol={symbol} digits={digits} onPick={quick} />
        </div>
      )}
      <Segmented
        value={activeTab}
        onChange={setTab}
        size="sm"
        className="mb-4 w-full"
        options={[
          { value: 'analysis', label: t('chart.analysis') },
          ...(isTrader ? [{ value: 'ticket' as const, label: t('chart.ticket') }] : []),
          ...(wide ? [] : [{ value: 'book' as const, label: t('chart.book') }]),
          { value: 'forecast', label: t('chart.forecast') },
        ]}
      />
      {activeTab === 'analysis' &&
        (analysisQ.isLoading ? (
          <div className="space-y-2">
            <Skeleton className="h-6 w-40" />
            <Skeleton className="h-24" />
            <Skeleton className="h-40" />
          </div>
        ) : (
          <AnalysisPanel a={analysisQ.data} digits={digits} onUse={applySignal} />
        ))}
      {activeTab === 'ticket' && (
        <OrderTicket symbol={symbol} digits={digits} ticker={ticker} atr={analysisQ.data?.indicators.atr ?? null} prefill={prefill} preset={preset} />
      )}
      {activeTab === 'book' && <OrderBook symbol={symbol} digits={digits} rows={8} className="!border-0 !bg-transparent !shadow-none ![backdrop-filter:none]" />}
      {activeTab === 'forecast' && <ForecastForm symbol={symbol} tf={tf} atr={analysisQ.data?.indicators.atr ?? null} />}
    </>
  )

  const chartCard = (
    <Card
      className={cn(
        '!p-3 sm:!p-4',
        full && '!fixed inset-0 z-50 flex flex-col !rounded-none !border-0 !bg-[var(--bg)] ![backdrop-filter:none] pt-[max(0.75rem,env(safe-area-inset-top))] pb-[max(0.75rem,env(safe-area-inset-bottom))]',
      )}
    >
      <div className="mb-3 space-y-3 px-1">
        <PriceHeader symbol={symbol} digits={digits} />
        <MarketStats stats={stats} digits={digits} atr={analysisQ.data?.indicators.atr ?? null} price={price} />
      </div>
      <div className="mb-2 flex items-center gap-2 px-1">
        <div className="no-scrollbar min-w-0 flex-1 overflow-x-auto">
          <Segmented value={tf} onChange={(v) => prefs.set({ tf: v })} size="sm" options={TFS.map((x) => ({ value: x, label: x }))} />
        </div>
        <button
          type="button"
          onClick={() => setViewOpen(true)}
          className="text-muted flex h-8 shrink-0 items-center gap-1.5 rounded-lg px-2.5 text-xs font-medium ring-1 ring-[var(--border)] transition-colors hover:text-[var(--fg)]"
          aria-label={t('chart.view')}
        >
          <SlidersHorizontal className="size-3.5" />
          <span className="text-[var(--fg)]">{view ? t(`chart.preset.${view}`) : t('chart.preset.custom')}</span>
        </button>
        <button
          type="button"
          onClick={() => setFull((v) => !v)}
          className="text-muted grid size-8 shrink-0 place-items-center rounded-lg ring-1 ring-[var(--border)] transition-colors hover:text-[var(--fg)]"
          aria-label={full ? t('chart.exitFullscreen') : t('chart.fullscreen')}
          title={full ? t('chart.exitFullscreen') : t('chart.fullscreen')}
        >
          {full ? <Minimize2 className="size-4" /> : <Maximize2 className="size-4" />}
        </button>
      </div>
      {bestSignal && prefs.layers.signals && (
        <div className="mb-2 flex items-center gap-2 px-1 text-xs">
          <Target className="text-accent size-3.5" />
          <Badge tone={bestSignal.side === 'buy' ? 'bull' : 'bear'}>
            {t(`order.${bestSignal.side}`)} {bestSignal.confidence}%
          </Badge>
          <span className="text-muted truncate">{bestSignal.strategy.replace(/_/g, ' ')}</span>
          {isTrader && (
            <button onClick={() => applySignal(bestSignal)} className="text-accent ml-auto flex items-center gap-1 font-semibold">
              <Send className="size-3" /> {t('analysis.useSignal')}
            </button>
          )}
        </div>
      )}
      <div className={cn('overflow-hidden rounded-xl', full ? 'min-h-0 flex-1' : 'h-[56vh] min-h-[340px] lg:h-[60vh]')}>
        {candlesQ.data ? (
          <TradingChart
            candles={candlesQ.data.candles}
            digits={digits}
            analysis={analysisQ.data}
            positions={symPositions}
            signal={bestSignal}
            layers={prefs.layers}
            theme={prefs.theme}
            live={liveCandle}
            resetKey={`${symbol}:${tf}`}
          />
        ) : (
          <Skeleton className="h-full w-full" />
        )}
      </div>
      <ViewSheet open={viewOpen} onClose={() => setViewOpen(false)} />
    </Card>
  )

  return (
    <div className="space-y-4">
      <div className="xl:hidden">
        <SymbolStrip active={symbol} onPick={(s) => nav(`/chart/${s}`)} />
      </div>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_340px] xl:grid-cols-[236px_minmax(0,1fr)_340px]">
        <aside className="hidden xl:block">
          <div className="sticky top-20">
            <Watchlist active={symbol} day={day} />
          </div>
        </aside>
        <div className="min-w-0 space-y-4">
          {chartCard}
          {wide && user && <BottomPanel />}
        </div>
        <div className="min-w-0 space-y-4">
          {wide && <OrderBook symbol={symbol} digits={digits} />}
          <Card className="self-start">{panel}</Card>
        </div>
        {!wide && user && <BottomPanel />}
      </div>
    </div>
  )
}
