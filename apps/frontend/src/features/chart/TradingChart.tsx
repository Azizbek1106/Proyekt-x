import {
  ColorType,
  createChart,
  createSeriesMarkers,
  CrosshairMode,
  HistogramSeries,
  LineSeries,
  LineStyle,
} from 'lightweight-charts'
import type {
  IChartApi,
  IPriceLine,
  IPrimitivePaneRenderer,
  IPrimitivePaneView,
  ISeriesApi,
  ISeriesMarkersPluginApi,
  ISeriesPrimitive,
  SeriesAttachedParameter,
  SeriesMarker,
  Time,
  UTCTimestamp,
  SeriesPartialOptions,
  WhitespaceData,
} from 'lightweight-charts'
import { ChevronsRight } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { cn, fmtPrice } from '@/lib/format'
import type { ChartLayers } from '@/lib/store'
import type { Analysis, Candle, Position, Signal, Zone } from '@/lib/types'
import { Candles3DSeries } from './candles3d'
import type { Candle3DData, Candle3DOptions } from './candles3d'
import { bollinger, ema } from './indicators'

const BULL = '#10b981'
const BEAR = '#ef4444'
const BULL_A = (a: number) => `rgba(16,185,129,${a})`
const BEAR_A = (a: number) => `rgba(239,68,68,${a})`
const EMA_FAST = '#8b93ff'
const EMA_SLOW = '#f5b54a'
const CROSS = 'rgba(139,147,255,0.45)' // brand accent, quiet
const CROSS_LABEL = '#4f46e5'
const VOL_ALPHA = 0.2
const TZ_SHIFT = -new Date().getTimezoneOffset() * 60 // show local time on the axis
const ct = (t: number) => (t + TZ_SHIFT) as UTCTimestamp

/* ——— zones (order blocks / FVG) drawn as boxes under the candles ——— */
class ZonesPrimitive implements ISeriesPrimitive<Time> {
  private chart: SeriesAttachedParameter<Time>['chart'] | null = null
  private series: SeriesAttachedParameter<Time>['series'] | null = null
  private request: (() => void) | null = null
  private zones: Zone[] = []
  private dark = true

  attached(p: SeriesAttachedParameter<Time>) {
    this.chart = p.chart
    this.series = p.series
    this.request = p.requestUpdate
  }
  detached() {
    this.chart = null
    this.series = null
    this.request = null
  }
  set(zones: Zone[], dark: boolean) {
    this.zones = zones
    this.dark = dark
    this.request?.()
  }
  updateAllViews() {}

  private renderer: IPrimitivePaneRenderer = {
    draw: (target) => {
      const chart = this.chart
      const series = this.series
      if (!chart || !series || this.zones.length === 0) return
      target.useBitmapCoordinateSpace(({ context: ctx, horizontalPixelRatio: hr, verticalPixelRatio: vr, bitmapSize }) => {
        for (const z of this.zones) {
          const y1 = series.priceToCoordinate(z.top)
          const y2 = series.priceToCoordinate(z.bottom)
          if (y1 === null || y2 === null) continue
          const xs = chart.timeScale().timeToCoordinate(ct(z.time))
          const x = Math.max(0, (xs ?? 0) * hr)
          const top = Math.min(y1, y2) * vr
          const h = Math.max(1, Math.abs(y2 - y1) * vr)
          const bull = z.direction === 'bullish'
          const alpha = z.status === 'mitigated' ? 0.06 : z.status === 'tested' ? 0.12 : 0.18
          ctx.fillStyle = bull ? BULL_A(alpha) : BEAR_A(alpha)
          ctx.fillRect(x, top, bitmapSize.width - x, h)
          ctx.strokeStyle = bull ? BULL_A(0.45) : BEAR_A(0.45)
          ctx.lineWidth = 1 * hr
          if (z.status === 'mitigated') ctx.setLineDash([4 * hr, 4 * hr])
          ctx.strokeRect(x, top, bitmapSize.width - x, h)
          ctx.setLineDash([])
          ctx.font = `${10 * vr}px Inter, system-ui, sans-serif`
          ctx.fillStyle = this.dark ? 'rgba(255,255,255,0.55)' : 'rgba(15,23,42,0.55)'
          ctx.fillText(z.type === 'fvg' ? 'FVG' : 'OB', x + 4 * hr, top + 11 * vr)
        }
      })
    },
  }
  private view: IPrimitivePaneView = { zOrder: () => 'bottom', renderer: () => this.renderer }
  paneViews() {
    return [this.view]
  }
}

function cssVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

