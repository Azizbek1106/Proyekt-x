import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Activity, BrainCircuit, ChevronDown, Gauge, Power, Save, ShieldCheck, Sigma, SlidersHorizontal, Sparkles } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { AiOrb } from '@/features/ai/AiPage'
import { get, post, put } from '@/lib/api'
import { cn, fmtNum, fmtPct, timeAgo } from '@/lib/format'
import { errorText, useIsTrader, useLangText, useSymbols } from '@/lib/hooks'
import { useLive, useToasts } from '@/lib/store'
import type { BotConfig, BotMode, BotStatus, RiskInfo, StrategyInfo } from '@/lib/types'
import { Badge, Button, Collapse, Segmented, Skeleton, Slider, Stat, Toggle } from '@/ui/controls'
import { Card, CardHeader } from '@/ui/Card'
import { HoldButton } from '@/ui/HoldButton'
import { robotState, StatusDot } from '@/ui/Shell'

type Editable = Omit<BotConfig, 'mode'>

function useToastError() {
  return (e: unknown) => useToasts.getState().push({ level: 'error', title: errorText(e) })
}

function useRun() {
  const onErr = useToastError()
  const [busy, setBusy] = useState(false)
  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true)
    try {
      const st = await fn()
      if (st && typeof st === 'object' && 'status' in (st as object)) {
        const s = st as BotStatus & { status: BotStatus | string }
        useLive.getState().apply('bot', typeof s.status === 'object' ? s.status : s)
      }
    } catch (e) {
      onErr(e)
    } finally {
      setBusy(false)
    }
  }
  return { busy, run }
}

function ControlCard({ bot, cfg, setCfg }: { bot: BotStatus; cfg: Editable; setCfg: (c: Editable) => void }) {
  const { t } = useTranslation()
  const nav = useNavigate()
  const isTrader = useIsTrader()
  const { busy, run } = useRun()
  const engaged = Boolean(bot.kill_switch)
  const state = robotState(bot)

  return (
    <Card tone={engaged ? 'bear' : null} className="border-grad">
      <div className="flex items-center gap-4">
        <AiOrb size={64} live={bot.mode === 'auto' && bot.status === 'running'} idle={bot.mode === 'off'} />
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <StatusDot tone={state.tone} />
            <span className="truncate text-xl font-bold tracking-tight">{t(state.key)}</span>
          </div>
          <div className="text-muted mt-0.5 text-xs">
            {bot.broker} · {bot.demo ? t('app.demo') : t('app.real')}
            {bot.status === 'warming_up' && <span className="text-accent"> · {t('bot.warmup', { s: bot.warmup_left })}</span>}
          </div>
        </div>
      </div>
      <Segmented<BotMode>
        value={bot.mode}
        onChange={(mode) => run(() => post('/bot/mode', { mode }))}
        disabled={!isTrader || busy || engaged}
        className="mt-4 w-full"
        options={[
          { value: 'off', label: t('mode.off') },
          { value: 'signals', label: t('mode.signals'), tone: 'accent' },
          { value: 'auto', label: t('mode.auto'), tone: 'bull' },
        ]}
      />
      <p className="text-muted mt-2 text-xs">{t(`mode.${bot.mode}Hint`)}</p>
      {!bot.demo && <p className="text-bear mt-2 text-xs font-semibold">{t('bot.realLocked')}</p>}

      <div className="border-hairline mt-4 border-t pt-3">
        <Toggle
          checked={cfg.use_council ?? true}
          onChange={(v) => setCfg({ ...cfg, use_council: v })}
          label={
            <span className="flex items-center gap-1.5">
              <BrainCircuit className="text-accent size-4" /> {t('bot.council')}
            </span>
          }
          hint={
            <>
              {t('bot.councilHint')}{' '}
              <button onClick={() => nav('/ai')} className="text-accent font-semibold">
                {t('bot.councilSee')}
              </button>
            </>
          }
        />
      </div>
    </Card>
  )
}

function KillCard({ bot }: { bot: BotStatus }) {
  const { t } = useTranslation()
  const isTrader = useIsTrader()
  const { busy, run } = useRun()
  const engaged = Boolean(bot.kill_switch)
  return (
    <Card tone={engaged ? 'bear' : null}>
      <div className="mb-2 flex items-center gap-2 text-sm font-semibold">
        <Power className="text-bear size-4" /> {t('bot.kill')}
      </div>
      {engaged ? (
        <div className="space-y-3">
          <div className="bg-bear/10 rounded-2xl p-3 text-sm">
            <div className="text-bear font-semibold">{t('bot.killEngaged')}</div>
            {bot.kill_switch?.by && <div className="text-muted mt-0.5 text-xs">{t('bot.killBy', { by: bot.kill_switch.by, reason: bot.kill_switch.reason ?? '' })}</div>}
          </div>
          <Button variant="primary" className="w-full" loading={busy} disabled={!isTrader} onClick={() => run(() => post('/bot/rearm'))}>
            {t('bot.rearm')}
          </Button>
        </div>
      ) : (
        <>
          <p className="text-muted mb-3 text-xs">{t('bot.killDesc', { close: bot.config.close_on_kill ? t('bot.killCloses') : '' })}</p>
          <HoldButton disabled={!isTrader || busy} onConfirm={() => run(() => post('/bot/kill', { reason: 'ui' }))}>
            <Power className="size-5" /> {t('bot.killHold')}
          </HoldButton>
        </>
      )}
    </Card>
  )
}

