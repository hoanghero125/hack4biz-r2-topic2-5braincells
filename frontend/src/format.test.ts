import { describe, expect, it } from 'vitest'
import { formatDate, formatDateTime, formatVnd } from './format'

describe('formatVnd', () => {
  it('groups thousands with dots', () => {
    expect(formatVnd(1234567)).toBe('1.234.567')
  })
  it('leaves small numbers alone', () => {
    expect(formatVnd(0)).toBe('0')
    expect(formatVnd(999)).toBe('999')
    expect(formatVnd(1000)).toBe('1.000')
  })
  it('handles large amounts', () => {
    expect(formatVnd(12_345_678_901)).toBe('12.345.678.901')
  })
  it('keeps the sign of a negative amount', () => {
    expect(formatVnd(-1500)).toBe('-1.500')
  })
})

describe('formatDate', () => {
  it('turns YYYY-MM-DD into dd/MM/yyyy', () => {
    expect(formatDate('2026-03-07')).toBe('07/03/2026')
  })
  it('does not shift the day with the time zone', () => {
    expect(formatDate('2026-01-01')).toBe('01/01/2026')
    expect(formatDate('2026-12-31')).toBe('31/12/2026')
  })
})

describe('formatDateTime', () => {
  it('turns an ISO timestamp into dd/MM/yyyy HH:mm in the time shown by its own offset', () => {
    expect(formatDateTime('2026-11-12T19:20:00+07:00')).toBe('12/11/2026 19:20')
    expect(formatDateTime('2026-01-01T00:05:00+07:00')).toBe('01/01/2026 00:05')
  })
})
