import type { FindingState, ProposalState } from '../../api/types'
import { Badge, type Tone } from '../../components/Badge'
import { useT } from '../../i18n'

const PROPOSAL_TONES: Record<ProposalState, Tone> = {
  NEEDS_DETERMINATION: 'action',
  PROPOSED: 'action',
  AWAITING_SECOND: 'action',
  APPROVED: 'ok',
  REJECTED: 'danger',
  SUPERSEDED: 'neutral',
  DEFERRED: 'neutral',
  EXPORTED: 'ok',
}

const FINDING_TONES: Record<FindingState, Tone> = {
  WATCHING: 'neutral',
  AWAITING_DETERMINATION: 'action',
  OPEN: 'action',
  PROPOSED: 'action',
  CLOSED: 'neutral',
}

/** The state of a proposal as a chip. */
export function ProposalStateBadge({ state }: { state: ProposalState }) {
  const { t } = useT()
  return <Badge dot tone={PROPOSAL_TONES[state]}>{t.caseFile.proposalStates[state]}</Badge>
}

/** The state of a finding as a chip. */
export function FindingStateBadge({ state }: { state: FindingState }) {
  const { t } = useT()
  return <Badge dot tone={FINDING_TONES[state]}>{t.caseFile.findingStates[state]}</Badge>
}
