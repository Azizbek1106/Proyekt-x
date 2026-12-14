import { useQueryClient } from '@tanstack/react-query'
import { Send } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { post } from '@/lib/api'
import { errorText, useSymbols } from '@/lib/hooks'
import { useLive, useToasts } from '@/lib/store'
import type { Side } from '@/lib/types'
import { Button, Field, Segmented } from '@/ui/controls'

/** "You vs Robot": the user's own call, scored later against the market and the robot's view. */
export function ForecastForm({ symbol: fixed, tf = '15m', atr }: { symbol?: string; tf?: string; atr?: number | null }) {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const { data: symbols } = useSymbols()
  const [symbol, setSymbol] = useState(fixed ?? '')
  const [dir, setDir] = useState<Side>('buy')
  const [target, setTarget] = useState('')
  const [stop, setStop] = useState('')
  const [horizon, setHorizon] = useState(24)
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const tick = useLive((s) => s.tickers[symbol])
  const digits = symbols?.find((s) => s.symbol === symbol)?.digits ?? 5

  useEffect(() => {
    if (fixed) setSymbol(fixed)
    else if (!symbol && symbols?.length) setSymbol(symbols[0].symbol)
  }, [fixed, symbols, symbol])

  useEffect(() => {
    // sensible defaults from volatility: 2 ATR target, 1 ATR stop
    if (!tick) return
    const p = Number(tick.mid)
    const unit = atr ?? p * 0.002 // no analysis at hand → ~0.2% of price as a neutral default
    const d = dir === 'buy' ? 1 : -1
    setTarget((p + d * 2 * unit).toFixed(digits))
    setStop((p - d * unit).toFixed(digits))
  }, [dir, atr, symbol, digits, Boolean(tick)])

  const submit = async () => {
    setBusy(true)
    try {
      await post('/forecasts', { symbol, timeframe: tf, direction: dir, target, stop, horizon_candles: horizon, note: note || null })
      useToasts.getState().push({ level: 'success', title: t('app.saved') })
      setNote('')
      void qc.invalidateQueries({ queryKey: ['forecasts'] })
    } catch (e) {
      useToasts.getState().push({ level: 'error', title: errorText(e) })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-3">
      {!fixed && (
        <Field label={t('history.symbol')}>
          <select className="field" value={symbol} onChange={(e) => setSymbol(e.target.value)}>
            {symbols?.map((s) => (
              <option key={s.symbol}>{s.symbol}</option>
            ))}
          </select>
        </Field>
      )}
      <Segmented<Side>
        value={dir}
        onChange={setDir}
        className="w-full"
        options={[
          { value: 'buy', label: t('order.buy'), tone: 'bull' },
          { value: 'sell', label: t('order.sell'), tone: 'bear' },
        ]}
      />
      <div className="grid grid-cols-2 gap-2.5">
        <Field label={t('lab.target')}>
          <input className="field tabular" inputMode="decimal" value={target} onChange={(e) => setTarget(e.target.value)} />
        </Field>
        <Field label={t('lab.stop')}>
          <input className="field tabular" inputMode="decimal" value={stop} onChange={(e) => setStop(e.target.value)} />
        </Field>
      </div>
      <Field label={t('lab.horizon')}>
        <input className="field tabular" type="number" min={2} max={500} value={horizon} onChange={(e) => setHorizon(Number(e.target.value))} />
      </Field>
      <Field label={t('lab.note')}>
        <textarea className="field min-h-16" maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} />
      </Field>
      <Button variant="primary" className="w-full" loading={busy} disabled={!symbol || !target || !stop} onClick={submit} icon={<Send className="size-4" />}>
        {t('lab.submit')}
      </Button>
    </div>
  )
}
