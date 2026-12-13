import { motion } from 'framer-motion'
import { ArrowDownRight, ArrowUpRight, X } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { post } from '@/lib/api'
import { cn, fmtNum, fmtPrice, num, pnlClass } from '@/lib/format'
import { errorText, useDigits, useIsTrader } from '@/lib/hooks'
import { useToasts } from '@/lib/store'
import type { Position } from '@/lib/types'
import { Badge, Button } from '@/ui/controls'

/** One open position with live P/L, R-multiple and a two-tap close. */
export function PositionRow({ p }: { p: Position }) {
  const { t } = useTranslation()
  const digits = useDigits(p.symbol)
  const isTrader = useIsTrader()
  const [confirm, setConfirm] = useState(false)
  const [busy, setBusy] = useState(false)
  const r = num(p.initial_risk) > 0 ? num(p.unrealized_pnl) / num(p.initial_risk) : 0
  const close = async () => {
    if (!confirm) {
      setConfirm(true)
      setTimeout(() => setConfirm(false), 3000)
      return
    }
    setBusy(true)
    try {
      await post(`/bot/positions/${encodeURIComponent(p.id)}/close`)
    } catch (e) {
      useToasts.getState().push({ level: 'error', title: errorText(e) })
    } finally {
      setBusy(false)
      setConfirm(false)
    }
  }
  return (
    <motion.li layout initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="flex items-center gap-3 py-2.5">
      <div className={cn('grid size-9 shrink-0 place-items-center rounded-xl', p.side === 'buy' ? 'bg-bull/15 text-bull' : 'bg-bear/15 text-bear')}>
        {p.side === 'buy' ? <ArrowUpRight className="size-4" /> : <ArrowDownRight className="size-4" />}
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-1.5 text-sm font-semibold">
          {p.symbol}
          <span className="text-muted tabular text-xs font-normal">{fmtNum(p.volume, p.volume.includes('.') ? Math.min(4, p.volume.split('.')[1].length) : 0)}</span>
          {p.origin === 'manual' && <Badge>{t('history.manual')}</Badge>}
          {p.breakeven_done && <Badge tone="info">BE</Badge>}
          {p.partial_done && <Badge tone="accent">50%</Badge>}
        </div>
        <div className="text-muted tabular truncate text-xs">
          {fmtPrice(p.entry_price, digits)} → {fmtPrice(p.current_price, digits)} · SL {fmtPrice(p.sl, digits)}
          {p.tp && ` · TP ${fmtPrice(p.tp, digits)}`}
        </div>
      </div>
      <div className="text-right">
        <div className={cn('tabular text-sm font-bold', pnlClass(p.unrealized_pnl))}>{fmtNum(p.unrealized_pnl, 2, { sign: true })}</div>
        <div className={cn('tabular text-xs', pnlClass(r))}>{fmtNum(r, 2, { sign: true })}R</div>
      </div>
      {isTrader && (
        <Button size="sm" variant={confirm ? 'danger' : 'ghost'} onClick={close} loading={busy} aria-label={t('app.close')} className={confirm ? '' : 'size-8 !px-0'}>
          {confirm ? t('app.confirm') : <X className="size-4" />}
        </Button>
      )}
    </motion.li>
  )
}
