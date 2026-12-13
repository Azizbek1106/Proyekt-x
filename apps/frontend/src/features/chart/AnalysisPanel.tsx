import { motion } from 'framer-motion'
import { ArrowDownRight, ArrowUpRight, Compass, Layers, Lightbulb } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { cn, fmtNum, fmtPrice, fmtTime } from '@/lib/format'
import { useLangText } from '@/lib/hooks'
import type { Analysis, Signal } from '@/lib/types'
import { Badge, Button, Collapse, Empty } from '@/ui/controls'
import { Ring } from '@/ui/Ring'

const SCORE_MAX: Record<string, number> = { setup: 40, htf: 15, regime: 15, momentum: 10, volume: 10, levels: 10, candle: 5 }

export function SignalCard({ s, digits, onUse }: { s: Signal; digits: number; onUse?: (s: Signal) => void }) {
  const { t } = useTranslation()
  const lang = useLangText()
  const [open, setOpen] = useState(true)
  const buy = s.side === 'buy'
  return (
    <motion.div layout className="rounded-2xl bg-[color-mix(in_oklab,var(--fg)_4%,transparent)] p-3 ring-1 ring-[var(--hairline)]">
      <button className="flex w-full items-center gap-3 text-left" onClick={() => setOpen(!open)}>
        <Ring value={s.confidence} size={46} stroke={5} label={t('analysis.confidence')} />
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5">
            <Badge tone={buy ? 'bull' : 'bear'}>
              {buy ? <ArrowUpRight className="size-3" /> : <ArrowDownRight className="size-3" />}
              {t(`order.${s.side}`)}
            </Badge>
            <span className="truncate text-sm font-semibold">{s.strategy.replace(/_/g, ' ')}</span>
          </div>
          <div className="text-muted tabular mt-0.5 text-xs">
            {t('analysis.rr')} {fmtNum(s.rr, 2)} · {fmtTime(s.candle_time)}
          </div>
        </div>
      </button>
      <Collapse open={open}>
        <div className="tabular mt-3 grid grid-cols-3 gap-2 text-center text-xs">
          <div className="rounded-xl bg-[color-mix(in_oklab,var(--fg)_5%,transparent)] py-1.5">
            <div className="text-muted">{t('analysis.entry')}</div>
            <div className="font-semibold">{fmtPrice(s.entry, digits)}</div>
          </div>
          <div className="bg-bear/10 rounded-xl py-1.5">
            <div className="text-muted">SL</div>
            <div className="text-bear font-semibold">{fmtPrice(s.sl, digits)}</div>
          </div>
          <div className="bg-bull/10 rounded-xl py-1.5">
            <div className="text-muted">TP</div>
            <div className="text-bull font-semibold">{fmtPrice(s.tp, digits)}</div>
          </div>
        </div>
        {s.explanation && (
          <div className="mt-3">
            <div className="text-muted mb-1 flex items-center gap-1 text-[11px] font-semibold tracking-wide uppercase">
              <Lightbulb className="size-3" /> {t('analysis.why')}
            </div>
            <ul className="space-y-1 text-xs leading-relaxed">
              {s.explanation[lang].map((line, i) => (
                <li key={i} className="flex gap-1.5">
                  <span className="text-accent mt-0.5">•</span>
                  <span>{line}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
        {Object.keys(s.score_breakdown).length > 0 && (
          <div className="mt-3 space-y-1">
            <div className="text-muted text-[11px] font-semibold tracking-wide uppercase">{t('analysis.score')}</div>
            {Object.entries(s.score_breakdown).map(([k, v]) => {
              const max = SCORE_MAX[k] ?? 10
              const pct = Math.min(100, (Math.abs(v) / max) * 100)
              return (
                <div key={k} className="flex items-center gap-2 text-[11px]">
                  <span className="text-muted w-20 truncate">{t(`analysis.scoreKeys.${k}`, { defaultValue: k })}</span>
                  <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-[color-mix(in_oklab,var(--fg)_8%,transparent)]">
                    <div className={cn('h-full rounded-full', v < 0 ? 'bg-bear' : 'bg-accent')} style={{ width: `${pct}%` }} />
                  </div>
                  <span className={cn('tabular w-7 text-right font-semibold', v < 0 && 'text-bear')}>{v > 0 ? `+${v}` : v}</span>
                </div>
              )
            })}
          </div>
        )}
        {onUse && (
          <Button size="sm" variant="subtle" className="mt-3 w-full" onClick={() => onUse(s)}>
            {t('analysis.useSignal')}
          </Button>
        )}
      </Collapse>
    </motion.div>
  )
}

function Kv({ k, v, tone }: { k: string; v: string; tone?: string }) {
  return (
    <div className="flex items-center justify-between rounded-xl bg-[color-mix(in_oklab,var(--fg)_4%,transparent)] px-2.5 py-1.5 text-xs">
      <span className="text-muted">{k}</span>
      <span className={cn('tabular font-semibold', tone)}>{v}</span>
    </div>
  )
}

export function AnalysisPanel({ a, digits, onUse }: { a: Analysis | undefined; digits: number; onUse: (s: Signal) => void }) {
  const { t } = useTranslation()
  const lang = useLangText()
  if (!a) return <Empty icon={<Compass className="size-7" />} text={t('chart.noData')} />
  const ind = a.indicators
  const rsi = ind.rsi ?? null
  const biasTone = a.htf_bias === 'bullish' ? 'bull' : a.htf_bias === 'bearish' ? 'bear' : 'neutral'
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-1.5">
        <Badge tone="accent">{a.regime_label[lang]}</Badge>
        <Badge tone={biasTone as never}>HTF: {t(`analysis.${a.htf_bias}`, { defaultValue: a.htf_bias })}</Badge>
        {a.premium_discount && <Badge tone={a.premium_discount.zone === 'premium' ? 'bear' : 'bull'}>{t(`analysis.${a.premium_discount.zone}`)}</Badge>}
      </div>

      <div>
        <div className="text-muted mb-1.5 text-[11px] font-semibold tracking-wide uppercase">{t('analysis.summary')}</div>
        <ul className="space-y-1 text-sm">
          {a.summary[lang].map((l, i) => (
            <li key={i}>{l}</li>
          ))}
        </ul>
      </div>

      <div>
        <div className="text-muted mb-1.5 text-[11px] font-semibold tracking-wide uppercase">{t('analysis.signals')}</div>
        {a.signals.length === 0 ? (
          <p className="text-muted text-sm">{t('analysis.noSignals')}</p>
        ) : (
          <div className="space-y-2">
            {a.signals.slice(0, 3).map((s, i) => (
              <SignalCard key={`${s.strategy}${i}`} s={s} digits={digits} onUse={onUse} />
            ))}
          </div>
        )}
      </div>

      <div>
        <div className="text-muted mb-1.5 text-[11px] font-semibold tracking-wide uppercase">{t('analysis.indicators')}</div>
        <div className="grid grid-cols-2 gap-1.5">
          <Kv k="RSI 14" v={fmtNum(rsi, 1)} tone={rsi !== null ? (rsi > 70 ? 'text-bear' : rsi < 30 ? 'text-bull' : undefined) : undefined} />
          <Kv k="ADX 14" v={fmtNum(ind.adx, 1)} />
          <Kv k="MACD hist" v={fmtNum(ind.macd_hist, digits)} tone={(ind.macd_hist ?? 0) >= 0 ? 'text-bull' : 'text-bear'} />
          <Kv k="ATR 14" v={fmtNum(ind.atr, digits)} />
          <Kv k="Stoch %K" v={fmtNum(ind.stoch_k, 1)} />
          <Kv k="+DI / −DI" v={`${fmtNum(ind.plus_di, 0)} / ${fmtNum(ind.minus_di, 0)}`} />
          <Kv k="EMA 50" v={fmtPrice(ind.ema50, digits)} />
          <Kv k="EMA 200" v={fmtPrice(ind.ema200, digits)} />
        </div>
      </div>

      {(a.patterns.length > 0 || a.candle_patterns.length > 0) && (
        <div>
          <div className="text-muted mb-1.5 flex items-center gap-1 text-[11px] font-semibold tracking-wide uppercase">
            <Layers className="size-3" /> {t('analysis.patterns')}
          </div>
          <div className="flex flex-wrap gap-1.5">
            {a.patterns.map((p, i) => (
              <Badge key={`p${i}`} tone={p.direction === 'bullish' ? 'bull' : 'bear'}>
                {p.name.replace(/_/g, ' ')}
                {p.confirmed ? ' ✓' : ''}
              </Badge>
            ))}
            {a.candle_patterns.map((p, i) => (
              <Badge key={`c${i}`} tone={p.direction === 'bullish' ? 'bull' : p.direction === 'bearish' ? 'bear' : 'neutral'}>
                {p.name.replace(/_/g, ' ')}
              </Badge>
            ))}
          </div>
        </div>
      )}

      {a.structure_breaks.length > 0 && (
        <div>
          <div className="text-muted mb-1.5 text-[11px] font-semibold tracking-wide uppercase">{t('analysis.breaks')}</div>
          <ul className="space-y-1 text-xs">
            {a.structure_breaks
              .slice(-4)
              .reverse()
              .map((b, i) => (
                <li key={i} className="flex justify-between">
                  <span>
                    <b className={b.kind === 'choch' ? 'text-amber-400' : undefined}>{b.kind.toUpperCase()}</b> · {t(`analysis.${b.direction}`, { defaultValue: b.direction })}
                  </span>
                  <span className="tabular text-muted">
                    {fmtPrice(b.level, digits)} · {fmtTime(b.time)}
                  </span>
                </li>
              ))}
          </ul>
        </div>
      )}
    </div>
  )
}
