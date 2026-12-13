import { useQuery } from '@tanstack/react-query'
import { Brain, Layers, LogIn, Send, Target } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useParams } from 'react-router-dom'
import { get, qs } from '@/lib/api'
import { cn, fmtPct, fmtPrice, num, pnlClass } from '@/lib/format'
import { useFlash, useIsTrader, useSymbols } from '@/lib/hooks'
import { useAuth, useLive, usePrefs } from '@/lib/store'
import type { ChartLayers } from '@/lib/store'
import type { Analysis, Candle, Signal } from '@/lib/types'
import { live } from '@/lib/ws'
import { ForecastForm } from '@/features/lab/ForecastForm'
import { Badge, Button, Segmented, Skeleton } from '@/ui/controls'
import { GlassCard } from '@/ui/Glass'
import { Sheet } from '@/ui/Sheet'
import { AnalysisPanel } from './AnalysisPanel'
import { OrderTicket } from './OrderTicket'
import { TradingChart } from './TradingChart'

const TFS = ['1m', '5m', '15m', '1h', '4h', '1d'] as const
const LAYER_KEYS: (keyof ChartLayers)[] = ['ema', 'bb', 'levels', 'zones', 'structure', 'signals', 'positions', 'volume']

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
              'glass shrink-0 rounded-2xl px-3.5 py-2 text-left transition',
              on ? 'ring-violet/60 ring-2' : 'opacity-80 hover:opacity-100',
            )}
          >
            <div className="text-sm font-bold">{s.symbol}</div>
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
      <h1 className="text-2xl font-bold tracking-tight">{symbol}</h1>
      <span className={cn('tabular text-2xl font-semibold', flash === 'up' && 'flash-up', flash === 'down' && 'flash-down')}>{tk ? fmtPrice(tk.mid, digits) : '—'}</span>
      {tk && (
        <>
          <span className={cn('tabular text-sm font-semibold', pnlClass(tk.change_pct))}>{fmtPct(tk.change_pct)}</span>
          <span className="text-muted tabular text-xs">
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
  const [tab, setTab] = useState<'analysis' | 'ticket' | 'forecast'>('analysis')
  const [layersOpen, setLayersOpen] = useState(false)
  const [prefill, setPrefill] = useState<Signal | null>(null)

  useEffect(() => {
    if (symbol && symbol !== prefs.symbol) prefs.set({ symbol })
  }, [symbol])

  useEffect(() => {
    if (symbol) live.subscribe(symbol, tf)
  }, [symbol, tf])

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

  const panel = !user ? (
    <div className="flex flex-col items-center gap-3 py-6 text-center">
      <Brain className="text-violet size-8" />
      <p className="text-muted text-sm">{t('auth.noAccount')}</p>
      <Button variant="primary" icon={<LogIn className="size-4" />} onClick={() => nav('/login')}>
        {t('auth.login')}
      </Button>
    </div>
  ) : (
    <>
      <Segmented
        value={tab}
        onChange={setTab}
        size="sm"
        className="mb-4 w-full"
        options={[
          { value: 'analysis', label: t('chart.analysis') },
          ...(isTrader ? [{ value: 'ticket' as const, label: t('chart.ticket') }] : []),
          { value: 'forecast', label: t('chart.forecast') },
        ]}
      />
      {tab === 'analysis' &&
        (analysisQ.isLoading ? (
          <div className="space-y-2">
            <Skeleton className="h-6 w-40" />
            <Skeleton className="h-24" />
            <Skeleton className="h-40" />
          </div>
        ) : (
          <AnalysisPanel a={analysisQ.data} digits={digits} onUse={applySignal} />
        ))}
      {tab === 'ticket' && <OrderTicket symbol={symbol} digits={digits} ticker={ticker} atr={analysisQ.data?.indicators.atr ?? null} prefill={prefill} />}
      {tab === 'forecast' && <ForecastForm symbol={symbol} tf={tf} atr={analysisQ.data?.indicators.atr ?? null} />}
    </>
  )

  return (
    <div className="space-y-4">
      <SymbolStrip active={symbol} onPick={(s) => nav(`/chart/${s}`)} />
      <div className="grid gap-4 lg:grid-cols-[1fr_380px]">
        <GlassCard tilt={false} className="!p-3 sm:!p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-3 px-1">
            <PriceHeader symbol={symbol} digits={digits} />
            <div className="flex items-center gap-2">
              <Segmented value={tf} onChange={(v) => prefs.set({ tf: v })} size="sm" options={TFS.map((x) => ({ value: x, label: x }))} />
              <Button size="sm" variant="subtle" icon={<Layers className="size-4" />} onClick={() => setLayersOpen(true)} aria-label={t('chart.indicators')}>
                <span className="hidden sm:inline">{t('chart.indicators')}</span>
              </Button>
            </div>
          </div>
          {bestSignal && prefs.layers.signals && (
            <div className="mb-2 flex items-center gap-2 px-1 text-xs">
              <Target className="text-violet size-3.5" />
              <Badge tone={bestSignal.side === 'buy' ? 'bull' : 'bear'}>
                {t(`order.${bestSignal.side}`)} {bestSignal.confidence}%
              </Badge>
              <span className="text-muted truncate">{bestSignal.strategy.replace(/_/g, ' ')}</span>
              {isTrader && (
                <button onClick={() => applySignal(bestSignal)} className="text-violet ml-auto flex items-center gap-1 font-semibold">
                  <Send className="size-3" /> {t('analysis.useSignal')}
                </button>
              )}
            </div>
          )}
          <div className="h-[56vh] min-h-[340px] overflow-hidden rounded-2xl">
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
        </GlassCard>
        <GlassCard tilt={false} className="self-start lg:sticky lg:top-24 lg:max-h-[calc(100dvh-8rem)] lg:overflow-y-auto">
          {panel}
        </GlassCard>
      </div>

      <Sheet open={layersOpen} onClose={() => setLayersOpen(false)} title={t('chart.indicators')}>
        <div className="grid grid-cols-2 gap-2">
          {LAYER_KEYS.map((k) => (
            <button
              key={k}
              onClick={() => prefs.toggleLayer(k)}
              className={cn(
                'rounded-2xl px-3 py-3 text-left text-sm font-semibold ring-1 transition',
                prefs.layers[k] ? 'bg-violet/15 ring-violet/40' : 'text-muted ring-[var(--hairline)]',
              )}
            >
              {t(`chart.${k}`)}
            </button>
          ))}
        </div>
      </Sheet>
    </div>
  )
}
