// Shapes of backend payloads. Money/price values arrive as strings (Decimal on the server).

export type Lang = 'uz' | 'ru' | 'en'
export type Side = 'buy' | 'sell'
export type Role = 'admin' | 'trader' | 'viewer'
export type BotMode = 'off' | 'signals' | 'auto'
export type Localized<T = string> = Record<Lang, T>

export interface User {
  id: number
  email: string
  role: Role
  language: Lang
  totp_enabled: boolean
  created_at: number
  mfa_at?: number | null
}

export interface Tokens {
  access_token: string
  refresh_token: string
  token_type: 'bearer'
  user: User
}

export interface SymbolSpec {
  symbol: string
  asset_class: string
  base: string
  quote: string
  contract_size: string
  tick_size: string
  volume_step: string
  min_volume: string
  max_volume: string
  pip_size: string
  digits: number
  ticker?: Ticker | null
}

export interface Ticker {
  bid: string
  ask: string
  mid: string
  spread: string
  change_pct: number
  time: number
}

export interface Candle {
  time: number
  open: number
  high: number
  low: number
  close: number
  volume: number
}

export interface Account {
  balance: string
  equity: string
  margin_used: string
  free_margin: string
  currency: string
  leverage: number
  broker: string
  is_demo: boolean
  open_risk: string
  risk_cap: string
  free_risk: string
  day_pnl: string
  day_pnl_pct: string
}

export interface Position {
  id: string
  symbol: string
  side: Side
  volume: string
  entry_price: string
  sl: string | null
  tp: string | null
  open_time: number
  strategy: string
  origin: 'robot' | 'manual' | string
  breakeven_done: boolean
  partial_done: boolean
  unrealized_pnl: string
  current_price: string | null
  initial_risk: string
}

export type GuardianStateName =
  | 'active'
  | 'paused_daily_loss'
  | 'cooldown_weekly_loss'
  | 'cooldown_loss_streak'
  | 'killed'

export interface GuardianStatus {
  state: GuardianStateName
  paused_until: string | null
  consecutive_losses: number
  risk_multiplier: string
  trades_today: number
  max_trades_per_day: number
  day_start_equity: string
  day_pnl: string
  day_pnl_pct: string
  daily_loss_limit_pct: string
  daily_loss_used_pct: string
  killed: boolean
}

export interface BotConfig {
  mode: BotMode
  symbols: string[]
  strategies: Record<string, boolean>
  min_confidence: number
  risk_per_trade_pct: number
  max_open_positions: number
  min_rr: number
  max_portfolio_risk_pct: number
  close_on_kill: boolean
  breakeven: boolean
  partial: boolean
  trailing: boolean
  max_hold_bars: number
  exit_on_opposite_signal: boolean
  use_council?: boolean
}

export interface BotStatus {
  status: 'stopped' | 'running' | 'warming_up' | 'paused' | 'killed' | 'error' | string
  mode: BotMode
  demo: boolean
  demo_mode_setting: boolean
  broker: string
  connected: boolean
  latency_ms: number | null
  warmup_left: number
  last_cycle: number | null
  errors: number
  error: string | null
  kill_switch: { by?: string; reason?: string; at?: string } | null
  guardian: GuardianStatus
  config: BotConfig
  server_time: string
  timeframe: string
  htf: string
  market?: MarketInfo
  account?: Account
  positions?: Position[]
}

/** Where prices come from: a real exchange over a direct WebSocket, or the offline simulator. */
export interface MarketInfo {
  source: 'sim' | 'binance' | 'binance-testnet' | string
  simulated: boolean
  connected: boolean
  fresh: boolean
  error: string | null
  age_sec?: Record<string, number | null>
  choice?: 'sim' | 'binance'
  can_change?: boolean
}

export interface Reason {
  key: string
  params: Record<string, unknown>
}

export interface Signal {
  symbol: string
  timeframe: string
  side: Side
  entry: number
  sl: number
  tp: number
  rr: number
  confidence: number
  strategy: string
  candle_time: number
  reasons: Reason[]
  score_breakdown: Record<string, number>
  explanation?: Localized<string[]>
  council_agrees?: boolean
}

export interface Level {
  price: number
  kind: 'support' | 'resistance' | string
  touches: number
  strength: number
  formed_at: number
  last_touch: number
}

