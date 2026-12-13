import { motion, useAnimationControls } from 'framer-motion'
import type { ReactNode } from 'react'
import { useRef, useState } from 'react'
import { cn } from '@/lib/format'

/**
 * Press-and-hold to confirm (used for the kill switch): prevents accidental taps but is still
 * one continuous gesture — no dialogs to get in the way during an emergency.
 */
export function HoldButton({
  onConfirm,
  children,
  holdMs = 1200,
  className,
  disabled,
}: {
  onConfirm: () => void
  children: ReactNode
  holdMs?: number
  className?: string
  disabled?: boolean
}) {
  const controls = useAnimationControls()
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const [holding, setHolding] = useState(false)

  const start = () => {
    if (disabled) return
    setHolding(true)
    void controls.start({ scaleX: 1, transition: { duration: holdMs / 1000, ease: 'linear' } })
    timer.current = setTimeout(() => {
      setHolding(false)
      void controls.start({ scaleX: 0, transition: { duration: 0.2 } })
      navigator.vibrate?.(60)
      onConfirm()
    }, holdMs)
  }
  const cancel = () => {
    if (timer.current) clearTimeout(timer.current)
    timer.current = null
    setHolding(false)
    void controls.start({ scaleX: 0, transition: { duration: 0.25 } })
  }

  return (
    <motion.button
      type="button"
      disabled={disabled}
      onPointerDown={start}
      onPointerUp={cancel}
      onPointerLeave={cancel}
      onPointerCancel={cancel}
      onKeyDown={(e) => {
        if ((e.key === 'Enter' || e.key === ' ') && !e.repeat) start()
      }}
      onKeyUp={cancel}
      onContextMenu={(e) => e.preventDefault()}
      animate={{ scale: holding ? 0.97 : 1 }}
      className={cn(
        'relative isolate h-14 w-full overflow-hidden rounded-2xl bg-bear font-bold tracking-tight text-white shadow-[0_10px_30px_-10px_rgba(239,83,80,0.8)] select-none disabled:opacity-50',
        className,
      )}
    >
      <motion.span
        aria-hidden
        className="absolute inset-0 -z-10 origin-left bg-[#b71c1c]"
        initial={{ scaleX: 0 }}
        animate={controls}
      />
      <span className="flex items-center justify-center gap-2">{children}</span>
    </motion.button>
  )
}
