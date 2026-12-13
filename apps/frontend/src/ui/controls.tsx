import { AnimatePresence, motion } from 'framer-motion'
import { Loader2 } from 'lucide-react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { useId } from 'react'
import { cn } from '@/lib/format'

type Variant = 'primary' | 'ghost' | 'subtle' | 'danger' | 'bull' | 'bear'

const VARIANTS: Record<Variant, string> = {
  primary: 'btn-3d bg-accent-solid text-[var(--accent-ink)] [--btn-glow:color-mix(in_oklab,var(--accent)_55%,transparent)] hover:brightness-110',
  ghost: 'bg-transparent hover:bg-[color-mix(in_oklab,var(--fg)_6%,transparent)]',
  subtle:
    'bg-sunken border border-[var(--border)] hover:bg-[color-mix(in_oklab,var(--fg)_8%,transparent)]',
  danger: 'btn-3d bg-bear text-white [--btn-glow:rgba(239,68,68,0.5)] hover:brightness-110',
  bull: 'btn-3d bg-bull text-white [--btn-glow:rgba(16,185,129,0.5)] hover:brightness-110',
  bear: 'btn-3d bg-bear text-white [--btn-glow:rgba(239,68,68,0.5)] hover:brightness-110',
}

interface BtnProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'onDrag' | 'onDragStart' | 'onDragEnd' | 'onAnimationStart'> {
  variant?: Variant
  size?: 'sm' | 'md' | 'lg'
  loading?: boolean
  icon?: ReactNode
}

export function Button({ variant = 'subtle', size = 'md', loading, icon, className, children, disabled, ...rest }: BtnProps) {
  const sz = { sm: 'h-8 px-3 text-xs rounded-lg gap-1.5', md: 'h-10 px-4 text-sm rounded-[10px] gap-2', lg: 'h-12 px-5 text-[15px] rounded-xl gap-2' }[size]
  return (
    <motion.button
      whileTap={{ scale: disabled || loading ? 1 : 0.98 }}
      transition={{ duration: 0.12 }}
      disabled={disabled || loading}
      className={cn(
        'inline-flex shrink-0 items-center justify-center font-medium transition-[filter,background-color,opacity] duration-150 select-none disabled:cursor-not-allowed disabled:opacity-45',
        sz,
        VARIANTS[variant],
        className,
      )}
      {...rest}
    >
      {loading ? <Loader2 className="size-4 animate-spin" /> : icon}
      {children}
    </motion.button>
  )
}

export function IconButton({ label, children, className, ...rest }: BtnProps & { label: string }) {
  return (
    <Button variant="ghost" size="sm" aria-label={label} title={label} className={cn('size-9 !px-0', className)} {...rest}>
      {children}
    </Button>
  )
}

/** Segmented control with a sliding selection (shared layout animation). */
export function Segmented<T extends string>({
  value,
  options,
  onChange,
  size = 'md',
  className,
  disabled,
}: {
  value: T
  options: { value: T; label: ReactNode; tone?: 'bull' | 'bear' | 'accent' }[]
  onChange: (v: T) => void
  size?: 'sm' | 'md'
  className?: string
  disabled?: boolean
}) {
  const id = useId()
  return (
    <div
      role="tablist"
      className={cn(
        'bg-sunken relative inline-flex max-w-full rounded-[10px] border border-[var(--hairline)] p-[3px]',
        disabled && 'pointer-events-none opacity-50',
        className,
      )}
    >
      {options.map((o) => {
        const active = o.value === value
        const tone =
          o.tone === 'bull' ? 'btn-3d bg-bull' : o.tone === 'bear' ? 'btn-3d bg-bear' : o.tone === 'accent' ? 'btn-3d bg-accent-solid' : 'bg-[color-mix(in_oklab,var(--fg)_10%,transparent)] shadow-[inset_0_1px_0_rgba(255,255,255,0.06)] ring-1 ring-[var(--border)]'
        return (
          <button
            key={o.value}
            role="tab"
            aria-selected={active}
            onClick={() => onChange(o.value)}
            className={cn(
              'relative z-10 min-w-0 flex-auto truncate rounded-[7px] font-medium whitespace-nowrap transition-colors duration-200',
              size === 'sm' ? 'px-2.5 py-1 text-xs' : 'px-3.5 py-1.5 text-sm',
              active ? (o.tone === 'accent' ? 'text-[var(--accent-ink)]' : o.tone ? 'text-white' : 'text-[var(--fg)]') : 'text-muted hover:text-[var(--fg)]',
            )}
          >
            {active && (
              <motion.span
                layoutId={`seg-${id}`}
                className={cn('absolute inset-0 -z-10 rounded-[7px]', tone)}
                transition={{ type: 'spring', stiffness: 500, damping: 40 }}
              />
            )}
            {o.label}
          </button>
        )
      })}
    </div>
  )
}

