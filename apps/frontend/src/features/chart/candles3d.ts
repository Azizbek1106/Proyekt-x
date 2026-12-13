/**
 * Volumetric candlesticks for lightweight-charts (custom series).
 *
 * Each candle body is drawn as a small extruded box: a shaded front face, a darker side face and a
 * lighter top face receding up-right, plus a glassy sheen. With `depth: false` (or when zoomed far
 * out) the same series draws ordinary flat candles, so markers, price lines and primitives attached
 * to the series keep working whichever style is chosen.
 */
import { customSeriesDefaultOptions } from 'lightweight-charts'
import type {
  CustomData,
  CustomSeriesOptions,
  CustomSeriesPricePlotValues,
  CustomSeriesWhitespaceData,
  ICustomSeriesPaneRenderer,
  ICustomSeriesPaneView,
  PaneRendererCustomData,
  PriceToCoordinateConverter,
  Time,
} from 'lightweight-charts'

export interface Candle3DData extends CustomData<Time> {
  open: number
  high: number
  low: number
  close: number
}

export interface Candle3DOptions extends CustomSeriesOptions {
  upColor: string
  downColor: string
  /** extrude bodies into boxes (false = flat candles) */
  depth: boolean
}

type RenderTarget = Parameters<ICustomSeriesPaneRenderer['draw']>[0]
type RGB = [number, number, number]