interface Props {
  candles: Candle[]
  digits: number
  analysis?: Analysis | null
  positions?: Position[]
  signal?: Signal | null
  layers: ChartLayers
  theme: 'dark' | 'light'
  live?: Candle | null
  resetKey: string
  /** OHLC line in the top-left corner (follows the finger / mouse) */
  legend?: boolean
}

interface Ohlc {
  open: number
  high: number
  low: number
  close: number
}

/** O H L C and the candle's change — of the candle under the finger, else the latest one. */
function Legend({ bar, digits }: { bar: Ohlc | null; digits: number }) {
  if (!bar) return null
  const up = bar.close >= bar.open
  const chg = bar.open ? ((bar.close - bar.open) / bar.open) * 100 : 0
  const v = (k: string, x: number) => (
    <span className="whitespace-nowrap">
      <span className="text-muted">{k}</span> <span className={up ? 'text-bull' : 'text-bear'}>{fmtPrice(x, digits)}</span>
    </span>
  )
  return (
    <div className="tabular pointer-events-none absolute top-1.5 left-2 z-[2] flex max-w-[calc(100%-5rem)] flex-wrap gap-x-2.5 gap-y-0.5 text-[11px] leading-tight">
      {v('O', bar.open)}
      {v('H', bar.high)}
      {v('L', bar.low)}
      {v('C', bar.close)}
      <span className={cn('whitespace-nowrap font-semibold', up ? 'text-bull' : 'text-bear')}>
        {chg >= 0 ? '+' : ''}
        {chg.toFixed(2)}%
      </span>
    </div>
  )
}