export function Toggle({
  checked,
  onChange,
  label,
  hint,
  disabled,
}: {
  checked: boolean
  onChange: (v: boolean) => void
  label?: ReactNode
  hint?: ReactNode
  disabled?: boolean
}) {
  const sw = (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={cn(
        'relative h-[26px] w-11 shrink-0 rounded-full transition-colors duration-200 disabled:opacity-50',
        checked ? 'bg-accent-solid' : 'bg-[color-mix(in_oklab,var(--fg)_16%,transparent)]',
      )}
    >
      <motion.span
        layout
        transition={{ type: 'spring', stiffness: 700, damping: 40 }}
        className="absolute top-[3px] size-5 rounded-full bg-white shadow-[0_1px_2px_rgba(0,0,0,0.25)]"
        style={{ left: checked ? 21 : 3 }}
      />
    </button>
  )
  if (!label) return sw
  return (
    <label className="flex cursor-pointer items-center justify-between gap-4 py-2">
      <span className="min-w-0">
        <span className="block text-sm font-medium">{label}</span>
        {hint && <span className="text-muted block text-xs">{hint}</span>}
      </span>
      {sw}
    </label>
  )
}

export function Slider({
  value,
  min,
  max,
  step,
  onChange,
  label,
  format = (v) => String(v),
  marks,
}: {
  value: number
  min: number
  max: number
  step: number
  onChange: (v: number) => void
  label: ReactNode
  format?: (v: number) => string
  marks?: string
}) {
  const pct = ((value - min) / (max - min)) * 100
  return (
    <div className="py-2">
      <div className="mb-1.5 flex items-baseline justify-between gap-2">
        <span className="text-sm font-medium">{label}</span>
        <span className="tabular text-accent text-sm font-semibold">{format(value)}</span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="h-1.5 w-full cursor-pointer appearance-none rounded-full"
        style={{
          background: `linear-gradient(90deg, var(--accent) ${pct}%, color-mix(in oklab, var(--fg) 12%, transparent) ${pct}%)`,
        }}
      />
      {marks && <div className="text-muted mt-1 text-[11px]">{marks}</div>}
    </div>
  )
}

export function Badge({
  children,
  tone = 'neutral',
  className,
}: {
  children: ReactNode
  tone?: 'neutral' | 'bull' | 'bear' | 'warn' | 'accent' | 'info'
  className?: string
}) {
  const tones = {
    neutral: 'bg-[color-mix(in_oklab,var(--fg)_7%,transparent)] text-muted',
    bull: 'bg-bull/12 text-bull',
    bear: 'bg-bear/12 text-bear',
    warn: 'bg-amber-400/12 text-amber-600 dark:text-amber-300',
    accent: 'bg-accent/12 text-accent',
    info: 'bg-info/12 text-info',
  }
  return (
    <span className={cn('inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-medium whitespace-nowrap', tones[tone], className)}>
      {children}
    </span>
  )
}

export function Field({ label, children, hint }: { label: ReactNode; children: ReactNode; hint?: ReactNode }) {
  return (
    <label className="block">
      <span className="text-muted mb-1.5 block text-xs font-medium">{label}</span>
      {children}
      {hint && <span className="text-muted mt-1 block text-[11px]">{hint}</span>}
    </label>
  )
}

export function Stat({
  label,
  value,
  sub,
  tone,
  className,
}: {
  label: ReactNode
  value: ReactNode
  sub?: ReactNode
  tone?: string
  className?: string
}) {
  return (
    <div className={cn('min-w-0', className)}>
      <div className="text-muted truncate text-xs">{label}</div>
      <div className={cn('tabular truncate text-lg font-semibold', tone)}>{value}</div>
      {sub && <div className="text-muted truncate text-xs">{sub}</div>}
    </div>
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('animate-pulse rounded-2xl bg-[color-mix(in_oklab,var(--fg)_6%,transparent)]', className)} />
}

export function Empty({ icon, text, action }: { icon?: ReactNode; text: ReactNode; action?: ReactNode }) {
  return (
    <div className="text-muted flex flex-col items-center justify-center gap-2 py-8 text-center text-sm">
      {icon && <div className="opacity-60">{icon}</div>}
      <div className="max-w-xs">{text}</div>
      {action}
    </div>
  )
}

export function Collapse({ open, children }: { open: boolean; children: ReactNode }) {
  return (
    <AnimatePresence initial={false}>
      {open && (
        <motion.div
          initial={{ height: 0, opacity: 0 }}
          animate={{ height: 'auto', opacity: 1 }}
          exit={{ height: 0, opacity: 0 }}
          transition={{ duration: 0.22, ease: [0.2, 0, 0, 1] }}
          className="overflow-hidden"
        >
          {children}
        </motion.div>
      )}
    </AnimatePresence>
  )
}

export function ProgressBar({ value, tone = 'accent', className }: { value: number; tone?: 'accent' | 'bull' | 'bear' | 'warn'; className?: string }) {
  const pct = Math.max(0, Math.min(100, value))
  const bg = { accent: 'bg-accent', bull: 'bg-bull', bear: 'bg-bear', warn: 'bg-amber-400' }[tone]
  return (
    <div className={cn('h-1.5 w-full overflow-hidden rounded-full bg-[color-mix(in_oklab,var(--fg)_10%,transparent)]', className)}>
      <motion.div className={cn('h-full rounded-full', bg)} initial={{ width: 0 }} animate={{ width: `${pct}%` }} transition={{ duration: 0.5, ease: [0.2, 0, 0, 1] }} />
    </div>
  )
}
