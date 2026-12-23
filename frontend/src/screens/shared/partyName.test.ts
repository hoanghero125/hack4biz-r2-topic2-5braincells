import { describe, expect, test } from 'vitest'
import { en } from '../../i18n/en'
import { vi } from '../../i18n/vi'
import { partyName } from './partyName'

describe('the provider table names every row', () => {
  test.each([['vi', vi], ['en', en]] as const)('%s: orders without a payment, or with several providers, read as words and not as a code', (_, t) => {
    for (const code of ['NO_PAYMENT', 'SEVERAL_PROVIDERS']) {
      expect(partyName(t, code)).not.toBe(code)
      expect(partyName(t, code)).not.toMatch(/_/)
    }
  })
})
