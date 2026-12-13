import i18n, { currentLang, LOCALES } from '@/i18n'

export function cn(...xs: (string | false | null | undefined)[]): string {
  return xs.filter(Boolean).join(' ')
}

export function num(v: string | number | null | undefined): number {
  if (v === null || v === undefined || v === '') return NaN
  return typeof v === 'number' ? v : Number(v)
}

const locale = () => LOCALES[currentLang()]

export function fmtNum(v: string | number | null | undefined, digits = 2, opts: { sign?: boolean } = {}): string {
  const n = num(v)
  if (!Number.isFinite(n)) return '—'
  return new Intl.NumberFormat(locale(), {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
    signDisplay: opts.sign ? 'exceptZero' : 'auto',
  }).format(n)
}

export function fmtMoney(
  v: string | number | null | undefined,
  currency = 'USD',
  opts: { sign?: boolean; compact?: boolean } = {},
): string {
  const n = num(v)
  if (!Number.isFinite(n)) return '—'
  try {
    return new Intl.NumberFormat(locale(), {
      style: 'currency',
      currency,
      currencyDisplay: 'narrowSymbol',
      notation: opts.compact && Math.abs(n) >= 100_000 ? 'compact' : 'standard',
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
      signDisplay: opts.sign ? 'exceptZero' : 'auto',
    }).format(n)
  } catch {
    // non-ISO currencies like USDT
    return `${fmtNum(n, 2, opts)} ${currency}`
  }
}

export function fmtPrice(v: string | number | null | undefined, digits = 5): string {
  const n = num(v)
  if (!Number.isFinite(n)) return '—'
  return n.toFixed(digits)
}

export function fmtPct(v: string | number | null | undefined, digits = 2, sign = true): string {
  const n = num(v)
  if (!Number.isFinite(n)) return '—'
  return `${fmtNum(n, digits, { sign })}%`
}

export function fmtTime(ts: number, withDate = false): string {
  const d = new Date(ts * 1000)
  return new Intl.DateTimeFormat(locale(), {
    hour: '2-digit',
    minute: '2-digit',
    ...(withDate ? { day: '2-digit', month: 'short' } : {}),
  }).format(d)
}

export function fmtDate(ts: number): string {
  return new Intl.DateTimeFormat(locale(), { day: '2-digit', month: 'short', year: 'numeric' }).format(
    new Date(ts * 1000),
  )
}

export function timeAgo(ts: number): string {
  const s = Math.max(0, Date.now() / 1000 - ts)
  const t = i18n.t.bind(i18n)
  if (s < 5) return t('time.now')
  if (s < 60) return t('time.s', { n: Math.floor(s) })
  if (s < 3600) return t('time.m', { n: Math.floor(s / 60) })
  if (s < 86400) return t('time.h', { n: Math.floor(s / 3600) })
  return t('time.d', { n: Math.floor(s / 86400) })
}

export function fmtDuration(min: number | null | undefined): string {
  if (min === null || min === undefined || !Number.isFinite(min)) return '—'
  if (min < 60) return `${Math.round(min)}m`
  if (min < 1440) return `${Math.floor(min / 60)}h ${Math.round(min % 60)}m`
  return `${Math.floor(min / 1440)}d ${Math.floor((min % 1440) / 60)}h`
}

export function pnlClass(v: string | number | null | undefined): string {
  const n = num(v)
  if (!Number.isFinite(n) || n === 0) return 'text-muted'
  return n > 0 ? 'text-bull' : 'text-bear'
}

/** Decimals to show for a price, given a tick size like "0.00001". */
export function digitsFromTick(tick: string | undefined, fallback = 5): number {
  if (!tick) return fallback
  const i = tick.indexOf('.')
  return i === -1 ? 0 : tick.length - i - 1
}

export function humanize(code: string): string {
  return code.replace(/_/g, ' ')
}