export function hexToRgb(hex: string): RGB {
  const h = hex.replace('#', '')
  const full = h.length === 3 ? h.split('').map((c) => c + c).join('') : h
  const n = parseInt(full, 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

/** mix towards white (amount > 0) or black (amount < 0) */
export function shade([r, g, b]: RGB, amount: number, alpha = 1): string {
  const t = amount < 0 ? 0 : 255
  const p = Math.abs(amount)
  const mix = (c: number) => Math.round(c + (t - c) * p)
  return `rgba(${mix(r)},${mix(g)},${mix(b)},${alpha})`
}

/** Body width in bitmap pixels — same formula lightweight-charts uses for its own candles. */
export function bodyWidth(barSpacing: number, pixelRatio: number): number {
  if (barSpacing >= 2.5 && barSpacing <= 4) return Math.floor(3 * pixelRatio)
  const coeff = 1 - (0.2 * Math.atan(Math.max(4, barSpacing) - 4)) / (Math.PI * 0.5)
  const res = Math.floor(barSpacing * coeff * pixelRatio)
  return Math.max(Math.floor(pixelRatio), Math.min(res, Math.floor(barSpacing * pixelRatio)))
}

/** Extrusion offset (bitmap px) for a body width; 0 when bodies are too thin to read as boxes. */
export function extrusion(width: number, pixelRatio: number, enabled: boolean): number {
  if (!enabled || width < 5 * pixelRatio) return 0
  return Math.min(Math.round(width * 0.42), Math.round(7 * pixelRatio))
}

class Candles3DRenderer implements ICustomSeriesPaneRenderer {
  private data: PaneRendererCustomData<Time, Candle3DData> | null = null
  private opts: Candle3DOptions | null = null

  update(data: PaneRendererCustomData<Time, Candle3DData>, opts: Candle3DOptions) {
    this.data = data
    this.opts = opts
  }

  draw(target: RenderTarget, toY: PriceToCoordinateConverter): void {
    const data = this.data
    const o = this.opts
    if (!data || !o || data.visibleRange === null) return
    const { from, to } = data.visibleRange
    target.useBitmapCoordinateSpace(({ context: ctx, horizontalPixelRatio: hr, verticalPixelRatio: vr }) => {
      const w = bodyWidth(data.barSpacing, hr)
      const dx = extrusion(w, hr, o.depth)
      const dy = Math.round(dx * 0.7)
      const up = hexToRgb(o.upColor)
      const down = hexToRgb(o.downColor)
      const wick = Math.max(1, Math.floor(hr))

      type Box = { x0: number; x1: number; top: number; bot: number; hi: number; lo: number; rgb: RGB; last: boolean }
      const boxes: Box[] = []
      for (let i = from; i < to; i++) {
        const bar = data.bars[i]
        const c = bar.originalData
        if (c.close === undefined) continue
        const yo = toY(c.open)
        const yc = toY(c.close)
        const yh = toY(c.high)
        const yl = toY(c.low)
        if (yo === null || yc === null || yh === null || yl === null) continue
        const cx = Math.round(bar.x * hr)
        const x0 = cx - Math.floor(w / 2)
        const top = Math.round(Math.min(yo, yc) * vr)
        const bot = Math.max(top + Math.max(1, Math.round(vr)), Math.round(Math.max(yo, yc) * vr))
        boxes.push({ x0, x1: x0 + w, top, bot, hi: Math.round(yh * vr), lo: Math.round(yl * vr), rgb: c.close >= c.open ? up : down, last: i === to - 1 })
      }

      // 1) receding faces first, so every candle's front face covers its left neighbour's side
      if (dx > 0) {
        for (const b of boxes) {
          ctx.fillStyle = shade(b.rgb, -0.5, 0.9) // side
          ctx.beginPath()
          ctx.moveTo(b.x1, b.top)
          ctx.lineTo(b.x1 + dx, b.top - dy)
          ctx.lineTo(b.x1 + dx, b.bot - dy)
          ctx.lineTo(b.x1, b.bot)
          ctx.closePath()
          ctx.fill()
          ctx.fillStyle = shade(b.rgb, 0.28, 0.95) // top
          ctx.beginPath()
          ctx.moveTo(b.x0, b.top)
          ctx.lineTo(b.x0 + dx, b.top - dy)
          ctx.lineTo(b.x1 + dx, b.top - dy)
          ctx.lineTo(b.x1, b.top)
          ctx.closePath()
          ctx.fill()
        }
      }

      // 2) wicks
      for (const b of boxes) {
        ctx.fillStyle = shade(b.rgb, 0.05, 0.85)
        const cx = b.x0 + Math.floor((b.x1 - b.x0) / 2) - Math.floor(wick / 2) + (dx > 0 ? Math.round(dx / 2) : 0)
        ctx.fillRect(cx, b.hi - (dx > 0 ? Math.round(dy / 2) : 0), wick, Math.max(1, b.lo - b.hi))
      }

      // 3) front faces with a glassy left-to-right sheen
      for (const b of boxes) {
        const width = b.x1 - b.x0
        if (width >= 3) {
          const g = ctx.createLinearGradient(b.x0, 0, b.x1, 0)
          g.addColorStop(0, shade(b.rgb, 0.32, 0.95))
          g.addColorStop(0.45, shade(b.rgb, 0, 0.92))
          g.addColorStop(1, shade(b.rgb, -0.28, 0.95))
          ctx.fillStyle = g
        } else {
          ctx.fillStyle = shade(b.rgb, 0, 1)
        }
        if (b.last && dx > 0) {
          ctx.shadowColor = shade(b.rgb, 0, 0.55)
          ctx.shadowBlur = 10 * hr
        }
        ctx.fillRect(b.x0, b.top, width, b.bot - b.top)
        ctx.shadowBlur = 0
        if (dx > 0 && b.bot - b.top > 2) {
          ctx.fillStyle = 'rgba(255,255,255,0.18)' // thin highlight on the top edge
          ctx.fillRect(b.x0, b.top, width, Math.max(1, Math.round(vr)))
        }
      }
    })
  }
}

export class Candles3DSeries implements ICustomSeriesPaneView<Time, Candle3DData, Candle3DOptions> {
  private r = new Candles3DRenderer()

  renderer(): ICustomSeriesPaneRenderer {
    return this.r
  }
  update(data: PaneRendererCustomData<Time, Candle3DData>, options: Candle3DOptions): void {
    this.r.update(data, options)
  }
  priceValueBuilder(row: Candle3DData): CustomSeriesPricePlotValues {
    return [row.high, row.low, row.close]
  }
  isWhitespace(row: Candle3DData | CustomSeriesWhitespaceData<Time>): row is CustomSeriesWhitespaceData<Time> {
    return (row as Partial<Candle3DData>).close === undefined
  }
  defaultOptions(): Candle3DOptions {
    return { ...customSeriesDefaultOptions, upColor: '#10b981', downColor: '#ef4444', depth: true }
  }
}
