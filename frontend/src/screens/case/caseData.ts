import type { Finding, Investigation, OrderDetail, Proposal, RootCause } from '../../api/types'
import type { Language } from '../../i18n'

/** Everything the case screen shows, read once when it opens. */
export interface CaseData {
  order: OrderDetail
  finding: Finding | null
  investigation: Investigation | null
  /** Null both when the order has no proposal and while a read of it failed. */
  proposal: Proposal | null
  /** The other order of a pair whose links conflict. */
  related: OrderDetail | null
  causes: RootCause[] | null
}

/** The cause's name in the language shown; the English screen shows the code when the catalogue has no English name. */
export function causeName(cause: RootCause, lang: Language): string {
  return lang === 'en' ? (cause.nameEn ?? cause.code) : cause.nameVi
}
