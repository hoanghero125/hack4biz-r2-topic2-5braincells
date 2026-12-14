import { common } from './i18n/vi/common'

/** What a missing or unreadable value shows; the same character in both dictionaries. */
const DASH = common.emptyValue

/** Whole VND with `.` as the thousands separator, no currency sign: the column or label names the unit. */
export function formatVnd(amount: number): string {
  const sign = amount < 0 ? '-' : ''
  const digits = String(Math.abs(Math.trunc(amount)))
  return sign + digits.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
}

/** The `[year, month, day]` of a real calendar date written `YYYY-MM-DD`, or null. */
function parseDay(value: unknown): [string, string, string] | null {
  if (typeof value !== 'string') return null
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value.trim())
  if (!match) return null
  const [, year, month, day] = match as unknown as [string, string, string, string]
  const probe = new Date(Date.UTC(Number(year), Number(month) - 1, Number(day)))
  const real =
    probe.getUTCFullYear() === Number(year) && probe.getUTCMonth() === Number(month) - 1 && probe.getUTCDate() === Number(day)
  return real ? [year, month, day] : null
}

/** `YYYY-MM-DD` to `dd/MM/yyyy`, by string, so the time zone cannot move the day. A missing or invalid value gives the dash. */
export function formatDate(isoDate: string | null | undefined): string {
  const parts = parseDay(isoDate)
  return parts ? `${parts[2]}/${parts[1]}/${parts[0]}` : DASH
}

/** The day an ISO 8601 timestamp states in its own offset, as `dd/MM/yyyy`. */
export function formatTimestampDate(isoTimestamp: string | null | undefined): string {
  return formatDate(typeof isoTimestamp === 'string' ? isoTimestamp.slice(0, 10) : null)
}

/** An ISO 8601 timestamp to `dd/MM/yyyy HH:mm`, in the time its own offset states (the merchant's local time). */
export function formatDateTime(isoTimestamp: string | null | undefined): string {
  const date = formatTimestampDate(isoTimestamp)
  const time = typeof isoTimestamp === 'string' ? isoTimestamp.slice(11, 16) : ''
  return date === DASH || !/^([01]\d|2[0-3]):[0-5]\d$/.test(time) ? date : `${date} ${time}`
}
