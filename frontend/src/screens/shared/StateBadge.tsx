import type { CaseStage, FindingState, LegStatus, ProposalState } from '../../api/types'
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
  // Sent: money or a reply still to come from the partner. Closed: nothing left to do.
  SENT: 'action',
  CLOSED: 'neutral',
}

// A case asks someone to act until it is closed; approved is the one green step.
const STAGE_TONES: Record<CaseStage, Tone> = {
  DRAFT: 'action',
  AWAITING_APPROVAL: 'action',
  APPROVED: 'ok',
  SENT: 'action',
  CLOSED: 'neutral',
}

const LEG_TONES: Record<LegStatus, Tone> = { OPEN: 'action', DONE: 'ok', NOT_APPLICABLE: 'neutral' }

const FINDING_TONES: Record<FindingState, Tone> = {
  WATCHING: 'neutral',
  AWAITING_DETERMINATION: 'action',
  OPEN: 'action',
  PROPOSED: 'action',
  CLOSED: 'neutral',
}

/** The state of a proposal as a chip. One that stays in the business (`internal`) is carried out, not sent. */
export function ProposalStateBadge({ state, internal = false }: { state: ProposalState; internal?: boolean }) {
  const { t } = useT()
  return <Badge dot tone={PROPOSAL_TONES[state]}>{internal && state === 'SENT' ? t.caseFile.lifecycle.internal.stage : t.caseFile.proposalStates[state]}</Badge>
}

/** The state of a finding as a chip. */
export function FindingStateBadge({ state }: { state: FindingState }) {
  const { t } = useT()
  return <Badge dot tone={FINDING_TONES[state]}>{t.caseFile.findingStates[state]}</Badge>
}

/** Where a case stands, from draft to closed, as a chip. */
export function CaseStageBadge({ stage, internal = false }: { stage: CaseStage; internal?: boolean }) {
  const { t } = useT()
  const l = t.caseFile.lifecycle
  return <Badge dot tone={STAGE_TONES[stage]}>{internal && stage === 'SENT' ? l.internal.stage : l.stages[stage]}</Badge>
}

/** One step of a reversal as a chip. */
export function LegStatusBadge({ status }: { status: LegStatus }) {
  const { t } = useT()
  return <Badge dot tone={LEG_TONES[status]}>{t.caseFile.lifecycle.legStatus[status]}</Badge>
}
