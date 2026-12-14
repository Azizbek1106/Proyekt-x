import { useQuery } from '@tanstack/react-query'
import { Check, Circle, FlaskConical, Landmark, Lock, Wallet } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { get } from '@/lib/api'
import { cn, fmtMoney } from '@/lib/format'
import { useLive } from '@/lib/store'
import { Card, CardHeader } from '@/ui/Card'
import { Skeleton } from '@/ui/controls'

interface AccountSetup {
  demo_mode: boolean
  on_device: boolean
  broker: string
  broker_demo: boolean
  connected: boolean
  testnet: boolean | null
  paper_start_balance: string
  steps: { id: 'server' | 'broker' | 'keys' | 'connected' | 'twofa' | 'real'; done: boolean }[]
  real_ready: boolean
}

/** Demo vs real: what the demo account is and, step by step, what real trading still needs.
 *  Read-only on purpose — real mode is switched on only by the owner editing `.env` (safety rule 2). */
export function AccountCard() {
  const { t } = useTranslation()
  const account = useLive((s) => s.account)
  const q = useQuery({ queryKey: ['account-setup'], queryFn: () => get<AccountSetup>('/bot/account-setup'), staleTime: 30_000 })
  const d = q.data
  const done = d?.steps.filter((s) => s.done).length ?? 0

  return (
    <Card id="account">
      <CardHeader icon={<Wallet className="size-4" />} title={t('acct.title')} />
      {!d ? (
        <Skeleton className="h-48" />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-2.5">
            <div className={cn('rounded-2xl p-3 ring-1', d.demo_mode ? 'bg-grad-soft ring-accent/40' : 'bg-sunken ring-transparent')}>
              <div className="flex items-center justify-between">
                <FlaskConical className="text-accent size-5" />
                {d.demo_mode && <span className="bg-grad rounded-full px-2 py-0.5 text-[10px] font-bold text-white">{t('acct.active')}</span>}
              </div>
              <div className="mt-2 font-semibold">{t('acct.demo')}</div>
              <div className="text-muted text-[11px] leading-snug">
                {t('acct.demoLine', { amount: fmtMoney(account?.equity ?? d.paper_start_balance, account?.currency || 'USD') })}
              </div>
            </div>
            <div className={cn('rounded-2xl p-3 ring-1', !d.demo_mode ? 'bg-bear/10 ring-bear/40' : 'bg-sunken ring-transparent')}>
              <div className="flex items-center justify-between">
                <Landmark className={cn('size-5', d.demo_mode ? 'text-muted' : 'text-bear')} />
                {d.demo_mode ? <Lock className="text-muted size-4" /> : <span className="bg-bear rounded-full px-2 py-0.5 text-[10px] font-bold text-white">{t('acct.active')}</span>}
              </div>
              <div className="mt-2 font-semibold">{t('acct.real')}</div>
              <div className="text-muted text-[11px] leading-snug">{d.demo_mode ? t('acct.realProgress', { done, total: d.steps.length }) : t('acct.realLine', { broker: d.broker })}</div>
            </div>
          </div>

          <p className="text-muted mt-3 text-xs">{d.on_device ? t('acct.deviceNote') : t('acct.demoNote')}</p>

          <div className="mt-4 text-sm font-semibold">{t('acct.stepsTitle')}</div>
          <ol className="mt-2 space-y-2.5">
            {d.steps.map((s, i) => (
              <li key={s.id} className="flex gap-3">
                <span className={cn('mt-0.5 grid size-5 shrink-0 place-items-center rounded-full', s.done ? 'bg-bull text-white' : 'text-muted ring-1 ring-[var(--border)]')}>
                  {s.done ? <Check className="size-3.5" strokeWidth={3} /> : <Circle className="size-2 fill-current opacity-0" />}
                </span>
                <div className="min-w-0">
                  <div className={cn('text-sm font-medium', s.done && 'text-muted line-through decoration-1')}>
                    {i + 1}. {t(`acct.step.${s.id}`)}
                  </div>
                  {!s.done && <div className="text-muted text-[11px] leading-snug">{t(`acct.how.${s.id}`)}</div>}
                </div>
              </li>
            ))}
          </ol>
          <p className="text-muted border-hairline mt-4 border-t pt-3 text-[11px]">{t('acct.safety')}</p>
        </>
      )}
    </Card>
  )
}
