import type { Proposal } from '../../api/types'

export type NextStep = 'send' | 'reply' | 'close' | 'resubmit' | 'legs'

/** The main step a case waits for once it is decided: the one the rail names and the Proposal tab fills. */
export function nextStep(p: Proposal): NextStep | null {
  if (p.state === 'APPROVED' || p.state === 'EXPORTED') return 'send'
  if (p.state === 'REJECTED') return 'resubmit'
  if (p.state !== 'SENT') return null
  // A reversal closes on its four parts, whatever its recipient answers; work inside the business has no one to answer.
  if (p.closureKind === 'REVERSAL') return (p.legs ?? []).some((leg) => leg.status === 'OPEN') ? 'legs' : 'close'
  return p.recipientKind === 'INTERNAL' ? 'close' : 'reply'
}
