import type { Finding, Investigation, OrderDetail, Proposal, RootCause } from '../../api/types'

export const TABS = ['summary', 'evidence', 'investigation', 'proposal', 'history'] as const
export type TabId = (typeof TABS)[number]
/** What the ids of the case's tabs and their panel start with. */
export const CASE_TABS = 'case'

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
