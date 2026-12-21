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

/** Every time is shown as it was in Vietnam, where the merchants trade (UTC+7 all year), in either language. */
export const TIME_ZONE = 'Asia/Ho_Chi_Minh'
const inVietnam = new Intl.DateTimeFormat('en-GB', {
  timeZone: TIME_ZONE,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

/**
 * The `YYYY-MM-DD` day and `HH:mm` time of an ISO 8601 timestamp in Vietnam's time, or null. A timestamp with an offset
 * (`Z`, `+00:00`, `+07:00`) is moved to Vietnam's time: the server records its own events in UTC. One without an offset is
 * read as written.
 */
function inLocalTime(isoTimestamp: unknown): [string, string] | null {
  if (typeof isoTimestamp !== 'string') return null
  const match = /^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})(?::\d{2}(?:\.\d+)?)?(Z|[+-]\d{2}:\d{2})?$/i.exec(isoTimestamp.trim())
  if (!match || !parseDay(match[1]) || !/^([01]\d|2[0-3]):[0-5]\d$/.test(match[2] as string)) return null
  if (!match[3]) return [match[1] as string, match[2] as string]
  const when = new Date(isoTimestamp.trim())
  if (Number.isNaN(when.getTime())) return null
  const part = Object.fromEntries(inVietnam.formatToParts(when).map((p) => [p.type, p.value]))
  return [`${part.year}-${part.month}-${part.day}`, `${part.hour}:${part.minute}`]
}

/** The `YYYY-MM-DD` day an ISO 8601 timestamp falls on in Vietnam, or null. */
export function localDay(isoTimestamp: string | null | undefined): string | null {
  return inLocalTime(isoTimestamp)?.[0] ?? null
}

/** The day of an ISO 8601 timestamp in Vietnam, as `dd/MM/yyyy`. A value that starts with a bare `YYYY-MM-DD` gives that day. */
export function formatTimestampDate(isoTimestamp: string | null | undefined): string {
  const local = inLocalTime(isoTimestamp)
  return formatDate(local ? local[0] : typeof isoTimestamp === 'string' ? isoTimestamp.slice(0, 10) : null)
}

/** An ISO 8601 timestamp to `dd/MM/yyyy HH:mm` in Vietnam's time; a value with no readable time gives its day alone. */
export function formatDateTime(isoTimestamp: string | null | undefined): string {
  const local = inLocalTime(isoTimestamp)
  return local ? `${formatDate(local[0])} ${local[1]}` : formatTimestampDate(isoTimestamp)
}
