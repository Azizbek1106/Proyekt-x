import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { SpeechState } from '@/features/voice/useSpeech'
import { VoiceCard } from '@/features/voice/VoiceCard'
import i18n from '@/i18n'

const mock = vi.hoisted(() => ({
  speech: {} as SpeechState,
  hear: (_: string) => {},
  symbols: [] as { symbol: string }[],
}))

vi.mock('@/features/voice/useSpeech', () => ({
  useSpeech: (_: string, onFinal: (text: string) => void) => {
    mock.hear = onFinal
    return mock.speech
  },
}))
vi.mock('@/lib/hooks', () => ({
  useSymbols: () => ({ data: mock.symbols }),
  useLangText: () => 'en',
}))

const Path = () => <output data-testid="path">{useLocation().pathname}</output>
const show = () =>
  render(
    <MemoryRouter>
      <VoiceCard />
      <Path />
    </MemoryRouter>,
  )
const path = () => screen.getByTestId('path').textContent
const type = (value: string) => {
  fireEvent.change(screen.getByRole('textbox'), { target: { value } })
  fireEvent.click(screen.getByRole('button', { name: 'Open' }))
}

beforeEach(async () => {
  mock.speech = {
    supported: true,
    listening: false,
    interim: '',
    error: null,
    start: vi.fn(),
    stop: vi.fn(),
  }
  mock.symbols = [{ symbol: 'EURUSD' }, { symbol: 'XAUUSD' }]
  await i18n.changeLanguage('en')
})
afterEach(cleanup)

describe('VoiceCard', () => {
  it('opens the page of a typed command', () => {
    show()
    type('gold chart')
    expect(path()).toBe('/chart/XAUUSD')
  })

  it('shows a hint and stays when the line is not understood', () => {
    show()
    type('hello there')
    expect(screen.getByText(/did not get that/)).toBeTruthy()
    expect(path()).toBe('/')
    // the microphone is offered again, and editing the line clears the hint
    expect(screen.getByRole('button', { name: 'Speak' })).toBeTruthy()
    fireEvent.change(screen.getByRole('textbox'), {
      target: { value: 'hello' },
    })
    expect(screen.queryByText(/did not get that/)).toBeNull()
  })

  it('opens the page of a spoken command', () => {
    show()
    fireEvent.click(screen.getByRole('button', { name: 'Speak' }))
    expect(mock.speech.start).toHaveBeenCalledOnce()
    act(() => mock.hear('show my trade history'))
    expect(path()).toBe('/history')
  })

  it('shows what it hears and can be stopped', () => {
    mock.speech = { ...mock.speech, listening: true, interim: 'gold ch' }
    show()
    expect(screen.getByText('gold ch')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Stop listening' }))
    expect(mock.speech.stop).toHaveBeenCalledOnce()
  })

  it('explains a blocked microphone', () => {
    mock.speech = { ...mock.speech, error: 'denied' }
    show()
    expect(screen.getByText(/No microphone access/)).toBeTruthy()
  })

  it('is typing only when speech is not supported', () => {
    mock.speech = { ...mock.speech, supported: false, error: 'failed' }
    show()
    expect(screen.queryByRole('button', { name: 'Speak' })).toBeNull()
    expect(screen.queryByText(/recognition failed/)).toBeNull()
    type('settings')
    expect(path()).toBe('/settings')
  })

  it('has no market example while the market list is empty', () => {
    mock.symbols = []
    show()
    expect(screen.queryByRole('button', { name: /chart/ })).toBeNull()
  })

  it.each(['uz', 'ru', 'en'])('understands its own examples in %s', async (lang) => {
    await i18n.changeLanguage(lang)
    const opened = [
      ['exChart', '/chart/EURUSD'],
      ['exHistory', '/history'],
      ['exAnalysis', '/ai'],
    ]
    for (const [key, to] of opened) {
      show()
      fireEvent.click(
        screen.getByRole('button', {
          name: i18n.t(`voice.${key}`, { symbol: 'EURUSD' }),
        }),
      )
      expect(path()).toBe(to)
      cleanup()
    }
  })
})
