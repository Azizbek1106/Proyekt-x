import { useQuery, useQueryClient } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { Component, lazy, Suspense, useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { DeviceGate } from '@/features/device/DeviceGate'
import i18n from '@/i18n'
import { get } from '@/lib/api'
import { initNative, setNativeTheme } from '@/lib/native'
import { isDeviceMode, needsServer } from '@/lib/server'
import { useAuth, useLive, usePrefs } from '@/lib/store'
import type { BotStatus, User } from '@/lib/types'
import { live } from '@/lib/ws'
import { Button, Skeleton } from '@/ui/controls'
import { Shell } from '@/ui/Shell'
import { StepUpModal } from '@/ui/StepUpModal'
import { Toaster } from '@/ui/Toaster'

const LoginPage = lazy(() => import('@/features/auth/LoginPage'))
const ConnectPage = lazy(() => import('@/features/connect/ConnectPage'))
const DashboardPage = lazy(() => import('@/features/dashboard/DashboardPage'))
const ChartPage = lazy(() => import('@/features/chart/ChartPage'))
const BotPage = lazy(() => import('@/features/bot/BotPage'))
const HistoryPage = lazy(() => import('@/features/history/HistoryPage'))
const AiPage = lazy(() => import('@/features/ai/AiPage'))
const SettingsPage = lazy(() => import('@/features/settings/SettingsPage'))

class ErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null }
  static getDerivedStateFromError(error: Error) {
    return { error }
  }
  render() {
    if (this.state.error)
      return (
        <div className="surface mx-auto mt-10 max-w-md rounded-2xl p-6 text-center">
          <p className="mb-1 font-semibold">{i18n.t('app.error')}</p>
          <p className="text-muted mb-4 font-mono text-xs break-all">{this.state.error.message}</p>
          <Button variant="primary" onClick={() => this.setState({ error: null })}>
            {i18n.t('app.retry')}
          </Button>
        </div>
      )
    return this.props.children
  }
}

function PageFallback() {
  return (
    <div className="space-y-4">
      <Skeleton className="h-10 w-56" />
      <div className="grid gap-4 md:grid-cols-3">
        <Skeleton className="h-40" />
        <Skeleton className="h-40" />
        <Skeleton className="h-40" />
      </div>
    </div>
  )
}

function RequireAuth({ children }: { children: ReactNode }) {
  const user = useAuth((s) => s.user)
  const loc = useLocation()
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname }} />
  return <>{children}</>
}

function useSessionSync() {
  const user = useAuth((s) => s.user)
  const qc = useQueryClient()
  const me = useQuery({
    queryKey: ['me', user?.id],
    queryFn: () => get<User>('/auth/me'),
    enabled: Boolean(user),
    staleTime: 60_000,
  })
  useEffect(() => {
    if (me.data) useAuth.getState().setUser(me.data)
  }, [me.data])
  // REST fallback for the live snapshot (WS normally pushes it; this covers slow/blocked sockets)
  const ws = useLive((s) => s.wsState)
  const status = useQuery({
    queryKey: ['bot-status', user?.id],
    queryFn: () => get<BotStatus>('/bot/status'),
    enabled: Boolean(user),
    refetchInterval: ws === 'open' ? false : 10_000,
  })
  useEffect(() => {
    const d = status.data
    if (!d) return
    const live = useLive.getState()
    if (!live.bot) live.apply('bot', d)
    if (!live.account && d.account) live.apply('account', d.account)
    if (live.positions.length === 0 && d.positions) live.apply('positions', d.positions)
  }, [status.data])
  // a closed trade changes history, stats and coach
  useEffect(
    () =>
      useLive.subscribe((s, prev) => {
        if (s.tradeVersion !== prev.tradeVersion) {
          void qc.invalidateQueries({ queryKey: ['trades'] })
          void qc.invalidateQueries({ queryKey: ['stats'] })
          void qc.invalidateQueries({ queryKey: ['coach'] })
        }
      }),
    [qc],
  )
}

export default function App() {
  const theme = usePrefs((s) => s.theme)
  const user = useAuth((s) => s.user)
  const { i18n: inst } = useTranslation()

  useEffect(() => {
    const root = document.documentElement
    root.classList.toggle('dark', theme === 'dark')
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', theme === 'dark' ? '#000000' : '#f4f5fb')
    void setNativeTheme(theme)
  }, [theme])

  useEffect(() => {
    void initNative()
  }, [])

  useEffect(() => {
    // the Android app connects only once it knows the server; device mode starts it after boot (DeviceGate)
    if (!needsServer() && !isDeviceMode()) live.start()
  }, [])

  useEffect(() => {
    // first sign-in on a device: adopt the profile language
    if (user && !localStorage.getItem('str.lang')) void inst.changeLanguage(user.language)
  }, [user, inst])

  useSessionSync()

  if (needsServer())
    return (
      <Routes>
        <Route
          path="/connect"
          element={
            <Suspense fallback={null}>
              <ConnectPage />
            </Suspense>
          }
        />
        <Route path="*" element={<Navigate to="/connect" replace />} />
      </Routes>
    )

  const app = (
    <>
      <Toaster />
      <StepUpModal />
      <Routes>
        <Route
          path="/connect"
          element={
            <Suspense fallback={null}>
              <ConnectPage />
            </Suspense>
          }
        />
        <Route
          path="/login"
          element={
            user ? (
              <Navigate to="/" replace />
            ) : (
              <Suspense fallback={null}>
                <LoginPage />
              </Suspense>
            )
          }
        />
        <Route
          path="*"
          element={
            <Shell>
              <ErrorBoundary>
                <Suspense fallback={<PageFallback />}>
                  <Routes>
                    <Route path="/" element={<RequireAuth><DashboardPage /></RequireAuth>} />
                    <Route path="/chart" element={<ChartPage />} />
                    <Route path="/chart/:symbol" element={<ChartPage />} />
                    <Route path="/bot" element={<RequireAuth><BotPage /></RequireAuth>} />
                    <Route path="/history" element={<RequireAuth><HistoryPage /></RequireAuth>} />
                    <Route path="/ai" element={<RequireAuth><AiPage /></RequireAuth>} />
                    <Route path="/lab" element={<Navigate to="/ai" replace />} />
                    <Route path="/settings" element={<RequireAuth><SettingsPage /></RequireAuth>} />
                    <Route path="*" element={<Navigate to="/" replace />} />
                  </Routes>
                </Suspense>
              </ErrorBoundary>
            </Shell>
          }
        />
      </Routes>
    </>
  )
  return isDeviceMode() ? <DeviceGate>{app}</DeviceGate> : app
}