export function TradingChart({ candles, digits, analysis, positions = [], signal, layers, theme, live, resetKey, legend = true }: Props) {
  const { t } = useTranslation()
  const el = useRef<HTMLDivElement>(null)
  const chart = useRef<IChartApi | null>(null)
  const s = useRef<{
    candles: ISeriesApi<'Custom', Time, Candle3DData | WhitespaceData<Time>, Candle3DOptions, SeriesPartialOptions<Candle3DOptions>>
    volume: ISeriesApi<'Histogram'>
    ema21: ISeriesApi<'Line'>
    ema50: ISeriesApi<'Line'>
    bbU: ISeriesApi<'Line'>
    bbL: ISeriesApi<'Line'>
    markers: ISeriesMarkersPluginApi<Time>
    zones: ZonesPrimitive
  } | null>(null)
  const lines = useRef<IPriceLine[]>([])
  const lastTime = useRef(0)
  const lastReset = useRef('')
  const upLast = useRef<boolean | null>(null)
  const [hover, setHover] = useState<Ohlc | null>(null)
  const [latest, setLatest] = useState<Ohlc | null>(null)
  const [away, setAway] = useState(false) // scrolled back in history → offer a way back

  // create once
  useEffect(() => {
    if (!el.current) return
    const c = createChart(el.current, {
      autoSize: true,
      layout: { background: { type: ColorType.Solid, color: 'transparent' }, textColor: '#7d8696', fontFamily: 'Inter, system-ui, -apple-system, sans-serif', fontSize: 11 },
      grid: { vertLines: { visible: false }, horzLines: { color: 'rgba(255,255,255,0.035)' } },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: CROSS, labelBackgroundColor: CROSS_LABEL, style: LineStyle.Dashed },
        horzLine: { color: CROSS, labelBackgroundColor: CROSS_LABEL, style: LineStyle.Dashed },
      },
      rightPriceScale: { borderVisible: false, scaleMargins: { top: 0.1, bottom: 0.12 } },
      timeScale: { borderVisible: false, timeVisible: true, secondsVisible: false, rightOffset: 8 },
    })
    const candlesS = c.addCustomSeries(new Candles3DSeries(), { upColor: BULL, downColor: BEAR, depth: layers.candles3d })
    const volume = c.addSeries(HistogramSeries, { priceScaleId: 'vol', priceFormat: { type: 'volume' }, lastValueVisible: false, priceLineVisible: false })
    c.priceScale('vol').applyOptions({ scaleMargins: { top: 0.88, bottom: 0 } }) // a thin strip, not a wall
    const lineOpts = { lineWidth: 1 as const, lastValueVisible: false, priceLineVisible: false, crosshairMarkerVisible: false }
    const ema21 = c.addSeries(LineSeries, { ...lineOpts, lineWidth: 2, color: EMA_FAST })
    const ema50 = c.addSeries(LineSeries, { ...lineOpts, lineWidth: 2, color: EMA_SLOW })
    const bbU = c.addSeries(LineSeries, { ...lineOpts, color: 'rgba(148,163,184,0.6)', lineStyle: LineStyle.Dotted })
    const bbL = c.addSeries(LineSeries, { ...lineOpts, color: 'rgba(148,163,184,0.6)', lineStyle: LineStyle.Dotted })
    const markers = createSeriesMarkers(candlesS, [])
    const zones = new ZonesPrimitive()
    candlesS.attachPrimitive(zones)
    chart.current = c
    s.current = { candles: candlesS, volume, ema21, ema50, bbU, bbL, markers, zones }
    const onMove = (p: { seriesData: Map<unknown, unknown> }) => {
      const d = p.seriesData.get(candlesS) as Partial<Ohlc> | undefined
      setHover(d && d.close !== undefined ? (d as Ohlc) : null)
    }
    const onRange = () => setAway(c.timeScale().scrollPosition() < -2)
    c.subscribeCrosshairMove(onMove)
    c.timeScale().subscribeVisibleLogicalRangeChange(onRange)
    return () => {
      c.unsubscribeCrosshairMove(onMove)
      c.timeScale().unsubscribeVisibleLogicalRangeChange(onRange)
      c.remove()
      chart.current = null
      s.current = null
      lines.current = []
      upLast.current = null // a new series starts with the default colour
    }
  }, [])

  /** the price label on the right takes the colour of the latest candle; the legend shows it at rest */
  function markLast(k: Ohlc) {
    const up = k.close >= k.open
    if (upLast.current !== up) {
      upLast.current = up
      s.current?.candles.applyOptions({ color: up ? BULL : BEAR })
    }
    const b = { open: k.open, high: k.high, low: k.low, close: k.close }
    setLatest(b)
  }

  // theme
  useEffect(() => {
    const c = chart.current
    if (!c) return
    const bg = cssVar('--chart-bg') || 'transparent'
    const grid = cssVar('--chart-grid') || 'rgba(255,255,255,0.035)'
    const text = cssVar('--chart-text') || '#7d8696'
    c.applyOptions({
      layout: { background: { type: ColorType.Solid, color: bg }, textColor: text },
      grid: { vertLines: { visible: false }, horzLines: { color: grid } },
    })
  }, [theme])

  // candle style (3D boxes / flat)
  useEffect(() => {
    s.current?.candles.applyOptions({ depth: layers.candles3d })
  }, [layers.candles3d])

  // precision
  useEffect(() => {
    s.current?.candles.applyOptions({ priceFormat: { type: 'price', precision: digits, minMove: 1 / 10 ** digits } })
  }, [digits])

  // data
  useEffect(() => {
    const ss = s.current
    const c = chart.current
    if (!ss || !c) return
    ss.candles.setData(candles.map((k) => ({ time: ct(k.time), open: k.open, high: k.high, low: k.low, close: k.close })))
    ss.volume.setData(
      layers.volume
        ? candles.map((k) => ({ time: ct(k.time), value: k.volume, color: k.close >= k.open ? BULL_A(VOL_ALPHA) : BEAR_A(VOL_ALPHA) }))
        : [],
    )
    const last = candles.at(-1)
    if (last) markLast(last)
    const closes = candles.map((k) => k.close)
    const toLine = (vals: (number | null)[]) =>
      vals.flatMap((v, i) => (v === null ? [] : [{ time: ct(candles[i].time), value: v }]))
    ss.ema21.setData(layers.ema ? toLine(ema(closes, 21)) : [])
    ss.ema50.setData(layers.ema ? toLine(ema(closes, 50)) : [])
    const bb = bollinger(closes)
    ss.bbU.setData(layers.bb ? toLine(bb.upper) : [])
    ss.bbL.setData(layers.bb ? toLine(bb.lower) : [])
    lastTime.current = candles.length ? candles[candles.length - 1].time : 0
    if (lastReset.current !== resetKey && candles.length) {
      lastReset.current = resetKey
      // ~8px per bar: wide enough for the volumetric candles to read as boxes (zoom out freely)
      const bars = Math.max(40, Math.min(140, Math.round((el.current?.clientWidth ?? 800) / 8)))
      c.timeScale().setVisibleLogicalRange({ from: Math.max(0, candles.length - bars), to: candles.length + 6 })
    }
  }, [candles, layers.ema, layers.bb, layers.volume, resetKey])

  // live candle
  useEffect(() => {
    const ss = s.current
    if (!ss || !live || live.time < lastTime.current) return
    try {
      ss.candles.update({ time: ct(live.time), open: live.open, high: live.high, low: live.low, close: live.close })
      if (layers.volume)
        ss.volume.update({ time: ct(live.time), value: live.volume, color: live.close >= live.open ? BULL_A(VOL_ALPHA) : BEAR_A(VOL_ALPHA) })
      lastTime.current = live.time
      markLast(live)
    } catch {
      /* out-of-order update — next refetch fixes it */
    }
  }, [live, layers.volume])

  // overlays: price lines, zones, markers
  useEffect(() => {
    const ss = s.current
    if (!ss) return
    for (const l of lines.current) ss.candles.removePriceLine(l)
    lines.current = []
    const add = (price: number, color: string, title: string, style: LineStyle = LineStyle.Dashed, width: 1 | 2 = 1) =>
      lines.current.push(ss.candles.createPriceLine({ price, color, title, lineStyle: style, lineWidth: width, axisLabelVisible: true }))

    if (layers.levels && analysis) {
      // just the two levels that matter now: the nearest resistance above and support below the price
      const px = analysis.price
      const above = analysis.levels.filter((l) => l.price > px).sort((a, b) => a.price - b.price)[0]
      const below = analysis.levels.filter((l) => l.price < px).sort((a, b) => b.price - a.price)[0]
      for (const lv of [above, below]) {
        if (!lv) continue
        const res = lv.price > px
        lines.current.push(
          ss.candles.createPriceLine({
            price: lv.price,
            color: res ? BEAR_A(0.6) : BULL_A(0.6),
            title: res ? 'R' : 'S',
            lineStyle: LineStyle.Dotted,
            lineWidth: lv.strength >= 3 ? 2 : 1,
            axisLabelVisible: true,
          }),
        )
      }
      // the premium/discount midline belongs to the detailed (zones) view
      if (layers.zones && analysis.premium_discount) add(analysis.premium_discount.equilibrium, 'rgba(148,163,184,0.5)', 'EQ', LineStyle.SparseDotted)
    }
    if (layers.positions) {
      for (const p of positions) {
        add(Number(p.entry_price), '#94a3b8', `${p.side === 'buy' ? '▲' : '▼'} ${p.volume}`, LineStyle.Solid)
        if (p.sl) add(Number(p.sl), BEAR, 'SL', LineStyle.Solid, 2)
        if (p.tp) add(Number(p.tp), BULL, 'TP', LineStyle.Solid, 2)
      }
    }
    if (layers.signals && signal) {
      add(signal.entry, EMA_FAST, `${signal.side.toUpperCase()} ${signal.confidence}%`, LineStyle.Dashed)
      add(signal.sl, BEAR_A(0.8), 'SL?', LineStyle.Dashed)
      add(signal.tp, BULL_A(0.8), 'TP?', LineStyle.Dashed)
    }

    ss.zones.set(layers.zones && analysis ? analysis.zones : [], theme === 'dark')

    const mk: SeriesMarker<Time>[] = []
    if (layers.structure && analysis) {
      for (const b of analysis.structure_breaks)
        mk.push({
          time: ct(b.time),
          position: b.direction === 'bullish' ? 'belowBar' : 'aboveBar',
          color: b.kind === 'choch' ? '#f59e0b' : b.direction === 'bullish' ? BULL : BEAR,
          shape: 'circle',
          text: b.kind === 'choch' ? 'CHoCH' : 'BOS',
          size: 0.6,
        })
      for (const sw of analysis.sweeps)
        mk.push({ time: ct(sw.time), position: sw.direction === 'bullish' ? 'belowBar' : 'aboveBar', color: '#94a3b8', shape: 'square', text: '$', size: 0.5 })
    }
    if (layers.signals && signal)
      mk.push({
        time: ct(signal.candle_time),
        position: signal.side === 'buy' ? 'belowBar' : 'aboveBar',
        color: signal.side === 'buy' ? BULL : BEAR,
        shape: signal.side === 'buy' ? 'arrowUp' : 'arrowDown',
        text: `${signal.confidence}%`,
        size: 1.4,
      })
    mk.sort((a, b) => (a.time as number) - (b.time as number))
    ss.markers.setMarkers(mk)
  }, [analysis, positions, signal, layers, theme])

  return (
    <div className="relative h-full w-full">
      <div ref={el} className="h-full w-full" />
      {legend && <Legend bar={hover ?? latest} digits={digits} />}
      {away && (
        <button
          type="button"
          onClick={() => chart.current?.timeScale().scrollToRealTime()}
          className="bg-grad absolute right-16 bottom-9 z-[2] flex items-center gap-1 rounded-full px-3 py-1.5 text-xs font-semibold text-white shadow-lg"
        >
          {t('chart.latest')} <ChevronsRight className="size-3.5" />
        </button>
      )}
    </div>
  )
}
