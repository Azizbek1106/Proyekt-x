import { AreaSeries, ColorType, createChart, LineStyle } from 'lightweight-charts'
import type { IChartApi, ISeriesApi, UTCTimestamp } from 'lightweight-charts'
import { useEffect, useRef } from 'react'
import { usePrefs } from '@/lib/store'

const TZ_SHIFT = -new Date().getTimezoneOffset() * 60

/** Compact equity-curve chart (area), colour follows the overall result. */
export function EquityChart({ points, height = 220, baseline }: { points: { time: number; equity: number }[]; height?: number; baseline?: number }) {
  const el = useRef<HTMLDivElement>(null)
  const chart = useRef<IChartApi | null>(null)
  const series = useRef<ISeriesApi<'Area'> | null>(null)
  const theme = usePrefs((s) => s.theme)

  useEffect(() => {
    if (!el.current) return
    const c = createChart(el.current, {
      autoSize: true,
      layout: { background: { type: ColorType.Solid, color: 'transparent' }, textColor: theme === 'dark' ? '#9aa0b4' : '#5b6072', fontSize: 11 },
      grid: { vertLines: { visible: false }, horzLines: { color: theme === 'dark' ? 'rgba(255,255,255,0.05)' : 'rgba(15,23,42,0.06)' } },
      rightPriceScale: { borderVisible: false },
      timeScale: { borderVisible: false, timeVisible: true },
      handleScroll: false,
      handleScale: false,
    })
    series.current = c.addSeries(AreaSeries, { lineWidth: 2, priceLineVisible: false, lastValueVisible: true })
    chart.current = c
    return () => {
      c.remove()
      chart.current = null
      series.current = null
    }
  }, [theme])

  useEffect(() => {
    const s = series.current
    if (!s) return
    // de-duplicate / sort timestamps (several trades can close in the same second)
    const map = new Map<number, number>()
    for (const p of points) map.set(p.time, p.equity)
    const data = [...map.entries()].sort((a, b) => a[0] - b[0]).map(([t, v]) => ({ time: (t + TZ_SHIFT) as UTCTimestamp, value: v }))
    const up = data.length < 2 || data[data.length - 1].value >= data[0].value
    const col = up ? '#26a69a' : '#ef5350'
    s.applyOptions({ lineColor: col, topColor: up ? 'rgba(38,166,154,0.35)' : 'rgba(239,83,80,0.35)', bottomColor: 'rgba(0,0,0,0)' })
    s.setData(data)
    for (const l of s.priceLines()) s.removePriceLine(l)
    if (baseline !== undefined) s.createPriceLine({ price: baseline, color: 'rgba(148,163,184,0.5)', lineStyle: LineStyle.Dashed, lineWidth: 1, axisLabelVisible: false, title: '' })
    chart.current?.timeScale().fitContent()
  }, [points, baseline, theme])

  return <div ref={el} style={{ height }} className="w-full" />
}
