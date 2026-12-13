import { describe, expect, it } from 'vitest'
import { bodyWidth, extrusion, hexToRgb, shade } from '@/features/chart/candles3d'
import { cumulate, dayStats } from '@/features/chart/Terminal'
import type { Candle } from '@/lib/types'

const c = (high: number, low: number, close: number, volume = 1): Candle => ({ time: 0, open: close, high, low, close, volume })

describe('dayStats', () => {
  it('returns null without data', () => {
    expect(dayStats(undefined, 1)).toBeNull()
    expect(dayStats([], 1)).toBeNull()
  })
  it('computes range, volume and the position of the price inside the range', () => {
    const s = dayStats([c(110, 100, 105, 2), c(120, 104, 115, 3)], 110)!
    expect(s.high).toBe(120)
    expect(s.low).toBe(100)
    expect(s.volume).toBe(5)
    expect(s.position).toBeCloseTo(50)
    expect(s.rangePct).toBeCloseTo(20)
  })
  it('stretches the range when the live price breaks out', () => {
    const s = dayStats([c(110, 100, 105)], 125)!
    expect(s.high).toBe(125)
    expect(s.position).toBe(100)
  })
})

describe('cumulate', () => {
  it('adds sizes outwards from the best price', () => {
    expect(cumulate([['1.1', '2'], ['1.0', '0.5']])).toEqual([
      { price: 1.1, size: 2, total: 2 },
      { price: 1.0, size: 0.5, total: 2.5 },
    ])
  })
})

describe('3D candle geometry', () => {
  it('matches the library body width and never exceeds the bar spacing', () => {
    expect(bodyWidth(3, 1)).toBe(3)
    for (const spacing of [1, 6, 12, 40]) {
      for (const pr of [1, 2, 3]) {
        const w = bodyWidth(spacing, pr)
        expect(w).toBeGreaterThanOrEqual(Math.floor(pr))
        expect(w).toBeLessThanOrEqual(Math.max(Math.floor(pr), Math.floor(spacing * pr)))
      }
    }
  })
  it('only extrudes bodies that are wide enough, and caps the depth', () => {
    expect(extrusion(4, 1, true)).toBe(0)
    expect(extrusion(10, 1, false)).toBe(0)
    expect(extrusion(10, 1, true)).toBe(4)
    expect(extrusion(100, 2, true)).toBe(14)
  })
  it('shades colours towards white or black', () => {
    expect(hexToRgb('#10b981')).toEqual([16, 185, 129])
    expect(hexToRgb('#fff')).toEqual([255, 255, 255])
    expect(shade([100, 100, 100], 0.5)).toBe('rgba(178,178,178,1)')
    expect(shade([100, 100, 100], -0.5, 0.5)).toBe('rgba(50,50,50,0.5)')
  })
})