export interface Zone {
  type: 'fvg' | 'order_block' | string
  direction: 'bullish' | 'bearish'
  top: number
  bottom: number
  time: number
  strength: number
  status: 'fresh' | 'tested' | 'mitigated'
  touches: number
}

export interface ChartPattern {
  name: string
  direction: string
  start: number
  end: number
  key_level: number
  invalidation: number
  confirmed: boolean
  points: { time: number; price: number }[]
}

export type Regime = 'trending_up' | 'trending_down' | 'ranging' | 'volatile' | string

export interface Analysis {
  symbol: string
  timeframe: string
  time: number
  price: number
  regime: Regime
  regime_label: Localized
  htf_bias: 'bullish' | 'bearish' | 'neutral' | string
  structure: string
  indicators: Record<string, number | null>
  levels: Level[]
  zones: Zone[]
  patterns: ChartPattern[]
  candle_patterns: { name: string; direction: string; time: number }[]
  structure_breaks: { kind: 'bos' | 'choch' | string; direction: string; level: number; time: number }[]
  sweeps: { direction: string; level: number; time: number }[]
  premium_discount: { high: number; low: number; equilibrium: number; zone: 'premium' | 'discount' } | null
  volume_profile: { bins: { price: number; volume: number }[]; poc: number | null }
  summary: Localized<string[]>
  signals: Signal[]
  council?: Council
  report?: TraderReport
}

/** Professional trader-style read of the market (backend `app/analysis/report.py`). */
export interface TraderReport {
  headline: Localized<string[]>
  stance: Stance
  confidence: number
  sections: { key: 'bias' | 'structure' | 'levels' | 'momentum' | 'liquidity' | 'scenarios' | 'plan' | string; lines: Localized<string[]> }[]
  plan: { side: Side; strategy: string; entry: number; sl: number; tp: number; rr: number; confidence: number } | null
}

export type Stance = 'buy' | 'sell' | 'wait'

/* ——— flight deck (backend app/execution/deck.py) ——— */
export type DeckStateName =
  | 'boot'
  | 'standby'
  | 'scanning'
  | 'proposing'
  | 'awaiting_approval'
  | 'risk_review'
  | 'executing'
  | 'monitoring'
  | 'safe_mode'
  | 'halted'
export interface DeckAgent {
  id: 'analysis' | 'risk' | 'execution'
  status: 'idle' | 'working' | 'ok' | 'warn' | 'blocked' | 'error'
  code: string
  params: Record<string, string | number>
  at: number | null
}
export interface AuditEntry {
  seq: number
  ts: number
  code: string
  level: 'info' | 'success' | 'warning' | 'danger'
  params: Record<string, string | number | null>
}
export interface Deck {
  state: DeckStateName
  since: number
  autonomy: 0 | 1 | 2
  can_open: boolean
  safe_mode: { reason: string; since: number; auto_recover: boolean } | null
  agents: DeckAgent[]
  pending: { symbol: string; side: Side; confidence: number } | null
  audit: AuditEntry[]
  seq: number
}

export interface Vote {
  agent: string
  family: string
  stance: Stance
  strength: number
  veto: boolean
  reason: Localized
}

export interface Council {
  stance: Stance
  score: number
  confidence: number
  agreement: number
  vetoed: boolean
  families: Record<string, number>
  votes: Vote[]
}

export interface ScanRow {
  symbol: string
  time: number
  price: number
  regime: Regime
  regime_label: Localized
  htf_bias: string
  signal: Signal | null
  council: Omit<Council, 'votes' | 'families'> | null
}

export interface Notification {
  id: string
  level: 'info' | 'warning' | 'error' | 'critical' | 'signal' | 'trade' | string
  code: string
  params: Record<string, unknown>
  ts: number
}

export interface Check {
  code: string
  ok: boolean
  params: Record<string, string>
}

export interface Decision {
  approved: boolean
  rejection: Check | null
  checks: Check[]
  volume: string
  risk_amount: string
  risk_pct: string
  rr: string
  margin: string
  entry?: string
}

export interface StrategyInfo {
  name: string
  title: Localized
  description: Localized
  regimes: string[]
  experimental: boolean
  enabled: boolean
}

