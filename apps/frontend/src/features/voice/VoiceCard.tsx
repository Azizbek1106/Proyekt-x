import { ArrowUp, Mic, Square } from 'lucide-react'
import { useId, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { useLangText, useSymbols } from '@/lib/hooks'
import { Card } from '@/ui/Card'
import { parseCommand } from './command'
import { GoldOrb } from './GoldOrb'
import { useSpeech } from './useSpeech'

/** Say or type what to open. It only opens pages: it never trades and never changes the AI mode. */
export function VoiceCard() {
  const { t } = useTranslation()
  const nav = useNavigate()
  const { data } = useSymbols()
  const [text, setText] = useState('')
  const [missed, setMissed] = useState(false)
  const speech = useSpeech(useLangText(), submit)
  const hintId = useId()

  const symbols = data?.map((s) => s.symbol) ?? []
  const typed = text.trim()
  // a line that was just not understood is not worth sending again: offer the microphone until it is edited
  const action = speech.listening ? 'stop' : (typed && !missed) || !speech.supported ? 'send' : 'mic'
  const problem = missed ? 'notUnderstood' : !typed && speech.supported ? speech.error : null
  const examples = [...symbols.slice(0, 1).map((symbol) => t('voice.exChart', { symbol })), t('voice.exHistory'), t('voice.exAnalysis')]

  function submit(said: string) {
    if (!said.trim()) return
    const cmd = parseCommand(said, symbols)
    if (cmd) {
      window.scrollTo(0, 0) // this card sits low on Home; the page it opens starts at its top
      return void nav(cmd.path)
    }
    setText(said) // keep what was heard, so it can be corrected by hand
    setMissed(true)
  }

  function listen() {
    setText('')
    setMissed(false)
    speech.start()
  }

  return (
    <Card className="oltin-obsidian overflow-hidden md:col-span-2">
      <div className="mx-auto flex max-w-xl flex-col items-center pt-4">
        <GoldOrb state={speech.listening ? 'listening' : 'idle'} />
        <h3 className="mt-7 text-lg font-semibold tracking-tight">{t('voice.title')}</h3>

        <form
          className="liquid-glass mt-4 flex h-14 w-full items-center gap-2 rounded-full pr-1.5 pl-5"
          onSubmit={(e) => {
            e.preventDefault()
            submit(text)
          }}
        >
          {speech.listening ? (
            <div className="flex min-w-0 flex-1 items-center gap-3">
              <span className="voice-bars shrink-0" aria-hidden>
                <i />
                <i />
                <i />
                <i />
              </span>
              <span className="truncate text-base">{speech.interim || t('voice.listening')}</span>
            </div>
          ) : (
            <input
              value={text}
              onChange={(e) => {
                setText(e.target.value)
                setMissed(false)
              }}
              placeholder={t('voice.placeholder')}
              aria-label={t('voice.title')}
              aria-describedby={hintId}
              enterKeyHint="go"
              autoComplete="off"
              className="h-full min-w-0 flex-1 bg-transparent text-base placeholder:text-[var(--fg-muted)]"
            />
          )}
          <button
            type={action === 'send' ? 'submit' : 'button'}
            onClick={action === 'mic' ? listen : action === 'stop' ? speech.stop : undefined}
            disabled={action === 'send' && !typed}
            aria-label={t(`voice.${action}`)}
            title={t(`voice.${action}`)}
            className="btn-3d bg-accent grid size-11 shrink-0 place-items-center rounded-full text-[var(--accent-ink)] transition-opacity duration-150 [--btn-glow:rgba(227,181,101,0.55)] disabled:opacity-45"
          >
            {action === 'mic' ? <Mic className="size-5" /> : action === 'stop' ? <Square className="size-4 fill-current" /> : <ArrowUp className="size-5" />}
          </button>
        </form>

        <p id={hintId} aria-live="polite" className="text-muted mt-2 min-h-5 text-center text-[13px] leading-5">
          {problem && t(`voice.${problem}`)}
        </p>

        <div className="flex flex-wrap justify-center gap-x-2">
          {examples.map((example) => (
            <button key={example} onClick={() => submit(example)} className="group flex h-11 items-center rounded-full">
              <span className="bg-sunken text-muted flex h-8 items-center rounded-full border border-[var(--border)] px-3 text-xs font-medium transition-colors duration-150 group-hover:text-[var(--fg)]">
                {example}
              </span>
            </button>
          ))}
        </div>
      </div>
    </Card>
  )
}
