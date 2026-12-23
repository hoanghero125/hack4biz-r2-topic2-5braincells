import { describe, expect, it } from 'vitest'
import { pick } from './lookup'

describe('pick', () => {
  const table = { KNOWN: 'known' }

  it('returns the entry for a known key', () => {
    expect(pick(table, 'KNOWN', 'fallback')).toBe('known')
  })

  it('returns the fallback for an unknown key and for prototype names', () => {
    for (const key of ['NEW', '__proto__', 'toString', 'constructor']) {
      expect(pick(table, key, 'fallback')).toBe('fallback')
    }
  })
})
