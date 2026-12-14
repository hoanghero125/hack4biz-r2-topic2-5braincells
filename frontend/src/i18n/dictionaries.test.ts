import { describe, expect, it } from 'vitest'
import { dictionaries, interpolate } from '.'

function keyPaths(value: unknown, prefix = ''): string[] {
  if (typeof value !== 'object' || value === null) return [prefix]
  return Object.entries(value).flatMap(([key, child]) =>
    keyPaths(child, prefix ? `${prefix}.${key}` : key),
  )
}

function placeholders(text: string): string[] {
  return [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1] as string).sort()
}

function entries(value: unknown, prefix = ''): [string, string][] {
  if (typeof value === 'string') return [[prefix, value]]
  if (typeof value !== 'object' || value === null) return []
  return Object.entries(value).flatMap(([key, child]) =>
    entries(child, prefix ? `${prefix}.${key}` : key),
  )
}

describe('dictionaries', () => {
  it('have the same keys in Vietnamese and English', () => {
    expect(keyPaths(dictionaries.en).sort()).toEqual(keyPaths(dictionaries.vi).sort())
  })

  it('use the same placeholders in both languages', () => {
    const en = new Map(entries(dictionaries.en))
    for (const [path, text] of entries(dictionaries.vi)) {
      expect(placeholders(en.get(path) ?? ''), path).toEqual(placeholders(text))
    }
  })

  it('have no empty strings', () => {
    for (const lang of ['vi', 'en'] as const) {
      for (const [path, text] of entries(dictionaries[lang])) {
        expect(text.length, `${lang}.${path}`).toBeGreaterThan(0)
      }
    }
  })
})

describe('interpolate', () => {
  it('fills named placeholders and leaves unknown ones', () => {
    expect(interpolate('Trang {page} trên {total}', { page: 2, total: 5 })).toBe('Trang 2 trên 5')
    expect(interpolate('{a} {b}', { a: 'x' })).toBe('x {b}')
  })
})