export interface Trade {
  id: number
  position_id: string
  broker: string
  mode: string
  symbol: string
  side: Side
  volume: string
  entry_price: string
  exit_price: string | null
  sl: string | null
  tp: string | null
  open_time: number
  close_time: number | null
  profit: string
  commission: string
  r_multiple: string | null
  status: 'open' | 'closed' | 'orphaned'
  close_reason: string | null
  strategy: string
  origin: string
  confidence: number | null
  reason: {
    signal?: Signal
    explanation?: Localized<string[]>
    risk?: Decision
  } | null
  notes: string | null
  tags: string[]
  duration_min: number | null
}

export interface Paged<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export interface RuinResult {
  probability: number
  median_final_equity: number
  p5_final_equity: number
  p95_final_equity: number
  median_max_drawdown: number
  paths: number
  trades_per_path: number
}

export interface StatsSummary {
  trades: number
  wins: number
  losses: number
  win_rate: number | null
  total_profit: string
  return_pct: string | null
  profit_factor: string | null
  avg_win: string | null
  avg_loss: string | null
  expectancy_r: number | null
  max_drawdown: string
  max_drawdown_pct: string
  sharpe: number | null
  best_trade: { symbol: string; profit: string } | null
  worst_trade: { symbol: string; profit: string } | null
  avg_duration_min: number | null
  max_win_streak: number
  max_loss_streak: number
  equity_curve: { time: number; equity: number }[]
  kelly: { full: string; quarter_capped: string; reliable: boolean } | null
  risk_of_ruin: RuinResult | null
  r_histogram: { bucket: string; count: number }[]
}

export interface Breakdown {
  key: string
  trades: number
  win_rate: number
  profit: string
  profit_factor: string | null
}

export interface Stats {
  summary: StatsSummary
  by_symbol: Breakdown[]
  by_strategy: Breakdown[]
  by_tag: Breakdown[]
  by_origin: Breakdown[]
  calendar: { date: string; profit: string; trades: number }[]
  disclaimer: string
}

export interface CoachInsight {
  code: string
  level: 'good' | 'warn' | 'info'
  params: Record<string, string | number | null>
  sample: number
}

export interface CoachReport {
  insights: CoachInsight[]
  trades: number
  reliable: boolean
}

export interface JournalEntry {
  id: number
  time: number
  kind: string
  symbol: string | null
  payload: Record<string, unknown>
}

export interface Forecast {
  id: number
  symbol: string
  timeframe: string
  direction: Side
  entry: string
  target: string
  stop: string
  horizon_candles: number
  note: string | null
  robot_direction: Side | null
  robot_confidence: number | null
  created_at: number
  resolved: boolean
  outcome: 'target' | 'stop' | 'expired' | null
  score: number | null
  resolved_at: number | null
}

export interface ForecastStats {
  total: number
  resolved: number
  hit_rate: number | null
  avg_score: number | null
  robot_agreement: number | null
  robot_hit_rate: number | null
}

export interface RiskInfo {
  guardian: GuardianStatus
  account: Account
  correlations: Record<string, Record<string, number>>
  limits: Record<string, string | number>
  kelly: {
    win_rate: string
    payoff: string
    full: string
    fraction: string
    sample: number
    reliable: boolean
  }
}

export interface BacktestMetrics {
  trades: number
  win_rate: number | null
  net_profit: string
  return_pct: number
  profit_factor: number | string | null
  max_drawdown_pct: number
  sharpe: number | null
  sortino: number | null
  expectancy_r: number | null
  avg_trade_minutes: number | null
  exit_reasons: Record<string, number>
  walk_forward: Record<string, unknown>
  monte_carlo: RuinResult | null
  gate: Record<string, boolean>
  eligible_for_live: boolean
  disclaimer: string
}

export interface BacktestTrade {
  side: Side
  strategy: string
  confidence: number
  entry_time: number
  exit_time: number
  entry: string
  exit: string
  volume: string
  profit: string
  r: number
  reason: string
}

export interface BacktestJob {
  id: string
  status: 'running' | 'done' | 'error'
  progress: number
  started: number
  finished?: number
  error?: string
  result?: {
    config: Record<string, unknown>
    metrics: BacktestMetrics
    equity_curve: { time: number; equity: number }[]
    trades: BacktestTrade[]
  }
}

export interface AuditRow {
  id: number
  time: number
  user_id: number | null
  action: string
  ip: string | null
  details: Record<string, unknown> | null
}
