import { describe, expect, it } from 'vitest'
import en from '@/i18n/en.json'
import ru from '@/i18n/ru.json'
import uz from '@/i18n/uz.json'

type Tree = { [k: string]: string | string[] | Tree }

function keys(t: Tree, prefix = ''): string[] {
  return Object.entries(t).flatMap(([k, v]) =>
    typeof v === 'object' && !Array.isArray(v) ? keys(v, `${prefix}${k}.`) : [`${prefix}${k}`],
  )
}

function placeholders(s: string): string[] {
  return [...s.matchAll(/{{\s*(\w+)\s*}}/g)].map((m) => m[1]).sort()
}

function get(t: Tree, path: string): unknown {
  return path.split('.').reduce<unknown>((o, k) => (o as Tree)[k], t)
}

describe('translations', () => {
  const base = keys(en as Tree).sort()

  it.each([
    ['uz', uz],
    ['ru', ru],
  ])('%s has exactly the same keys as en', (_, tree) => {
    expect(keys(tree as Tree).sort()).toEqual(base)
  })

  it.each([
    ['uz', uz],
    ['ru', ru],
  ])('%s keeps every {{placeholder}} of en', (_, tree) => {
    for (const k of base) {
      const a = get(en as Tree, k)
      const b = get(tree as Tree, k)
      if (typeof a === 'string') expect([k, placeholders(b as string)]).toEqual([k, placeholders(a)])
      else expect(Array.isArray(b)).toBe(true)
    }
  })

  it('never promises profit', () => {
    const all = JSON.stringify([en, ru, uz]).toLowerCase()
    for (const bad of ['guaranteed profit', 'гарантированная прибыль', 'kafolatlangan foyda', 'risk-free', 'без риска']) {
      expect(all).not.toContain(bad)
    }
  })
})
