import { AnimatePresence, motion } from 'framer-motion'
import { AlertTriangle, Bell, CheckCircle2, Info, OctagonAlert, TrendingUp, Zap } from 'lucide-react'
import { useEffect } from 'react'
import { notifText } from '@/lib/hooks'
import { cn } from '@/lib/format'
import { useLive, usePrefs, useToasts } from '@/lib/store'
import type { Toast } from '@/lib/store'

const ICONS: Record<Toast['level'], typeof Info> = {
  info: Info,
  success: CheckCircle2,
  warning: AlertTriangle,
  error: OctagonAlert,
  critical: OctagonAlert,
  trade: TrendingUp,
  signal: Zap,
}
const TONES: Record<Toast['level'], string> = {
  info: 'text-cyan',
  success: 'text-bull',
  warning: 'text-amber-400',
  error: 'text-bear',
  critical: 'text-bear',
  trade: 'text-bull',
  signal: 'text-violet',
}

let audio: AudioContext | null = null
function beep(level: Toast['level']) {
  try {
    audio ??= new AudioContext()
    const o = audio.createOscillator()
    const g = audio.createGain()
    const f = { critical: 330, error: 360, warning: 520, trade: 880, signal: 740, success: 990, info: 660 }[level]
    o.type = 'sine'
    o.frequency.value = f
    g.gain.setValueAtTime(0.0001, audio.currentTime)
    g.gain.exponentialRampToValueAtTime(0.08, audio.currentTime + 0.02)
    g.gain.exponentialRampToValueAtTime(0.0001, audio.currentTime + 0.25)
    o.connect(g).connect(audio.destination)
    o.start()
    o.stop(audio.currentTime + 0.26)
  } catch {
    /* autoplay policy — ignore */
  }
}

/** Turns live notifications into toasts (+ optional sound) and renders the toast stack. */
export function Toaster() {
  const toasts = useToasts((s) => s.toasts)
  const dismiss = useToasts((s) => s.dismiss)
  useEffect(
    () =>
      useLive.subscribe((s, prev) => {
        const n = s.lastNotification
        if (!n || n === prev.lastNotification) return
        const level = (['info', 'warning', 'error', 'critical', 'trade', 'signal'].includes(n.level) ? n.level : 'info') as Toast['level']
        useToasts.getState().push({ level, title: notifText(n) })
        if (usePrefs.getState().sounds && document.visibilityState === 'visible') beep(level)
      }),
    [],
  )

  return (
    <div className="pointer-events-none fixed inset-x-0 top-[max(0.75rem,env(safe-area-inset-top))] z-[70] flex flex-col items-center gap-2 px-3">
      <AnimatePresence initial={false}>
        {toasts.map((t) => {
          const Icon = ICONS[t.level] ?? Bell
          return (
            <motion.div
              key={t.id}
              layout
              initial={{ opacity: 0, y: -24, scale: 0.9 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -16, scale: 0.92 }}
              transition={{ type: 'spring', stiffness: 420, damping: 32 }}
              onClick={() => dismiss(t.id)}
              className="glass-strong pointer-events-auto flex w-full max-w-md cursor-pointer items-start gap-3 rounded-[22px] px-4 py-3"
              role="status"
            >
              <Icon className={cn('mt-0.5 size-5 shrink-0', TONES[t.level])} />
              <div className="min-w-0">
                <div className="text-sm leading-snug font-semibold">{t.title}</div>
                {t.body && <div className="text-muted text-xs">{t.body}</div>}
              </div>
            </motion.div>
          )
        })}
      </AnimatePresence>
    </div>
  )
}
