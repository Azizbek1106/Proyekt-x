import { useQuery } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import i18n from '@/i18n'
import { ApiError, get } from './api'
import { digitsFromTick } from './format'
import { useAuth } from './store'
import type { Notification, SymbolSpec } from './types'

export function errorText(e: unknown): string {
  if (e instanceof ApiError) {
    const key = `errors.${e.code}`
    return i18n.exists(key) ? i18n.t(key, e.params as Record<string, string>) : i18n.t('errors.unknown', { code: e.code })
  }
  return i18n.t('app.error')
}

export function notifText(n: Pick<Notification, 'code' | 'params'>): string {
  const p: Record<string, unknown> = { ...n.params }
  if (typeof p.side === 'string') p.side = i18n.t(`order.${p.side}`)
  if (typeof p.mode === 'string') p.mode = i18n.t(`mode.${p.mode}`)
  if (typeof p.reason === 'string' && i18n.exists(`history.closeReason.${p.reason}`))
    p.reason = i18n.t(`history.closeReason.${p.reason}`)
  if (typeof p.code === 'string' && i18n.exists(`errors.${p.code}`)) p.code = i18n.t(`errors.${p.code}`)
  const key = `notif.${n.code}`
  return i18n.exists(key) ? i18n.t(key, p) : n.code.replace(/_/g, ' ')
}

export function useSymbols() {
  return useQuery({
    queryKey: ['symbols'],
    queryFn: () => get<SymbolSpec[]>('/market/symbols'),
    staleTime: 60_000,
  })
}

export function useDigits(symbol: string | null | undefined): number {
  const { data } = useSymbols()
  const spec = data?.find((s) => s.symbol === symbol)
  return spec ? digitsFromTick(spec.tick_size, spec.digits) : 5
}

export function useIsTrader(): boolean {
  const role = useAuth((s) => s.user?.role)
  return role === 'admin' || role === 'trader'
}

export function useLangText() {
  const { i18n: inst } = useTranslation()
  const lang = (['uz', 'ru', 'en'].includes(inst.language) ? inst.language : 'en') as 'uz' | 'ru' | 'en'
  return lang
}

/** Returns 'up' | 'down' | null for a short moment after the value changes. */
export function useFlash(value: number | null | undefined): 'up' | 'down' | null {
  const prev = useRef<number | null | undefined>(value)
  const [dir, setDir] = useState<'up' | 'down' | null>(null)
  useEffect(() => {
    if (value === null || value === undefined || prev.current === null || prev.current === undefined) {
      prev.current = value
      return
    }
    if (value !== prev.current) {
      setDir(value > prev.current ? 'up' : 'down')
      prev.current = value
      const t = setTimeout(() => setDir(null), 650)
      return () => clearTimeout(t)
    }
  }, [value])
  return dir
}

export function useNow(intervalMs = 1000): number {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), intervalMs)
    return () => clearInterval(t)
  }, [intervalMs])
  return now
}

export function useMediaQuery(q: string): boolean {
  const [m, setM] = useState(() => window.matchMedia(q).matches)
  useEffect(() => {
    const mq = window.matchMedia(q)
    const on = () => setM(mq.matches)
    mq.addEventListener('change', on)
    return () => mq.removeEventListener('change', on)
  }, [q])
  return m
}
