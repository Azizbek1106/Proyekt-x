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
import { useEffect, useRef } from 'react'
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
}

export function TradingChart({ candles, digits, analysis, positions = [], signal, layers, theme, live, resetKey }: Props) {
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

  // create once
  useEffect(() => {
    if (!el.current) return
    const c = createChart(el.current, {
      autoSize: true,
      layout: { background: { type: ColorType.Solid, color: 'transparent' }, textColor: '#7d8696', fontFamily: 'Inter, system-ui, -apple-system, sans-serif', fontSize: 11 },
      grid: { vertLines: { color: 'rgba(255,255,255,0.035)' }, horzLines: { color: 'rgba(255,255,255,0.035)' } },
      crosshair: { mode: CrosshairMode.Normal, vertLine: { color: 'rgba(45,212,191,0.35)', labelBackgroundColor: '#0f766e' }, horzLine: { color: 'rgba(45,212,191,0.35)', labelBackgroundColor: '#0f766e' } },
      rightPriceScale: { borderVisible: false },
      timeScale: { borderVisible: false, timeVisible: true, secondsVisible: false, rightOffset: 8 },
    })
    const candlesS = c.addCustomSeries(new Candles3DSeries(), { upColor: BULL, downColor: BEAR, depth: layers.candles3d })
    const volume = c.addSeries(HistogramSeries, { priceScaleId: 'vol', priceFormat: { type: 'volume' }, lastValueVisible: false, priceLineVisible: false })
    c.priceScale('vol').applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } })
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
    return () => {
      c.remove()
      chart.current = null
      s.current = null
      lines.current = []
    }
  }, [])

  // theme
  useEffect(() => {
    const c = chart.current
    if (!c) return
    const bg = cssVar('--chart-bg') || 'transparent'
    const grid = cssVar('--chart-grid') || 'rgba(255,255,255,0.035)'
    const text = cssVar('--chart-text') || '#7d8696'
    c.applyOptions({
      layout: { background: { type: ColorType.Solid, color: bg }, textColor: text },
      grid: { vertLines: { color: grid }, horzLines: { color: grid } },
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
        ? candles.map((k) => ({ time: ct(k.time), value: k.volume, color: k.close >= k.open ? BULL_A(0.28) : BEAR_A(0.28) }))
        : [],
    )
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
        ss.volume.update({ time: ct(live.time), value: live.volume, color: live.close >= live.open ? BULL_A(0.28) : BEAR_A(0.28) })
      lastTime.current = live.time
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
      // the few levels closest to price matter; a wall of lines hides the candles
      const nearest = [...analysis.levels].sort((a, b) => Math.abs(a.price - analysis.price) - Math.abs(b.price - analysis.price)).slice(0, 5)
      for (const lv of nearest) {
        const res = lv.kind === 'resistance'
        lines.current.push(
          ss.candles.createPriceLine({
            price: lv.price,
            color: res ? BEAR_A(0.55) : BULL_A(0.55),
            title: `${res ? 'R' : 'S'}${lv.touches}`,
            lineStyle: LineStyle.Dotted,
            lineWidth: lv.strength >= 3 ? 2 : 1,
            axisLabelVisible: lv.strength >= 2,
          }),
        )
      }
      if (analysis.premium_discount) add(analysis.premium_discount.equilibrium, 'rgba(148,163,184,0.5)', 'EQ', LineStyle.SparseDotted)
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

  return <div ref={el} className="h-full w-full" />
}
