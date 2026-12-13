import { describe, expect, it } from 'vitest'
import '@/i18n'
import i18n from '@/i18n'
import { digitsFromTick, fmtDuration, fmtMoney, fmtPrice, num, pnlClass } from '@/lib/format'

describe('format helpers', () => {
  it('parses decimals sent as strings', () => {
    expect(num('1.2345')).toBeCloseTo(1.2345)
    expect(Number.isNaN(num(null))).toBe(true)
  })

  it('prices keep the instrument precision', () => {
    expect(fmtPrice('1.1', 5)).toBe('1.10000')
    expect(fmtPrice(undefined)).toBe('—')
    expect(digitsFromTick('0.00001')).toBe(5)
    expect(digitsFromTick('1')).toBe(0)
  })

  it('money falls back gracefully for non-ISO currencies', async () => {
    await i18n.changeLanguage('en')
    expect(fmtMoney('12.5', 'USD')).toContain('12.50')
    expect(fmtMoney('12.5', 'USDT')).toMatch(/12\.50 USDT/)
    expect(fmtMoney('3', 'USD', { sign: true })).toContain('+')
  })

  it('pnl colour classes', () => {
    expect(pnlClass('1')).toBe('text-bull')
    expect(pnlClass(-1)).toBe('text-bear')
    expect(pnlClass(0)).toBe('text-muted')
  })

  it('durations are human readable', () => {
    expect(fmtDuration(45)).toBe('45m')
    expect(fmtDuration(125)).toBe('2h 5m')
    expect(fmtDuration(null)).toBe('—')
  })
})
