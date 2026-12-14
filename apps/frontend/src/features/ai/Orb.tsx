import { cn } from '@/lib/format'

/** The AI's "face": a slowly turning gradient orb (spins while trading, dims when off). */
export function AiOrb({ size = 72, live = false, idle = false }: { size?: number; live?: boolean; idle?: boolean }) {
  return <div className={cn('ai-orb shrink-0', live && 'is-live', idle && 'is-idle')} style={{ width: size, height: size }} aria-hidden />
}
