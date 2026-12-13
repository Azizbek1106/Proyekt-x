// Display-only overlays for the chart. Trading decisions are made on the server, never from these.

export function ema(values: number[], period: number): (number | null)[] {
  const out: (number | null)[] = new Array(values.length).fill(null)
  if (values.length < period) return out
  let seed = 0
  for (let i = 0; i < period; i++) seed += values[i]
  let prev = seed / period
  out[period - 1] = prev
  const k = 2 / (period + 1)
  for (let i = period; i < values.length; i++) {
    prev = values[i] * k + prev * (1 - k)
    out[i] = prev
  }
  return out
}

export function bollinger(values: number[], period = 20, mult = 2): { upper: (number | null)[]; lower: (number | null)[]; mid: (number | null)[] } {
  const upper: (number | null)[] = new Array(values.length).fill(null)
  const lower: (number | null)[] = new Array(values.length).fill(null)
  const mid: (number | null)[] = new Array(values.length).fill(null)
  for (let i = period - 1; i < values.length; i++) {
    let s = 0
    for (let j = i - period + 1; j <= i; j++) s += values[j]
    const m = s / period
    let v = 0
    for (let j = i - period + 1; j <= i; j++) v += (values[j] - m) ** 2
    const sd = Math.sqrt(v / period) // population std (ddof=0) — matches TradingView
    mid[i] = m
    upper[i] = m + mult * sd
    lower[i] = m - mult * sd
  }
  return { upper, lower, mid }
}
