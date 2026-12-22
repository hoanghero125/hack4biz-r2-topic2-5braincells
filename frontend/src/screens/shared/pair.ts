import type { DeterminationAnswer, Finding, LinkConflict } from '../../api/types'
import { interpolate, type Dictionary } from '../../i18n'

/** A pair of orders linked two ways at once: the finding's tie conflicts and it names another order. */
export function isPair(finding: Finding | null): boolean {
  return finding !== null && finding.tie === 'CONFLICTING' && finding.relatedOrderIds.length > 0
}

/** The orders a finding is about: the one it is decided on, then the other of a pair. The same from either order. */
export function ordersOfFinding(finding: Finding): string[] {
  return [finding.orderId, ...finding.relatedOrderIds].filter((id) => id !== null)
}

/** The order an answer links the payment to; null for an answer that follows neither link. */
export function linkedOrder(answer: DeterminationAnswer | undefined, conflict: LinkConflict | null | undefined): string | null {
  if (answer === 'ACCEPT_GATEWAY_LINK') return conflict?.gatewayOrderId ?? null
  if (answer === 'ACCEPT_OMS_LINK') return conflict?.omsOrderId ?? null
  return null
}

/** An answer in words. Following a link names the order that source links the payment to. */
export function answerText(t: Dictionary, answer: DeterminationAnswer, conflict: LinkConflict | null | undefined): string {
  return interpolate(t.caseFile.determination.answers[answer], { orderId: linkedOrder(answer, conflict) ?? t.common.emptyValue })
}
