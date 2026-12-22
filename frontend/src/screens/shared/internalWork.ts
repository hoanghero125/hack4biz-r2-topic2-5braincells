import type { Proposal } from '../../api/types'
import type { Dictionary } from '../../i18n'

export type InternalWords = Dictionary['caseFile']['lifecycle']['internal' | 'internalReversal']

/**
 * How the step after approval is worded for work that stays in the business; null when the case goes to a partner.
 * One piece of work is confirmed as carried out. A reversal is only started: its four parts say what is done.
 */
export function internalWords(t: Dictionary, p: Proposal): InternalWords | null {
  if (p.recipientKind !== 'INTERNAL') return null
  const l = t.caseFile.lifecycle
  return p.closureKind === 'REVERSAL' ? l.internalReversal : l.internal
}
