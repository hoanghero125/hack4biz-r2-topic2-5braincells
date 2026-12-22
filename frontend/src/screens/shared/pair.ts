import type { DeterminationAnswer, Finding, LinkConflict } from '../../api/types'
import { interpolate, type Dictionary } from '../../i18n'

/** A pair of orders linked two ways at once: the finding's tie conflicts and it names another order. */
export function isPair(finding: Finding | null): boolean {
  return finding !== null && finding.tie === 'CONFLICTING' && finding.relatedOrderIds.length > 0
}

/** An answer in words. Following a link names the order that source links the payment to. */
export function answerText(t: Dictionary, answer: DeterminationAnswer, conflict: LinkConflict | null | undefined): string {
  const orderId = answer === 'ACCEPT_GATEWAY_LINK' ? conflict?.gatewayOrderId : conflict?.omsOrderId
  return interpolate(t.caseFile.determination.answers[answer], { orderId: orderId ?? t.common.emptyValue })
}
