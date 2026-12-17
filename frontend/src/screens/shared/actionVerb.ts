import type { ActionComponent, Proposal } from '../../api/types'

/** The component that names a proposal's action: the first one the proposal lists. */
export function leadAction(proposal: Proposal | undefined): ActionComponent | null {
  return proposal?.components[0] ?? null
}
