import type { Proposal } from '../../api/types'
import type { Dictionary } from '../../i18n'
import { interpolate } from '../../i18n'
import { pick } from '../../i18n/lookup'
import { leadAction } from './actionVerb'

/**
 * What the proposal asks for, as a short phrase: the lead action and who it goes to, worded per action by the
 * dictionary. The recipient is left out where the verb already names it ("Đòi khách" to a customer) or where
 * it is the business itself.
 */
export function actionSentence(t: Dictionary, proposal: Proposal): string {
  const lead = leadAction(proposal)
  const verb = lead === null ? t.common.emptyValue : pick(t.common.actions, lead, lead)
  const namesRecipient = lead === 'COLLECT_FROM_CUSTOMER' && proposal.recipientKind === 'CUSTOMER'
  const to = namesRecipient || proposal.recipientKind === 'INTERNAL' ? '' : pick(t.caseFile.proposal.recipientKinds, proposal.recipientKind, '')
  if (!to || lead === null) return verb
  return Object.hasOwn(t.common.actionsTo, lead) ? interpolate(t.common.actionsTo[lead], { to }) : `${verb} ${to}`
}
