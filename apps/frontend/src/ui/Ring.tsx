import { motion } from 'framer-motion'
import type { ReactNode } from 'react'
import { useId } from 'react'

const BULL = '#26a69a'
const BEAR = '#ef5350'
const AMBER = '#e0a53a'

/** Animated circular gauge. `value` 0..100. Colour shifts with value unless `color` is given. */
export function Ring({
  value,
  size = 56,
  stroke = 6,
  children,
  color,
  label,
}: {
  value: number
  size?: number
  stroke?: number
  children?: ReactNode
  color?: string
  label?: string
}) {
  const r = (size - stroke) / 2
  const c = 2 * Math.PI * r
  const v = Math.max(0, Math.min(100, value))
  const col = color ?? (v >= 75 ? BULL : v >= 60 ? 'var(--accent)' : v >= 45 ? AMBER : BEAR)
  return (
    <div className="relative grid shrink-0 place-items-center" style={{ width: size, height: size }} role="img" aria-label={label ?? `${Math.round(v)}%`}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="currentColor" strokeOpacity={0.1} strokeWidth={stroke} />
        <motion.circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          style={{ stroke: col }}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={c}
          initial={{ strokeDashoffset: c }}
          animate={{ strokeDashoffset: c * (1 - v / 100) }}
          transition={{ duration: 0.8, ease: [0.2, 0, 0, 1] }}
        />
      </svg>
      <div className="absolute inset-0 grid place-items-center text-center">
        {children ?? <span className="tabular text-xs font-semibold">{Math.round(v)}</span>}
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
  const col = up ? BULL : BEAR
  return (
    <svg width={width} height={height} className={className} viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none">
      <defs>
        <linearGradient id={`s${id}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={col} stopOpacity={0.22} />
          <stop offset="1" stopColor={col} stopOpacity={0} />
        </linearGradient>
      </defs>
      <path d={`${d} L${width},${height} L0,${height} Z`} fill={`url(#s${id})`} />
      <path d={d} fill="none" stroke={col} strokeWidth={1.6} strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  )
}
