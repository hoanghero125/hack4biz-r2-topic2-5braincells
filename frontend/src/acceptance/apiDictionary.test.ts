// API AC-3 (exhaustiveness): every label code, blank reason, error code and role in the contract has its own
// non-generic text in both dictionaries. The lists are read from docs/api/openapi.json, not written here.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { en } from '../i18n/en'
import { vi } from '../i18n/vi'

const spec = JSON.parse(readFileSync(resolve(__dirname, '..', '..', '..', 'docs', 'api', 'openapi.json'), 'utf8')) as {
  components: { schemas: Record<string, { enum?: string[] }> }
}
const values = (name: string): string[] => {
  const list = spec.components.schemas[name]?.enum
  expect(list, `the contract has an enum ${name}`).toBeDefined()
  return list!
}
const dictionaries = { vi, en } as const
type Entry = { label: string; explanation: string }
const table = (lang: 'vi' | 'en', group: 'labels' | 'blankReasons') => dictionaries[lang].orders[group] as Record<string, Entry>
const errors = (lang: 'vi' | 'en') => dictionaries[lang].common.errors as Record<string, string>
const roles = (lang: 'vi' | 'en') => dictionaries[lang].common.roles as Record<string, string>

describe('API AC-3 the contract lists are read from the contract', () => {
  it('API AC-3 the enums the tests rely on are present and not empty', () => {
    expect(values('LabelCode')).toEqual(expect.arrayContaining(['ASSUMED_CARD_RAIL', 'PROJECTION', 'REPORTING_CONVENTION']))
    expect(values('BlankReason')).toEqual(expect.arrayContaining(['NO_CAPTURE', 'NO_PAYMENT', 'AWAITING_DELIVERY']))
    expect(values('ErrorCode')).toContain('METHOD_NOT_ALLOWED')
  })
})

for (const lang of ['vi', 'en'] as const) {
  describe(`API AC-3 dictionary exhaustiveness (${lang})`, () => {
    it(`API AC-3 every label code has its own label and explanation, different from the generic one (${lang})`, () => {
      const generic = dictionaries[lang].orders.unknownLabel
      const seen = new Set<string>()
      for (const code of values('LabelCode')) {
        const entry = table(lang, 'labels')[code]
        expect(entry, `${code} has an entry`).toBeDefined()
        expect(entry!.label.trim(), code).not.toBe('')
        expect(entry!.explanation.trim(), code).not.toBe('')
        expect(entry!.label, code).not.toBe(generic.label)
        expect(entry!.explanation, code).not.toBe(generic.explanation)
        expect(seen.has(entry!.label), `${code} label is unique`).toBe(false)
        seen.add(entry!.label)
      }
    })

    it(`API AC-3 every blank reason has its own label and explanation, different from the generic one (${lang})`, () => {
      const generic = dictionaries[lang].orders.unknownBlankReason
      const seen = new Set<string>()
      for (const code of values('BlankReason')) {
        const entry = table(lang, 'blankReasons')[code]
        expect(entry, `${code} has an entry`).toBeDefined()
        expect(entry!.label.trim(), code).not.toBe('')
        expect(entry!.explanation.trim(), code).not.toBe('')
        expect(entry!.label, code).not.toBe(generic.label)
        expect(seen.has(entry!.label), `${code} label is unique`).toBe(false)
        seen.add(entry!.label)
      }
    })

    it(`API AC-3 every error code has its own text, and only INTERNAL has the generic one (${lang})`, () => {
      const map = errors(lang)
      const generic = map.INTERNAL
      const seen = new Set<string>()
      for (const code of values('ErrorCode')) {
        const text = map[code]
        expect(text, `${code} has a text`).toBeTruthy()
        if (code !== 'INTERNAL') expect(text, `${code} is not the generic text`).not.toBe(generic)
        expect(seen.has(text!), `${code} text is unique`).toBe(false)
        seen.add(text!)
      }
    })

    it(`API AC-3 every user role in the contract has a name (${lang})`, () => {
      for (const role of values('UserRole')) expect(roles(lang)[role], role).toBeTruthy()
    })
  })
}

describe('API AC-3 the two languages differ', () => {
  it('API AC-3 each new label, blank reason and error code reads differently in Vietnamese and English', () => {
    for (const code of values('LabelCode')) {
      expect(table('vi', 'labels')[code]!.label).not.toBe(table('en', 'labels')[code]!.label)
      expect(table('vi', 'labels')[code]!.explanation).not.toBe(table('en', 'labels')[code]!.explanation)
    }
    for (const code of values('BlankReason')) {
      expect(table('vi', 'blankReasons')[code]!.explanation).not.toBe(table('en', 'blankReasons')[code]!.explanation)
    }
    for (const code of values('ErrorCode')) expect(errors('vi')[code]).not.toBe(errors('en')[code])
  })

  it('API AC-3 PROJECTION and REPORTING_CONVENTION do not borrow the assumed-rail text', () => {
    for (const lang of ['vi', 'en'] as const) {
      const rail = table(lang, 'labels').ASSUMED_CARD_RAIL!
      for (const code of ['PROJECTION', 'REPORTING_CONVENTION']) {
        expect(table(lang, 'labels')[code]!.explanation).not.toBe(rail.explanation)
      }
    }
  })
})
