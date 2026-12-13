import { motion, useMotionValue, useSpring, useTransform } from 'framer-motion'
import type { ReactNode } from 'react'
import { useRef } from 'react'
import { cn } from '@/lib/format'
import { usePrefs } from '@/lib/store'

const SPRING = { stiffness: 260, damping: 22, mass: 0.6 }
const MAX_TILT = 8 // degrees — design-system limit

interface CardProps {
  children: ReactNode
  className?: string
  tilt?: boolean
  glow?: 'violet' | 'cyan' | 'bull' | 'bear' | null
  onClick?: () => void
  delay?: number
  id?: string
}

/** Liquid-glass card with spring-physics depth tilt and a soft cursor-follow highlight. */
export function GlassCard({ children, className, tilt = true, glow = null, onClick, delay = 0, id }: CardProps) {
  const ref = useRef<HTMLDivElement>(null)
  const effects = usePrefs((s) => s.effects3d)
  const mx = useMotionValue(0.5)
  const my = useMotionValue(0.5)
  const rx = useSpring(useTransform(my, [0, 1], [MAX_TILT, -MAX_TILT]), SPRING)
  const ry = useSpring(useTransform(mx, [0, 1], [-MAX_TILT, MAX_TILT]), SPRING)
  const hx = useTransform(mx, (v) => `${v * 100}%`)
  const hy = useTransform(my, (v) => `${v * 100}%`)
  const highlight = useTransform(
    [hx, hy],
    ([x, y]) => `radial-gradient(420px circle at ${x} ${y}, rgba(255,255,255,0.07), transparent 45%)`,
  )
  const enabled = tilt && effects

  const onMove = (e: React.PointerEvent) => {
    if (!enabled || e.pointerType !== 'mouse' || !ref.current) return
    const r = ref.current.getBoundingClientRect()
    mx.set((e.clientX - r.left) / r.width)
    my.set((e.clientY - r.top) / r.height)
  }
  const onLeave = () => {
    mx.set(0.5)
    my.set(0.5)
  }
  const glowColor = {
    violet: 'rgba(139,92,246,0.35)',
    cyan: 'rgba(34,211,238,0.3)',
    bull: 'rgba(38,166,154,0.35)',
    bear: 'rgba(239,83,80,0.35)',
  }

  return (
    <motion.div
      id={id}
      ref={ref}
      onPointerMove={onMove}
      onPointerLeave={onLeave}
      onClick={onClick}
      initial={{ opacity: 0, y: 14, scale: 0.985 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.4, delay, ease: [0.25, 0.1, 0.25, 1] }}
      style={enabled ? { rotateX: rx, rotateY: ry, transformPerspective: 1100 } : undefined}
      className={cn(
        'glass glass-edge group/card relative min-w-0 rounded-3xl p-4 sm:p-5',
        onClick && 'cursor-pointer',
        className,
      )}
    >
      {enabled && (
        <motion.div
          aria-hidden
          className="pointer-events-none absolute inset-0 rounded-[inherit] opacity-0 transition-opacity duration-300 group-hover/card:opacity-100"
          style={{ background: highlight }}
        />
      )}
      {glow && (
        <div
          aria-hidden
          className="pointer-events-none absolute -inset-px -z-10 rounded-[inherit] blur-2xl"
          style={{ background: glowColor[glow], opacity: 0.5 }}
        />
      )}
      <div className="relative">{children}</div>
    </motion.div>
  )
}

export function CardHeader({
  icon,
  title,
  right,
  subtitle,
}: {
  icon?: ReactNode
  title: ReactNode
  right?: ReactNode
  subtitle?: ReactNode
}) {
  return (
    <div className="mb-3 flex items-start justify-between gap-3">
      <div className="flex min-w-0 items-center gap-2.5">
        {icon && (
          <span className="grid size-8 shrink-0 place-items-center rounded-xl bg-white/5 text-[var(--fg)] ring-1 ring-[var(--hairline)]">
            {icon}
          </span>
        )}
        <div className="min-w-0">
          <h3 className="truncate text-[15px] font-semibold tracking-tight">{title}</h3>
          {subtitle && <p className="text-muted truncate text-xs">{subtitle}</p>}
        </div>
      </div>
      {right}
    </div>
  )
}

export function PageTitle({ title, subtitle, right }: { title: ReactNode; subtitle?: ReactNode; right?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <motion.h1
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          className="text-[28px] leading-tight font-bold tracking-tight sm:text-[34px]"
        >
          {title}
        </motion.h1>
        {subtitle && <p className="text-muted mt-1 text-sm">{subtitle}</p>}
      </div>
      {right}
    </div>
  )
}
