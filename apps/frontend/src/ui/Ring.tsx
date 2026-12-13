import { motion } from 'framer-motion'
import type { ReactNode } from 'react'
import { useId } from 'react'

/** Animated circular gauge. `value` 0..100. Colour shifts with value unless `colors` given. */
export function Ring({
  value,
  size = 56,
  stroke = 6,
  children,
  colors,
  label,
}: {
  value: number
  size?: number
  stroke?: number
  children?: ReactNode
  colors?: [string, string]
  label?: string
}) {
  const id = useId().replace(/:/g, '')
  const r = (size - stroke) / 2
  const c = 2 * Math.PI * r
  const v = Math.max(0, Math.min(100, value))
  const [from, to] =
    colors ?? (v >= 75 ? ['#26a69a', '#22d3ee'] : v >= 60 ? ['#8b5cf6', '#22d3ee'] : v >= 45 ? ['#f59e0b', '#fbbf24'] : ['#ef5350', '#f97316'])
  return (
    <div className="relative grid shrink-0 place-items-center" style={{ width: size, height: size }} role="img" aria-label={label ?? `${Math.round(v)}%`}>
      <svg width={size} height={size} className="-rotate-90">
        <defs>
          <linearGradient id={`g${id}`} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor={from} />
            <stop offset="1" stopColor={to} />
          </linearGradient>
        </defs>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="currentColor" strokeOpacity={0.1} strokeWidth={stroke} />
        <motion.circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={`url(#g${id})`}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={c}
          initial={{ strokeDashoffset: c }}
          animate={{ strokeDashoffset: c * (1 - v / 100) }}
          transition={{ type: 'spring', stiffness: 60, damping: 16 }}
        />
      </svg>
      <div className="absolute inset-0 grid place-items-center text-center">
        {children ?? <span className="tabular text-xs font-bold">{Math.round(v)}</span>}
      </div>
    </div>
  )
}

export function Sparkline({
  values,
  width = 120,
  height = 36,
  className,
}: {
  values: number[]
  width?: number
  height?: number
  className?: string
}) {
  const id = useId().replace(/:/g, '')
  if (values.length < 2) return <svg width={width} height={height} className={className} />
  const min = Math.min(...values)
  const max = Math.max(...values)
  const span = max - min || 1
  const pts = values.map((v, i) => [(i / (values.length - 1)) * width, height - 2 - ((v - min) / span) * (height - 4)])
  const d = pts.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)},${y.toFixed(1)}`).join(' ')
  const up = values[values.length - 1] >= values[0]
  const col = up ? '#26a69a' : '#ef5350'
  return (
    <svg width={width} height={height} className={className} viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none">
      <defs>
        <linearGradient id={`s${id}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={col} stopOpacity={0.35} />
          <stop offset="1" stopColor={col} stopOpacity={0} />
        </linearGradient>
      </defs>
      <path d={`${d} L${width},${height} L0,${height} Z`} fill={`url(#s${id})`} />
      <path d={d} fill="none" stroke={col} strokeWidth={1.6} strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  )
}
