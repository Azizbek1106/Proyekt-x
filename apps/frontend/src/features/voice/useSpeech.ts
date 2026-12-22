import { useCallback, useEffect, useRef, useState } from 'react'

export type SpeechState = {
  supported: boolean
  listening: boolean
  interim: string
  error: 'denied' | 'nospeech' | 'failed' | null
  start: () => void
  stop: () => void
}

// The Web Speech API is not in TypeScript's DOM types; only what is used here is described.
type Recognition = {
  lang: string
  interimResults: boolean
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null
  onerror: ((e: { error: string }) => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
  abort: () => void
}
type RecognitionClass = new () => Recognition

const LOCALE = { uz: 'uz-UZ', ru: 'ru-RU', en: 'en-US' }

const recognitionClass = () => {
  const w = window as unknown as { SpeechRecognition?: RecognitionClass; webkitSpeechRecognition?: RecognitionClass }
  return w.SpeechRecognition ?? w.webkitSpeechRecognition
}

/**
 * One spoken phrase → text, using the browser's own recognition. This app keeps no audio, but the browser may use its
 * vendor's cloud for recognition (Chrome does).
 */
export function useSpeech(lang: 'uz' | 'ru' | 'en', onFinal: (text: string) => void): SpeechState {
  const [listening, setListening] = useState(false)
  const [interim, setInterim] = useState('')
  const [error, setError] = useState<SpeechState['error']>(null)
  const active = useRef<Recognition | null>(null)
  const done = useRef(onFinal)
  useEffect(() => {
    done.current = onFinal
  })
  useEffect(() => () => active.current?.abort(), [])

  const start = useCallback(() => {
    const Recognition = recognitionClass()
    if (!Recognition || active.current) return
    const rec = new Recognition()
    rec.lang = LOCALE[lang]
    rec.interimResults = true
    rec.onresult = (e) => {
      const last = e.results[e.results.length - 1]
      setInterim(last[0].transcript)
      if (last.isFinal) done.current(last[0].transcript)
    }
    rec.onerror = (e) => {
      if (e.error === 'aborted') return
      const denied = e.error === 'not-allowed' || e.error === 'service-not-allowed'
      setError(denied ? 'denied' : e.error === 'no-speech' ? 'nospeech' : 'failed')
    }
    rec.onend = () => {
      active.current = null
      setListening(false)
      setInterim('')
    }
    active.current = rec
    setError(null)
    setInterim('')
    setListening(true)
    try {
      rec.start()
    } catch {
      active.current = null
      setListening(false)
      setError('failed')
    }
  }, [lang])

  const stop = useCallback(() => active.current?.stop(), [])

  return { supported: Boolean(recognitionClass()), listening, interim, error, start, stop }
}
