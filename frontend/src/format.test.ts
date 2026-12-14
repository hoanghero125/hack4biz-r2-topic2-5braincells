import { describe, expect, it } from 'vitest'
import { formatDate, formatDateTime, formatTimestampDate, formatVnd } from './format'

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
  it('gives the dash for a missing or invalid value and does not throw', () => {
    for (const value of [null, undefined, '', '  ', 'garbage', '2026-02-30', '2026-13-01', '2026-1']) {
      expect(formatDate(value)).toBe('–')
    }
  })
})

describe('formatTimestampDate', () => {
  it('gives the day the timestamp states, whatever the time zone of the machine', () => {
    expect(formatTimestampDate('2026-11-05T23:45:00+07:00')).toBe('05/11/2026')
    expect(formatTimestampDate('2026-11-05T01:30:00+07:00')).toBe('05/11/2026')
  })
  it('gives the dash for a missing or invalid value', () => {
    expect(formatTimestampDate(null)).toBe('–')
    expect(formatTimestampDate('x')).toBe('–')
  })
})

describe('formatDateTime', () => {
  it('turns an ISO timestamp into dd/MM/yyyy HH:mm in the time shown by its own offset', () => {
    expect(formatDateTime('2026-11-12T19:20:00+07:00')).toBe('12/11/2026 19:20')
    expect(formatDateTime('2026-01-01T00:05:00+07:00')).toBe('01/01/2026 00:05')
  })
  it('gives the dash for a missing or invalid value', () => {
    expect(formatDateTime(null)).toBe('–')
    expect(formatDateTime('garbage')).toBe('–')
  })
})
