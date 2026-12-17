import type { Language } from '../../i18n'

/** Basis points as a percentage, by the digits of the number only: 183 gives `1,83%`, 9100 gives `91%`. */
export function formatBps(bps: number, lang: Language): string {
  const sign = bps < 0 ? '-' : ''
  const digits = String(Math.abs(Math.trunc(bps))).padStart(3, '0')
  const fraction = digits.slice(-2).replace(/0+$/, '')
  const separator = lang === 'vi' ? ',' : '.'
  return `${sign}${digits.slice(0, -2)}${fraction === '' ? '' : separator + fraction}%`
}

/** A decimal the API sends as text (`"2.5"`) with the reader's separator and no trailing zeros. */
export function formatDecimal(value: string, lang: Language): string {
  const trimmed = /\./.test(value) ? value.replace(/0+$/, '').replace(/\.$/, '') : value
  return lang === 'vi' ? trimmed.replace('.', ',') : trimmed
}
