import { describe, expect, it } from 'vitest'
import { bollinger, ema } from '@/features/chart/indicators'

describe('display indicators', () => {
  it('ema is seeded with the SMA and warm-up values are null', () => {
    const v = [1, 2, 3, 4, 5, 6]
    const out = ema(v, 3)
    expect(out.slice(0, 2)).toEqual([null, null])
    expect(out[2]).toBeCloseTo(2) // SMA(1,2,3)
    expect(out[3]).toBeCloseTo(4 * 0.5 + 2 * 0.5)
  })

  it('bollinger uses population std (ddof=0) like TradingView', () => {
    const v = [2, 4, 4, 4, 5, 5, 7, 9]
    const { mid, upper, lower } = bollinger(v, 8, 2)
    expect(mid[7]).toBeCloseTo(5)
    expect(upper[7]).toBeCloseTo(5 + 2 * 2) // population std of this set is exactly 2
    expect(lower[7]).toBeCloseTo(1)
    expect(mid[6]).toBeNull()
  })
})
