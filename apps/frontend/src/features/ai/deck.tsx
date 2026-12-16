/* Flight deck widgets: autonomy slider, state + agent pipeline, safe mode, emergency stop, audit log,
 * strategy card and a live chart. Semantic colours only: green = fine, amber = needs attention,
 * red = danger; grey = idle. */
import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, ArrowRight, BrainCircuit, ChevronRight, Hand, Power, ScrollText, ShieldCheck, Zap } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { TFunction } from 'i18next'
import { useTranslation } from 'react-i18next'
import { get, post, qs } from '@/lib/api'
import { cn, fmtPrice, fmtTime } from '@/lib/format'
import { errorText, useDigits, useIsTrader, useLangText } from '@/lib/hooks'
import { useLive, usePrefs, useToasts } from '@/lib/store'
import type { Analysis, AuditEntry, BotMode, Candle, Deck, DeckAgent, DeckStateName, TraderReport } from '@/lib/types'
import { live as liveWs } from '@/lib/ws'
import { Card, CardHeader } from '@/ui/Card'
import { Badge, Button, Skeleton } from '@/ui/controls'
import { HoldButton } from '@/ui/HoldButton'
import { Sheet } from '@/ui/Sheet'
import { TradingChart } from '@/features/chart/TradingChart'

/* ——— data ——— */

/** The deck arrives over the socket every cycle; the first paint comes from the API. */
export function useDeck(): Deck | null {
  const live = useLive((s) => s.deck)
  const q = useQuery({ queryKey: ['deck'], queryFn: () => get<Deck>('/bot/deck'), staleTime: 5_000, refetchInterval: live ? false : 10_000 })
  return live ?? q.data ?? null
}

type Tone = 'ok' | 'warn' | 'bad' | 'idle'
const TONE_TEXT: Record<Tone, string> = { ok: 'text-bull', warn: 'text-amber-400', bad: 'text-bear', idle: 'text-muted' }
const TONE_DOT: Record<Tone, string> = { ok: 'bg-bull', warn: 'bg-amber-400', bad: 'bg-bear', idle: 'bg-slate-500' }
const TONE_RING: Record<Tone, string> = { ok: 'ring-bull/35', warn: 'ring-amber-400/40', bad: 'ring-bear/45', idle: 'ring-[var(--hairline)]' }

export function stateTone(s: DeckStateName): Tone {
  if (s === 'safe_mode' || s === 'halted') return 'bad'
  if (s === 'awaiting_approval' || s === 'risk_review' || s === 'proposing') return 'warn'
  if (s === 'scanning' || s === 'monitoring' || s === 'executing') return 'ok'
  return 'idle'
}
function agentTone(a: DeckAgent): Tone {
  if (a.status === 'blocked' || a.status === 'error') return 'bad'
  if (a.status === 'warn' || a.status === 'working') return 'warn'
  if (a.status === 'ok') return 'ok'
  return 'idle'
}

/* ——— autonomy slider ——— */

const LEVELS: { mode: BotMode; tone: Tone }[] = [
  { mode: 'off', tone: 'idle' },
  { mode: 'signals', tone: 'warn' },
  { mode: 'auto', tone: 'ok' },
]
const THUMB: Record<Tone, string> = {
  idle: 'bg-slate-400',
  warn: 'bg-amber-400 shadow-[0_0_18px_rgba(251,191,36,0.55)]',
  ok: 'bg-bull shadow-[0_0_18px_rgba(16,185,129,0.6)]',
  bad: 'bg-bear',
}
const FILL: Record<Tone, string> = { idle: 'bg-slate-500/40', warn: 'bg-amber-400/70', ok: 'bg-bull/80', bad: 'bg-bear' }

