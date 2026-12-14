// API AC-6: dates never throw. The formatter returns the dash for a missing or invalid value,
// and the banner cannot replace the app on a bad value.
import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { formatDate } from '../format'
import { LanguageProvider } from '../i18n'
import { en } from '../i18n/en'
import { vi } from '../i18n/vi'
import { AiBanner } from '../layout/AiBanner'

const DASH = vi.common.emptyValue
// The formatter is called with values the contract allows to be missing; the cast keeps these calls
// compiling whether or not the parameter type admits them.
const fmt = formatDate as (value: unknown) => string

describe('API AC-6 formatDate', () => {
  it('API AC-6 the dash is the same character in both languages', () => {
    expect(en.common.emptyValue).toBe(DASH)
  })

  const missing: [string, unknown][] = [
    ['null', null],
    ['undefined', undefined],
    ['an empty string', ''],
    ['whitespace', '   '],
  ]
  for (const [name, value] of missing) {
    it(`API AC-6 returns the dash for ${name} and does not throw`, () => {
      expect(() => fmt(value)).not.toThrow()
      expect(fmt(value)).toBe(DASH)
    })
  }

  const invalid = ['not a date', 'abc', '2026-13-45', '2026-02-30', '2026-00-10', '12', '--', '2026-1']
  for (const value of invalid) {
    it(`API AC-6 returns the dash for the invalid date "${value}" and does not throw`, () => {
      expect(() => fmt(value)).not.toThrow()
      expect(fmt(value)).toBe(DASH)
    })
  }

  it('API AC-6 does not throw for a number or an object either', () => {
    expect(() => fmt(12345)).not.toThrow()
    expect(() => fmt({})).not.toThrow()
    expect(fmt(12345)).toBe(DASH)
  })

  it('API AC-6 a valid date is still dd/MM/yyyy', () => {
    expect(fmt('2026-12-10')).toBe('10/12/2026')
    expect(fmt('2024-02-29')).toBe('29/02/2024')
  })
})

function renderBanner(meta: unknown) {
  return render(
    <LanguageProvider initialLanguage="vi">
      <AiBanner meta={meta as never} />
    </LanguageProvider>,
  )
}
const base = { dataSource: 'SAMPLE', aiAvailable: false, model: null, promptVersion: 'p', rulesVersion: 'r', runId: 'x', dataChecksum: null, commit: null }

describe('API AC-6 the AI banner', () => {
  for (const [name, cutoffDate] of [
    ['missing', undefined],
    ['null', null],
    ['empty', ''],
    ['invalid', 'garbage'],
  ] as const) {
    it(`API AC-6 renders when the cutoff date is ${name}, with the availability text`, () => {
      const meta = cutoffDate === undefined ? base : { ...base, cutoffDate }
      expect(() => renderBanner(meta)).not.toThrow()
      expect(screen.getByRole('status').textContent).toContain(vi.shell.aiBanner.unavailable)
    })
  }

  it('API AC-6 shows the dash in place of the bad date', () => {
    renderBanner({ ...base, cutoffDate: 'garbage' })
    expect(screen.getByRole('status').textContent).toContain(DASH)
    expect(screen.getByRole('status').textContent).not.toMatch(/undefined|NaN|garbage/)
  })

  it('API AC-6 a valid cutoff date is shown as dd/MM/yyyy', () => {
    renderBanner({ ...base, cutoffDate: '2026-12-10' })
    expect(screen.getByRole('status').textContent).toContain('10/12/2026')
  })
})
