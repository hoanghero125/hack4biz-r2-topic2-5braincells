/** Whole VND with `.` as the thousands separator, no currency sign: the column or label names the unit. */
export function formatVnd(amount: number): string {
  const sign = amount < 0 ? '-' : ''
  const digits = String(Math.abs(Math.trunc(amount)))
  return sign + digits.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
}

/** `YYYY-MM-DD` to `dd/MM/yyyy`, by string, so the time zone cannot move the day. */
export function formatDate(isoDate: string): string {
  const [year, month, day] = isoDate.split('-')
  return `${day}/${month}/${year}`
}

/** An ISO 8601 timestamp to `dd/MM/yyyy HH:mm`, in the time its own offset states (the merchant's local time). */
export function formatDateTime(isoTimestamp: string): string {
  return `${formatDate(isoTimestamp.slice(0, 10))} ${isoTimestamp.slice(11, 16)}`
}