function HealthCard({ bot }: { bot: BotStatus }) {
  const { t } = useTranslation()
  const ws = useLive((s) => s.wsState)
  const hb = useLive((s) => s.heartbeat)
  return (
    <Card>
      <CardHeader icon={<Activity className="size-4" />} title={t('bot.health')} />
      <div className="grid grid-cols-2 gap-4">
        <Stat label={t('bot.broker')} value={bot.broker} sub={bot.connected ? t('status.connected') : t('status.disconnected')} tone={bot.connected ? undefined : 'text-bear'} />
        <Stat label="Latency" value={bot.latency_ms !== null ? `${Math.round(bot.latency_ms)} ms` : '—'} sub={`WS: ${ws}`} />
        <Stat label={t('bot.lastCycle')} value={bot.last_cycle ? timeAgo(bot.last_cycle) : '—'} sub={hb ? `♥ ${timeAgo(hb)}` : undefined} />
        <Stat label={t('bot.errors')} value={String(bot.errors)} tone={bot.errors ? 'text-bear' : undefined} sub={bot.error ?? undefined} />
      </div>
    </Card>
  )
}

function StrategiesCard({ cfg, setCfg }: { cfg: Editable; setCfg: (c: Editable) => void }) {
  const { t } = useTranslation()
  const lang = useLangText()
  const q = useQuery({ queryKey: ['strategies'], queryFn: () => get<StrategyInfo[]>('/bot/strategies') })
  return (
    <Card>
      <CardHeader icon={<Sparkles className="size-4" />} title={t('bot.strategies')} />
      {!q.data ? (
        <Skeleton className="h-40" />
      ) : (
        <ul className="divide-y divide-[var(--hairline)]">
          {q.data.map((s) => (
            <li key={s.name} className="py-2">
              <Toggle
                checked={cfg.strategies[s.name] ?? false}
                onChange={(v) => setCfg({ ...cfg, strategies: { ...cfg.strategies, [s.name]: v } })}
                label={
                  <span className="flex items-center gap-1.5">
                    {s.title[lang]}
                    {s.experimental && <Badge tone="warn">{t('bot.experimental')}</Badge>}
                  </span>
                }
                hint={
                  <>
                    {s.description[lang]}
                    <span className="mt-1 block opacity-80">
                      {t('bot.worksIn')}: {s.regimes.map((r) => r.replace(/_/g, ' ')).join(', ')}
                    </span>
                  </>
                }
              />
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

function QuickSettings({ cfg, setCfg }: { cfg: Editable; setCfg: (c: Editable) => void }) {
  const { t } = useTranslation()
  const { data: symbols } = useSymbols()
  const set = <K extends keyof Editable>(k: K, v: Editable[K]) => setCfg({ ...cfg, [k]: v })
  return (
    <Card>
      <CardHeader icon={<SlidersHorizontal className="size-4" />} title={t('bot.risk')} />
      <Slider label={t('bot.riskPerTrade')} value={cfg.risk_per_trade_pct} min={0.1} max={2} step={0.1} onChange={(v) => set('risk_per_trade_pct', v)} format={(v) => `${v.toFixed(1)}%`} />
      <Slider label={t('bot.maxPositions')} value={cfg.max_open_positions} min={1} max={10} step={1} onChange={(v) => set('max_open_positions', v)} />
      <p className="text-muted mt-1 text-[11px]">{t('bot.capsNote')}</p>
      <div className="border-hairline mt-4 border-t pt-3">
        <div className="mb-2 text-sm font-semibold">{t('bot.symbols')}</div>
        <div className="flex flex-wrap gap-2">
          {(symbols ?? []).map((s) => {
            const on = cfg.symbols.includes(s.symbol)
            return (
              <button
                key={s.symbol}
                onClick={() => set('symbols', on ? cfg.symbols.filter((x) => x !== s.symbol) : [...cfg.symbols, s.symbol])}
                className={cn('rounded-full px-3 py-1.5 text-xs font-semibold ring-1 transition', on ? 'bg-grad-soft text-accent ring-accent/30' : 'text-muted ring-[var(--border)]')}
              >
                {s.symbol}
              </button>
            )
          })}
        </div>
      </div>
    </Card>
  )
}

function AdvancedSettings({ cfg, setCfg }: { cfg: Editable; setCfg: (c: Editable) => void }) {
  const { t } = useTranslation()
  const set = <K extends keyof Editable>(k: K, v: Editable[K]) => setCfg({ ...cfg, [k]: v })
  return (
    <Card>
      <CardHeader icon={<SlidersHorizontal className="size-4" />} title={t('bot.filters')} />
      <Slider label={t('bot.minConfidence')} value={cfg.min_confidence} min={40} max={100} step={1} onChange={(v) => set('min_confidence', v)} format={(v) => `${v}%`} />
      <Slider label={t('bot.minRr')} value={cfg.min_rr} min={1} max={5} step={0.1} onChange={(v) => set('min_rr', v)} format={(v) => `1:${v.toFixed(1)}`} />
      <Slider label={t('bot.portfolioRisk')} value={cfg.max_portfolio_risk_pct} min={0.5} max={6} step={0.5} onChange={(v) => set('max_portfolio_risk_pct', v)} format={(v) => `${v.toFixed(1)}%`} />
      <div className="border-hairline mt-4 border-t pt-3">
        <div className="mb-1 text-sm font-semibold">{t('bot.management')}</div>
        <Toggle checked={cfg.breakeven} onChange={(v) => set('breakeven', v)} label={t('bot.breakeven')} />
        <Toggle checked={cfg.partial} onChange={(v) => set('partial', v)} label={t('bot.partial')} />
        <Toggle checked={cfg.trailing} onChange={(v) => set('trailing', v)} label={t('bot.trailing')} />
        <Toggle checked={cfg.exit_on_opposite_signal} onChange={(v) => set('exit_on_opposite_signal', v)} label={t('bot.exitOpposite')} />
        <Toggle checked={cfg.close_on_kill} onChange={(v) => set('close_on_kill', v)} label={t('bot.closeOnKill')} />
        <Slider label={t('bot.maxHold')} value={cfg.max_hold_bars} min={4} max={500} step={4} onChange={(v) => set('max_hold_bars', v)} />
      </div>
    </Card>
  )
}

function Heatmap({ m }: { m: Record<string, Record<string, number>> }) {
  const keys = Object.keys(m)
  if (keys.length < 2) return <p className="text-muted text-xs">—</p>
  const color = (v: number) => {
    const a = Math.min(1, Math.abs(v))
    return v >= 0 ? `rgba(139,92,246,${0.12 + a * 0.6})` : `rgba(34,211,238,${0.12 + a * 0.6})`
  }
  return (
    <div className="overflow-x-auto">
      <table className="tabular text-[11px]">
        <thead>
          <tr>
            <th />
            {keys.map((k) => (
              <th key={k} className="text-muted px-1 pb-1 font-semibold">
                {k.slice(0, 6)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {keys.map((r) => (
            <tr key={r}>
              <td className="text-muted pr-2 font-semibold">{r.slice(0, 6)}</td>
              {keys.map((c) => {
                const v = m[r]?.[c] ?? 0
                return (
                  <td key={c} className="p-0.5">
                    <div className="grid h-8 min-w-11 place-items-center rounded-lg font-semibold" style={{ background: color(v) }}>
                      {fmtNum(v, 2)}
                    </div>
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function RiskCard() {
  const { t } = useTranslation()
  const q = useQuery({ queryKey: ['risk'], queryFn: () => get<RiskInfo>('/bot/risk'), refetchInterval: 20_000 })
  const d = q.data
  return (
    <Card>
      <CardHeader icon={<ShieldCheck className="size-4" />} title={t('bot.limits')} />
      {!d ? (
        <Skeleton className="h-40" />
      ) : (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            <Stat label={t('bot.effectiveRisk')} value={fmtPct(d.limits.effective_risk_pct as string, 2, false)} tone="text-accent" />
            <Stat label={t('bot.riskPerTrade')} value={fmtPct(d.limits.risk_per_trade_pct as string, 1, false)} />
            <Stat label={t('bot.maxPositions')} value={String(d.limits.max_open_positions)} />
            <Stat label={t('bot.minRr')} value={`1:${fmtNum(d.limits.min_rr as string, 1)}`} />
            <Stat label="Daily / weekly" value={`${fmtNum(d.limits.max_daily_loss_pct as string, 0)}% / ${fmtNum(d.limits.max_weekly_loss_pct as string, 0)}%`} />
            <Stat label="< $" value={`${fmtNum(d.limits.small_account_threshold as string, 0)} → ${fmtNum(d.limits.small_account_max_risk_pct as string, 1)}%`} />
          </div>
          <div className="rounded-2xl bg-[color-mix(in_oklab,var(--fg)_4%,transparent)] p-3">
            <div className="mb-2 flex items-center gap-2 text-sm font-semibold">
              <Sigma className="size-4" /> {t('bot.kelly')}
              {!d.kelly.reliable && <Badge tone="warn">{t('app.preliminary')}</Badge>}
            </div>
            <div className="grid grid-cols-4 gap-2">
              <Stat label="Win" value={fmtPct(Number(d.kelly.win_rate) * 100, 0, false)} />
              <Stat label="Payoff" value={fmtNum(d.kelly.payoff, 2)} />
              <Stat label="Full" value={fmtPct(Number(d.kelly.full) * 100, 1, false)} />
              <Stat label="Used" value={fmtPct(Number(d.kelly.fraction) * 100, 1, false)} sub={`n=${d.kelly.sample}`} />
            </div>
            <p className="text-muted mt-2 text-[11px]">{t('bot.kellyNote')}</p>
          </div>
          <div>
            <div className="mb-2 flex items-center gap-2 text-sm font-semibold">
              <Gauge className="size-4" /> {t('bot.correlations')}
            </div>
            <Heatmap m={d.correlations} />
          </div>
        </div>
      )}
    </Card>
  )
}

export default function BotPage() {
  const { t } = useTranslation()
  const bot = useLive((s) => s.bot)
  const qc = useQueryClient()
  const isTrader = useIsTrader()
  const onErr = useToastError()
  const [cfg, setCfg] = useState<Editable | null>(null)
  const [saving, setSaving] = useState(false)
  const [advanced, setAdvanced] = useState(false)
  const server = useMemo<Editable | null>(() => {
    if (!bot) return null
    const { mode: _mode, ...rest } = bot.config
    void _mode
    return rest
  }, [bot])

  useEffect(() => {
    if (server && cfg === null) setCfg(server)
  }, [server, cfg])

  const dirty = cfg && server && JSON.stringify(cfg) !== JSON.stringify(server)

  const save = async () => {
    if (!cfg) return
    setSaving(true)
    try {
      const st = await put<BotStatus>('/bot/config', cfg)
      useLive.getState().apply('bot', st)
      const { mode: _m, ...rest } = st.config
      void _m
      setCfg(rest)
      void qc.invalidateQueries({ queryKey: ['strategies'] })
      void qc.invalidateQueries({ queryKey: ['risk'] })
      useToasts.getState().push({ level: 'success', title: t('app.saved') })
    } catch (e) {
      onErr(e)
    } finally {
      setSaving(false)
    }
  }

  if (!bot || !cfg)
    return (
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Skeleton className="h-80" />
        <Skeleton className="h-80" />
        <Skeleton className="h-80" />
      </div>
    )

  return (
    <div className="mx-auto max-w-5xl pb-24">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="space-y-4">
          <ControlCard bot={bot} cfg={cfg} setCfg={setCfg} />
          <KillCard bot={bot} />
        </div>
        <div className="space-y-4">
          <QuickSettings cfg={cfg} setCfg={setCfg} />
        </div>
      </div>

      <button
        onClick={() => setAdvanced((v) => !v)}
        className="text-muted mx-auto mt-5 flex items-center gap-1.5 rounded-full px-4 py-2 text-sm font-semibold hover:text-[var(--fg)]"
        aria-expanded={advanced}
      >
        {t('bot.advanced')}
        <ChevronDown className={cn('size-4 transition-transform', advanced && 'rotate-180')} />
      </button>
      <Collapse open={advanced}>
        <div className="grid grid-cols-1 gap-4 pt-2 lg:grid-cols-2">
          <div className="space-y-4">
            <AdvancedSettings cfg={cfg} setCfg={setCfg} />
            <HealthCard bot={bot} />
          </div>
          <div className="space-y-4">
            <StrategiesCard cfg={cfg} setCfg={setCfg} />
            <RiskCard />
          </div>
        </div>
      </Collapse>

      {isTrader && dirty && (
        <div className="fixed inset-x-4 bottom-[calc(96px+env(safe-area-inset-bottom))] z-30 mx-auto flex max-w-md items-center gap-3 rounded-2xl p-2 pl-4 surface-raised md:bottom-6">
          <span className="flex-1 text-sm font-medium">{t('bot.unsaved')}</span>
          <Button variant="ghost" size="sm" onClick={() => server && setCfg(server)}>
            {t('app.cancel')}
          </Button>
          <Button variant="primary" size="sm" icon={<Save className="size-4" />} loading={saving} onClick={save}>
            {t('app.save')}
          </Button>
        </div>
      )}
    </div>
  )
}
