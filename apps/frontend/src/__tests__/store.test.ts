import { beforeEach, describe, expect, it } from 'vitest'
import { useLive, useStepUp } from '@/lib/store'

describe('live store', () => {
  beforeEach(() => useLive.getState().reset())

  it('keeps notifications newest-first and remembers the last one', () => {
    const { apply } = useLive.getState()
    apply('notifications', [{ id: 'a', level: 'info', code: 'x', params: {}, ts: 1 }])
    apply('notification', { id: 'b', level: 'trade', code: 'order_opened', params: {}, ts: 2 })
    const s = useLive.getState()
    expect(s.notifications.map((n) => n.id)).toEqual(['b', 'a'])
    expect(s.lastNotification?.id).toBe('b')
  })

  it('tracks previous mids for flash animations', () => {
    const { apply } = useLive.getState()
    apply('tickers', { EURUSD: { bid: '1', ask: '1', mid: '1.1', spread: '0', change_pct: 0, time: 1 } })
    apply('tickers', { EURUSD: { bid: '1', ask: '1', mid: '1.2', spread: '0', change_pct: 0, time: 2 } })
    expect(useLive.getState().prevMid.EURUSD).toBe('1.1')
  })

  it('bumps tradeVersion on trade events so history refetches', () => {
    const v = useLive.getState().tradeVersion
    useLive.getState().apply('trade', { position_id: 'p1' })
    expect(useLive.getState().tradeVersion).toBe(v + 1)
  })
})

describe('2FA step-up', () => {
  it('resolves the pending request when finished', async () => {
    const p = useStepUp.getState().request()
    expect(useStepUp.getState().open).toBe(true)
    useStepUp.getState().finish(true)
    await expect(p).resolves.toBe(true)
    expect(useStepUp.getState().open).toBe(false)
  })
})
