import { describe, expect, it } from 'vitest'
import { parseCommand } from '@/features/voice/command'

const SYMBOLS = ['EURUSD', 'GBPUSD', 'USDJPY', 'XAUUSD', 'BTCUSDT', 'ETHUSDT']

describe('parseCommand', () => {
  it.each([
    ['EURUSD', '/chart/EURUSD'],
    ['eur/usd grafigi', '/chart/EURUSD'],
    ['Yevro dollar grafigini och', '/chart/EURUSD'],
    ['Oltin grafigi', '/chart/XAUUSD'],
    ['Bitkoinni tahlil qil', '/chart/BTCUSDT'],
    ['Покажи график золота', '/chart/XAUUSD'],
    ['график иены', '/chart/USDJPY'],
    ['open the ethereum chart', '/chart/ETHUSDT'],
    ['Savdolar tarixi', '/history'],
    ['История сделок', '/history'],
    ['oltin savdolari tarixi', '/history'],
    ['Sozlamalarni och', '/settings'],
    ['настройки', '/settings'],
    ['AI tahlili', '/ai'],
    ['анализ ИИ', '/ai'],
    ['chart', '/chart'],
  ])('%s → %s', (text, path) => {
    expect(parseCommand(text, SYMBOLS)?.path).toBe(path)
  })

  it.each(['', '   ', 'salom', "bugun ob-havo qanday", 'hello there'])('does not guess: "%s"', (text) => {
    expect(parseCommand(text, SYMBOLS)).toBeNull()
  })

  it('never opens a market the server does not offer', () => {
    expect(parseCommand('solana', SYMBOLS)).toBeNull()
    expect(parseCommand('solana grafigi', SYMBOLS)).toEqual({ path: '/chart' })
  })

  it.each(['EURUSD sotib ol', 'buy bitcoin now', "AI'ga savdo ruxsatini ber"])('only ever opens a page: "%s"', (text) => {
    expect(parseCommand(text, SYMBOLS)?.path).toMatch(/^\/(chart(\/[A-Z]+)?|ai)$/)
  })
})
