import { motion } from 'framer-motion'
import type { ReactNode } from 'react'
import { cn } from '@/lib/format'

interface CardProps {
  children: ReactNode
  className?: string
  /** Quiet state hint: tints the border (e.g. bear when the kill switch is engaged). */
  tone?: 'bull' | 'bear' | null
  onClick?: () => void
  delay?: number
  id?: string
}

const TONE = {
  bull: 'border-bull/35',
  bear: 'border-bear/45',
}

/** Plain, solid card: one surface, one hairline border, a soft fade-in. */
export function Card({ children, className, tone = null, onClick, delay = 0, id }: CardProps) {
  return (
    <motion.div
      id={id}
      onClick={onClick}
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, delay, ease: [0.2, 0, 0, 1] }}
      className={cn(
        'surface relative min-w-0 rounded-[22px] p-4 sm:p-5',
        tone && TONE[tone],
        onClick && 'cursor-pointer transition-colors hover:border-[color-mix(in_oklab,var(--fg)_16%,transparent)]',
        className,
      )}
    >
      {children}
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
          <span className="bg-sunken text-muted grid size-8 shrink-0 place-items-center rounded-lg [&>svg]:size-[17px]">
            {icon}
          </span>
        )}
        <div className="min-w-0">
          <h3 className="truncate text-[15px] font-semibold">{title}</h3>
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
        <h1 className="text-2xl leading-tight font-semibold tracking-tight sm:text-[28px]">{title}</h1>
        {subtitle && <p className="text-muted mt-1 text-sm">{subtitle}</p>}
      </div>
      {right}
    </div>
  )
}
