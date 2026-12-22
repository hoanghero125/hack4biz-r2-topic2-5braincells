import type { Proposal } from '../../api/types'

/** `credit` is a wait, not a step: the partner agreed to pay, and the case closes when the money is on the statement. */
export type NextStep = 'send' | 'reply' | 'close' | 'resubmit' | 'legs' | 'credit'

/** The main step a case waits for once it is decided: the one the rail names and the Proposal tab fills. */
export function nextStep(p: Proposal): NextStep | null {
  if (p.state === 'APPROVED' || p.state === 'EXPORTED') return 'send'
  if (p.state === 'REJECTED') return 'resubmit'
  if (p.state !== 'SENT') return null
  // A reversal closes on its four parts, whatever its recipient answers; work inside the business has no one to answer.
  if (p.closureKind === 'REVERSAL') return (p.legs ?? []).some((leg) => leg.status === 'OPEN') ? 'legs' : 'close'
  if (p.recipientKind === 'INTERNAL') return 'close'
  const reply = p.replies?.at(-1)
  if (!reply) return 'reply'
  return p.closureKind === 'CLAIM' && reply.outcome === 'ACCEPTED' ? 'credit' : 'close'
}