/** Live autonomy: 0 analysis only · 1 asks first · 2 trades itself (2 needs the consent sheet). */
export function AutonomySlider({ mode, disabled, onChange }: { mode: BotMode; disabled?: boolean; onChange: (m: BotMode) => void }) {
  const { t } = useTranslation()
  const level = Math.max(0, LEVELS.findIndex((l) => l.mode === mode))
  const [drag, setDrag] = useState<number | null>(null)
  const shown = drag ?? level
  const tone = LEVELS[shown].tone
  const pct = (shown / 2) * 100
  return (
    <div className={cn(disabled && 'opacity-60')}>
      <div className="mb-2 flex items-baseline justify-between">
        <span className="text-muted text-xs font-medium">{t('deck.autonomy')}</span>
        <span className={cn('text-sm font-bold', TONE_TEXT[tone])}>{t(`deck.level.${shown}`)}</span>
      </div>
      <div className="relative h-11">
        <div className="absolute inset-x-[14px] top-1/2 h-2 -translate-y-1/2 rounded-full bg-[color-mix(in_oklab,var(--fg)_9%,transparent)]">
          <div className={cn('h-full rounded-full transition-[width] duration-300', FILL[tone])} style={{ width: `${pct}%` }} />
        </div>
        {[0, 1, 2].map((i) => (
          <span
            key={i}
            className={cn('absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full', i <= shown ? FILL[tone] : 'bg-[color-mix(in_oklab,var(--fg)_18%,transparent)]')}
            style={{ left: `calc(14px + ${(i / 2) * 100}% - ${(i / 2) * 28}px)` }}
          />
        ))}
        <span
          className={cn('pointer-events-none absolute top-1/2 size-7 -translate-x-1/2 -translate-y-1/2 rounded-full ring-4 ring-[var(--surface)] transition-[left] duration-300', THUMB[tone])}
          style={{ left: `calc(14px + ${pct}% - ${(shown / 2) * 28}px)` }}
        />
        <input
          type="range"
          min={0}
          max={2}
          step={1}
          value={shown}
          disabled={disabled}
          aria-label={t('deck.autonomy')}
          aria-valuetext={t(`deck.level.${shown}`)}
          onChange={(e) => setDrag(Number(e.target.value))}
          onPointerUp={(e) => {
            const v = Number((e.target as HTMLInputElement).value)
            setDrag(null)
            if (v !== level) onChange(LEVELS[v].mode)
          }}
          onKeyUp={(e) => {
            const v = Number((e.target as HTMLInputElement).value)
            setDrag(null)
            if (v !== level) onChange(LEVELS[v].mode)
          }}
          className="absolute inset-0 h-full w-full cursor-pointer opacity-0 disabled:cursor-not-allowed"
        />
      </div>
      <div className="text-muted mt-1 grid grid-cols-3 text-[11px] font-medium">
        <span>{t('deck.level.0')}</span>
        <span className="text-center">{t('deck.level.1')}</span>
        <span className="text-right">{t('deck.level.2')}</span>
      </div>
      <p className="text-muted mt-2 text-xs leading-snug">{t(`mode.${LEVELS[shown].mode}Hint`)}</p>
    </div>
  )
}

/* ——— state + agent pipeline ——— */

const AGENT_ICON: Record<string, LucideIcon> = { analysis: BrainCircuit, risk: ShieldCheck, execution: Zap }

function agentLine(t: TFunction, a: DeckAgent): string {
  const p: Record<string, unknown> = { ...a.params }
  if (typeof p.side === 'string') p.side = t(`ai.stance.${p.side}`)
  if (typeof p.check === 'string') p.check = t(`checks.${p.check}`, { defaultValue: String(p.check).replace(/_/g, ' ') })
  return t(`deck.agent.${a.code}`, { ...p, defaultValue: a.code.replace(/_/g, ' ') })
}

