import type { ChartLayers } from '@/lib/store'

export const LAYER_KEYS: (keyof ChartLayers)[] = ['candles3d', 'ema', 'bb', 'volume', 'levels', 'zones', 'structure', 'signals', 'positions']

/** Three ready-made chart views instead of nine switches. The candle style (3D/flat) stays as the user set it. */
export type Preset = 'clean' | 'ai' | 'pro'
type View = Omit<ChartLayers, 'candles3d'>

export const PRESETS: Record<Preset, View> = {
  // candles and your own positions (their SL/TP lines stay visible in every view)
  clean: { ema: false, bb: false, volume: false, levels: false, zones: false, structure: false, signals: false, positions: true },
  // the default: AI signal, nearest support/resistance, EMA, a thin volume strip
  ai: { ema: true, bb: false, volume: true, levels: true, zones: false, structure: false, signals: true, positions: true },
  pro: { ema: true, bb: true, volume: true, levels: true, zones: true, structure: true, signals: true, positions: true },
}

/** Which preset the current layers match, or null when the user mixed their own. */
export function presetOf(l: ChartLayers): Preset | null {
  const keys = Object.keys(PRESETS.ai) as (keyof View)[]
  return (Object.keys(PRESETS) as Preset[]).find((p) => keys.every((k) => PRESETS[p][k] === l[k])) ?? null
}
