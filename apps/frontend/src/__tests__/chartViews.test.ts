import { describe, expect, it } from 'vitest'
import { PRESETS, presetOf } from '@/features/chart/views'
import { usePrefs } from '@/lib/store'

describe('chart views', () => {
  it('the default layers are the AI view', () => {
    expect(presetOf(usePrefs.getState().layers)).toBe('ai')
  })

  it('a preset keeps the candle style and every view shows your positions', () => {
    for (const [name, v] of Object.entries(PRESETS)) {
      expect(presetOf({ ...v, candles3d: false })).toBe(name)
      expect(presetOf({ ...v, candles3d: true })).toBe(name)
      expect(v.positions).toBe(true)
    }
  })

  it('a hand-picked mix is "custom"', () => {
    expect(presetOf({ ...PRESETS.clean, ema: true, candles3d: true })).toBeNull()
  })
})
