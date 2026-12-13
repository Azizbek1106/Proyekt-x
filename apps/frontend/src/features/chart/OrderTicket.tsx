import { AnimatePresence, motion } from 'framer-motion'
import { AlertTriangle, Check, ShieldCheck, ShieldX, Wand2, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { post } from '@/lib/api'
import { cn, fmtMoney, fmtNum, fmtPrice, num } from '@/lib/format'
import { errorText, useIsTrader } from '@/lib/hooks'
import { useLive, useToasts } from '@/lib/store'
import type { Decision, Side, Signal, Ticker } from '@/lib/types'
import { Button, Field, Segmented, Slider } from '@/ui/controls'
import { Sheet } from '@/ui/Sheet'

export function Checks({ d }: { d: Decision }) {
  const { t } = useTranslation()
  return (
    <ul className="space-y-1.5">
      {d.checks.map((c, i) => (
        <motion.li
          key={c.code + i}
          initial={{ opacity: 0, x: -6 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: i * 0.03 }}
          className="flex items-start gap-2 text-sm"
        >
          {c.ok ? <Check className="text-bull mt-0.5 size-4 shrink-0" /> : <X className="text-bear mt-0.5 size-4 shrink-0" />}
          <span className={cn('flex-1', !c.ok && 'text-bear font-medium')}>
            {t(`checks.${c.code}`, { defaultValue: c.code.replace(/_/g, ' ') })}
            {Object.keys(c.params).length > 0 && (
              <span className="text-muted tabular ml-1 text-xs">
                ({Object.entries(c.params).map(([k, v]) => `${k}: ${v}`).join(', ')})
              </span>
            )}
          </span>
        </motion.li>
      ))}
    </ul>
  )
}

export function OrderTicket({
  symbol,
  digits,
  ticker,
  atr,
  prefill,
  preset,
}: {
  symbol: string
  digits: number
  ticker: Ticker | undefined
  atr: number | null
  prefill: Signal | null
  /** side chosen with the quick Buy/Sell buttons (n changes on every press) */
  preset?: { side: Side; n: number } | null
}) {
  const { t } = useTranslation()
  const bot = useLive((s) => s.bot)
  const account = useLive((s) => s.account)
  const isTrader = useIsTrader()
  const [side, setSide] = useState<Side>('buy')
  const [sl, setSl] = useState('')
  const [tp, setTp] = useState('')
  const [risk, setRisk] = useState(bot?.config.risk_per_trade_pct ?? 1)
  const [decision, setDecision] = useState<Decision | null>(null)
  const [busy, setBusy] = useState(false)
  const [confirmOpen, setConfirmOpen] = useState(false)
  const price = ticker ? num(side === 'buy' ? ticker.ask : ticker.bid) : NaN

  useEffect(() => {
    if (!prefill) return
    setSide(prefill.side)
    setSl(prefill.sl.toFixed(digits))
    setTp(prefill.tp.toFixed(digits))
    setDecision(null)
  }, [prefill, digits])

  useEffect(() => {
    if (!preset) return
    setSide(preset.side)
    setSl('')
    setTp('')
  }, [preset])

  useEffect(() => setDecision(null), [side, sl, tp, risk, symbol])

  const suggest = () => {
    if (!atr || !Number.isFinite(price)) return
    const dir = side === 'buy' ? 1 : -1
    setSl((price - dir * 1.5 * atr).toFixed(digits))
    setTp((price + dir * 3 * atr).toFixed(digits))
  }

  const body = () => ({ symbol, side, sl: sl.trim(), tp: tp.trim() || null, risk_pct: risk })

  const preview = async () => {
    if (!sl.trim()) {
      useToasts.getState().push({ level: 'warning', title: t('order.slRequired') })
      return
    }
    setBusy(true)
    try {
      setDecision(await post<Decision>('/bot/preview', body()))
    } catch (e) {
      useToasts.getState().push({ level: 'error', title: errorText(e) })
    } finally {
      setBusy(false)
    }
  }

  const place = async () => {
    setBusy(true)
    try {
      await post('/bot/order', { ...body(), confirm: true })
      useToasts.getState().push({ level: 'success', title: t('order.placed') })
      setConfirmOpen(false)
      setDecision(null)
    } catch (e) {
      useToasts.getState().push({ level: 'error', title: errorText(e) })
    } finally {
      setBusy(false)
    }
  }

  const cur = account?.currency ?? 'USD'
  const slDist = Number.isFinite(price) && sl ? Math.abs(price - num(sl)) : NaN
  const tpDist = Number.isFinite(price) && tp ? Math.abs(num(tp) - price) : NaN
  const rr = slDist > 0 && Number.isFinite(tpDist) ? tpDist / slDist : NaN

  return (
    <div className="space-y-3.5">
      {bot && !bot.demo && (
        <div className="bg-bear/10 text-bear flex items-center gap-2 rounded-2xl px-3 py-2 text-xs font-semibold">
          <AlertTriangle className="size-4" /> {t('order.realWarning')}
        </div>
      )}
      <Segmented<Side>
        value={side}
        onChange={setSide}
        className="w-full"
        options={[
          { value: 'buy', label: `${t('order.buy')} ${ticker ? fmtPrice(ticker.ask, digits) : ''}`, tone: 'bull' },
          { value: 'sell', label: `${t('order.sell')} ${ticker ? fmtPrice(ticker.bid, digits) : ''}`, tone: 'bear' },
        ]}
      />
      <div className="grid grid-cols-2 gap-2.5">
        <Field label={`${t('order.sl')} *`}>
          <input className="field tabular" inputMode="decimal" value={sl} onChange={(e) => setSl(e.target.value)} placeholder={Number.isFinite(price) ? price.toFixed(digits) : ''} />
        </Field>
        <Field label={t('order.tp')}>
          <input className="field tabular" inputMode="decimal" value={tp} onChange={(e) => setTp(e.target.value)} />
        </Field>
      </div>
      <div className="text-muted flex items-center justify-between text-xs">
        <button onClick={suggest} disabled={!atr} className="flex items-center gap-1 font-semibold hover:text-[var(--fg)] disabled:opacity-40">
          <Wand2 className="size-3.5" /> {t('order.fromAtr')}
        </button>
        <span className="tabular">R:R {Number.isFinite(rr) ? fmtNum(rr, 2) : '—'}</span>
      </div>
      <Slider label={t('order.risk')} value={risk} min={0.1} max={2} step={0.1} onChange={setRisk} format={(v) => `${v.toFixed(1)}%`} />
      <AnimatePresence>
        {decision && (
          <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }} className="overflow-hidden">
            <div className={cn('rounded-2xl p-3 ring-1', decision.approved ? 'bg-bull/8 ring-bull/30' : 'bg-bear/8 ring-bear/30')}>
              <div className={cn('mb-2 flex items-center gap-2 text-sm font-bold', decision.approved ? 'text-bull' : 'text-bear')}>
                {decision.approved ? <ShieldCheck className="size-4" /> : <ShieldX className="size-4" />}
                {decision.approved ? t('order.approved') : t('order.rejected')}
              </div>
              {decision.approved && (
                <div className="tabular mb-2 grid grid-cols-3 gap-2 text-xs">
                  <div>
                    <div className="text-muted">{t('order.volume')}</div>
                    <div className="font-semibold">{decision.volume}</div>
                  </div>
                  <div>
                    <div className="text-muted">{t('order.riskAmount')}</div>
                    <div className="font-semibold">
                      {fmtMoney(decision.risk_amount, cur)} ({fmtNum(decision.risk_pct, 2)}%)
                    </div>
                  </div>
                  <div>
                    <div className="text-muted">{t('order.margin')}</div>
                    <div className="font-semibold">{fmtMoney(decision.margin, cur)}</div>
                  </div>
                </div>
              )}
              <Checks d={decision} />
            </div>
          </motion.div>
        )}
      </AnimatePresence>
      {!decision?.approved ? (
        <Button variant="primary" size="lg" className="w-full" loading={busy} disabled={!isTrader || !sl} onClick={preview} icon={<ShieldCheck className="size-4" />}>
          {t('order.preview')}
        </Button>
      ) : (
        <Button variant={side === 'buy' ? 'bull' : 'bear'} size="lg" className="w-full" disabled={!isTrader} onClick={() => setConfirmOpen(true)}>
          {t('order.place')} · {t(`order.${side}`)} {decision.volume}
        </Button>
      )}

      <Sheet
        open={confirmOpen}
        onClose={() => setConfirmOpen(false)}
        title={t('order.confirmTitle')}
        footer={
          <div className="flex gap-2">
            <Button className="flex-1" onClick={() => setConfirmOpen(false)}>
              {t('app.cancel')}
            </Button>
            <Button className="flex-1" variant={side === 'buy' ? 'bull' : 'bear'} loading={busy} onClick={place}>
              {t('app.confirm')}
            </Button>
          </div>
        }
      >
        {decision && (
          <div className="space-y-3 text-sm">
            <p className="text-muted">{t('order.confirmText')}</p>
            <div className="tabular grid grid-cols-2 gap-2 rounded-2xl bg-[color-mix(in_oklab,var(--fg)_5%,transparent)] p-3">
              <span className="text-muted">{symbol}</span>
              <span className={cn('text-right font-bold', side === 'buy' ? 'text-bull' : 'text-bear')}>
                {t(`order.${side}`)} {decision.volume}
              </span>
              <span className="text-muted">SL / TP</span>
              <span className="text-right">
                {sl} / {tp || '—'}
              </span>
              <span className="text-muted">{t('order.riskAmount')}</span>
              <span className="text-right font-semibold">
                {fmtMoney(decision.risk_amount, cur)} ({fmtNum(decision.risk_pct, 2)}%)
              </span>
              <span className="text-muted">R:R</span>
              <span className="text-right">{decision.rr}</span>
            </div>
            {bot && !bot.demo && <p className="text-bear text-xs font-semibold">{t('order.realWarning')}</p>}
          </div>
        )}
      </Sheet>
    </div>
  )
}
