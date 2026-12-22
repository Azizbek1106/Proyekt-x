import type { CSSProperties } from 'react'
import { cn } from '@/lib/format'

/** A molten-gold sphere drawn in CSS (themes/oltin-obsidian.css). Decoration only; it glows while listening. */
export function GoldOrb({ size = 112, state = 'idle' }: { size?: number; state?: 'idle' | 'listening' }) {
  return (
    <div className={cn('gold-orb shrink-0', state === 'listening' && 'is-listening')} style={{ '--orb': `${size}px` } as CSSProperties} aria-hidden>
      <div className="gold-orb-ball">
        <div className="gold-orb-melt" />
      </div>
    </div>
  )
}