export function DeckStatus({ deck }: { deck: Deck | null }) {
  const { t } = useTranslation()
  if (!deck) return <Skeleton className="h-28" />
  const tone = stateTone(deck.state)
  return (
    <div>
      <div className="flex items-center gap-2">
        <span className="relative flex size-2.5">
          {tone !== 'idle' && <span className={cn('absolute inline-flex size-full animate-ping rounded-full opacity-40 [animation-duration:2s]', TONE_DOT[tone])} />}
          <span className={cn('relative inline-flex size-2.5 rounded-full', TONE_DOT[tone])} />
        </span>
        <span className="text-muted text-xs">{t('deck.stateLabel')}</span>
        <span className={cn('text-sm font-bold', TONE_TEXT[tone])}>{t(`deck.state.${deck.state}`)}</span>
        <span className="text-muted tabular ml-auto text-[11px]">{fmtTime(deck.since)}</span>
      </div>
      <div className="mt-3 grid grid-cols-[1fr_auto_1fr_auto_1fr] items-stretch gap-1">
        {deck.agents.map((a, i) => {
          const Icon = AGENT_ICON[a.id] ?? BrainCircuit
          const at = agentTone(a)
          return (
            <div key={a.id} className="contents">
              {i > 0 && <ChevronRight className="text-muted my-auto size-3.5" />}
              <div className={cn('bg-sunken min-w-0 rounded-xl p-2 ring-1', TONE_RING[at])}>
                <div className="flex items-center gap-1.5">
                  <Icon className={cn('size-3.5 shrink-0', TONE_TEXT[at])} />
                  <span className="truncate text-[11px] font-bold">{t(`deck.agentName.${a.id}`)}</span>
                </div>
                <div className="text-muted mt-1 line-clamp-2 text-[10px] leading-tight">{agentLine(t, a)}</div>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

/* ——— safe mode ——— */

export function SafeModeBanner({ deck }: { deck: Deck | null }) {
  const { t } = useTranslation()
  const isTrader = useIsTrader()
  const [busy, setBusy] = useState(false)
  if (!deck?.safe_mode) return null
  const sm = deck.safe_mode
  const resume = async () => {
    setBusy(true)
    try {
      useLive.getState().apply('deck', await post<Deck>('/bot/safe-mode/resume'))
    } catch (e) {
      useToasts.getState().push({ level: 'error', title: errorText(e) })
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="rounded-2xl bg-amber-400/10 p-3 ring-1 ring-amber-400/40">
      <div className="flex items-center gap-2 text-sm font-bold text-amber-400">
        <AlertTriangle className="size-4" /> {t('deck.safe.title')}
      </div>
      <p className="mt-1 text-[13px] font-medium">{t(`deck.safe.reason.${sm.reason}`, { defaultValue: sm.reason })}</p>
      <p className="text-muted mt-1 text-xs">{t('deck.safe.body')}</p>
      {sm.auto_recover ? (
        <p className="text-muted mt-1 text-xs">{t('deck.safe.auto')}</p>
      ) : (
        <Button size="sm" variant="primary" className="mt-2" loading={busy} disabled={!isTrader} onClick={resume}>
          {t('deck.safe.resume')}
        </Button>
      )}
    </div>
  )
}

/* ——— emergency stop ——— */

export function EmergencyStop() {
  const { t } = useTranslation()
  const isTrader = useIsTrader()
  const bot = useLive((s) => s.bot)
  const [busy, setBusy] = useState(false)
  const run = async (path: string, body?: unknown) => {
    setBusy(true)
    try {
      const r = await post<{ status?: unknown }>(path, body)
      if (r && typeof r === 'object' && 'status' in r && r.status && typeof r.status === 'object') useLive.getState().apply('bot', r.status)
    } catch (e) {
      useToasts.getState().push({ level: 'error', title: errorText(e) })
    } finally {
      setBusy(false)
    }
  }
  if (bot?.kill_switch)
    return (
      <div className="bg-bear/10 ring-bear/40 rounded-2xl p-3 ring-1">
        <div className="text-bear flex items-center gap-2 text-sm font-bold">
          <Power className="size-4" /> {t('deck.halted')}
        </div>
        <Button className="mt-2 w-full" loading={busy} disabled={!isTrader} onClick={() => run('/bot/rearm')}>
          {t('bot.rearm')}
        </Button>
      </div>
    )
  return (
    <HoldButton disabled={!isTrader || busy} onConfirm={() => run('/bot/kill', { reason: 'deck' })}>
      <Hand className="size-5" /> {t('deck.emergency')}
    </HoldButton>
  )
}

/* ——— audit log ——— */

const LEVEL_DOT: Record<AuditEntry['level'], string> = { info: 'bg-slate-500', success: 'bg-bull', warning: 'bg-amber-400', danger: 'bg-bear' }

function auditText(t: TFunction, e: AuditEntry): string {
  const p: Record<string, unknown> = { ...e.params }
  if (e.code === 'transition') return `${t(`deck.state.${p.frm}`)} → ${t(`deck.state.${p.to}`)}`
  if (e.code === 'autonomy') return t('deck.log.autonomy', { from: t(`deck.level.${p.frm}`), to: t(`deck.level.${p.to}`) })
  if (typeof p.side === 'string') p.side = t(`ai.stance.${p.side}`)
  if (typeof p.check === 'string') p.check = t(`checks.${p.check}`, { defaultValue: String(p.check).replace(/_/g, ' ') })
  if (typeof p.reason === 'string') p.reason = t(`deck.safe.reason.${p.reason}`, { defaultValue: p.reason })
  return t(`deck.log.${e.code}`, { ...p, defaultValue: e.code.replace(/[._]/g, ' ') })
}

export function AuditLog({ deck }: { deck: Deck | null }) {
  const { t } = useTranslation()
  const [all, setAll] = useState(false)
  const items = deck?.audit ?? []
  const shown = all ? items : items.slice(0, 8)
  return (
    <Card>
      <CardHeader icon={<ScrollText />} title={t('deck.auditTitle')} subtitle={t('deck.auditHint')} />
      {!deck ? (
        <Skeleton className="h-40" />
      ) : items.length === 0 ? (
        <p className="text-muted py-2 text-sm">{t('deck.auditEmpty')}</p>
      ) : (
        <>
          <ol className="space-y-2">
            {shown.map((e) => (
              <li key={e.seq} className="flex items-start gap-2.5">
                <span className={cn('mt-1.5 size-2 shrink-0 rounded-full', LEVEL_DOT[e.level])} />
                <span className="min-w-0 flex-1 text-[13px] leading-snug">{auditText(t, e)}</span>
                <span className="text-muted tabular shrink-0 text-[11px]">{fmtTime(e.ts)}</span>
              </li>
            ))}
          </ol>
          {items.length > 8 && (
            <button onClick={() => setAll((v) => !v)} className="text-muted mt-3 text-sm font-semibold hover:text-[var(--fg)]">
              {all ? t('ai.fewerAgents') : t('deck.auditAll', { n: items.length })}
            </button>
          )}
        </>
      )}
    </Card>
  )
}

/* ——— strategy card ——— */

export function StrategyCardButton({ a, plan, children }: { a: Analysis; plan: NonNullable<TraderReport['plan']>; children?: React.ReactNode }) {
  const { t } = useTranslation()
  const lang = useLangText()
  const digits = useDigits(a.symbol)
  const [open, setOpen] = useState(false)
  const sig = a.signals.find((s) => s.side === plan.side && s.strategy === plan.strategy) ?? null
  const council = a.council
  const agree = council ? council.votes.filter((v) => v.stance === plan.side).length : 0
  const invalid = a.report?.sections.find((s) => s.key === 'scenarios')?.lines[lang]?.[plan.side === 'buy' ? 0 : 1]
  return (
    <>
      <Button size="sm" variant="ghost" onClick={() => setOpen(true)}>
        {t('deck.strategyOpen')} <ArrowRight className="size-3.5" />
      </Button>
      <Sheet open={open} onClose={() => setOpen(false)} title={t('deck.strategyTitle')} footer={children}>
        <div className="space-y-4">
          <div className="flex items-center gap-2">
            <span className={cn('text-xl font-bold', plan.side === 'buy' ? 'text-bull' : 'text-bear')}>
              {a.symbol} · {t(`ai.stance.${plan.side}`)}
            </span>
            <Badge tone="accent">{plan.strategy.replace(/_/g, ' ')}</Badge>
          </div>
          <div className="grid grid-cols-4 gap-2 text-center">
            {[
              [t('analysis.entry'), fmtPrice(plan.entry, digits), ''],
              [t('analysis.sl'), fmtPrice(plan.sl, digits), 'text-bear'],
              [t('analysis.tp'), fmtPrice(plan.tp, digits), 'text-bull'],
              [t('analysis.rr'), `1:${plan.rr.toFixed(1)}`, ''],
            ].map(([k, v, c]) => (
              <div key={k} className="bg-sunken rounded-xl p-2">
                <div className="text-muted text-[10px]">{k}</div>
                <div className={cn('tabular truncate text-[13px] font-semibold', c)}>{v}</div>
              </div>
            ))}
          </div>
          <div className="grid grid-cols-2 gap-2 text-sm">
            <div className="bg-sunken rounded-xl p-2.5">
              <div className="text-muted text-[11px]">{t('analysis.confidence')}</div>
              <div className="font-semibold">{plan.confidence}%</div>
            </div>
            <div className="bg-sunken rounded-xl p-2.5">
              <div className="text-muted text-[11px]">{t('deck.agentsAgree')}</div>
              <div className="font-semibold">
                {agree} / {council?.votes.length ?? 15}
              </div>
            </div>
          </div>
          {sig?.explanation && sig.explanation[lang]?.length > 0 && (
            <div>
              <div className="mb-1.5 text-sm font-semibold">{t('deck.why')}</div>
              <ul className="space-y-1 text-[13px]">
                {sig.explanation[lang].map((x) => (
                  <li key={x} className="flex gap-2">
                    <span className="text-bull">•</span> {x}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {invalid && (
            <div className="rounded-xl bg-amber-400/10 p-2.5 text-[13px] ring-1 ring-amber-400/30">
              <span className="font-semibold text-amber-400">{t('deck.scenario')}: </span>
              {invalid}
            </div>
          )}
          <p className="text-muted text-[11px]">{t('ai.disclaimer')}</p>
        </div>
      </Sheet>
    </>
  )
}

/* ——— live chart ——— */

export function LiveChart({ symbol, analysis }: { symbol: string; analysis: Analysis | null | undefined }) {
  const { t } = useTranslation()
  const bot = useLive((s) => s.bot)
  const theme = usePrefs((s) => s.theme)
  const tf = bot?.timeframe ?? '15m'
  const digits = useDigits(symbol)
  useEffect(() => {
    if (symbol) liveWs.subscribe(symbol, tf)
  }, [symbol, tf])
  const q = useQuery({
    queryKey: ['candles', symbol, tf, 'deck'],
    queryFn: () => get<{ candles: Candle[] }>(`/market/candles${qs({ symbol, tf, limit: 160 })}`),
    enabled: Boolean(symbol),
    refetchInterval: 60_000,
  })
  const lastCandle = useLive((s) => s.lastCandle)
  const liveCandle = lastCandle && lastCandle.symbol === symbol && lastCandle.tf === tf ? lastCandle.candle : null
  const positions = useLive((s) => s.positions).filter((p) => p.symbol === symbol)
  const signal = analysis?.signals.find((s) => s.council_agrees) ?? null
  return (
    <Card className="!p-3">
      <div className="mb-2 flex items-center justify-between px-1">
        <span className="text-sm font-semibold">
          {t('deck.chart')} · {symbol}
        </span>
        <span className="text-muted text-[11px]">{tf}</span>
      </div>
      <div className="h-[240px] overflow-hidden rounded-xl">
        {q.data ? (
          <TradingChart
            candles={q.data.candles}
            digits={digits}
            analysis={analysis}
            positions={positions}
            signal={signal}
            layers={{ candles3d: false, ema: true, bb: false, volume: false, levels: true, zones: false, structure: false, signals: true, positions: true }}
            theme={theme}
            live={liveCandle}
            resetKey={`deck:${symbol}:${tf}`}
            legend={false}
          />
        ) : (
          <Skeleton className="h-full w-full" />
        )}
      </div>
    </Card>
  )
}
