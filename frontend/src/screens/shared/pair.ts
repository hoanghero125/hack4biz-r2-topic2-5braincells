import type { Finding } from '../../api/types'

/** A pair of orders linked two ways at once: the finding's tie conflicts and it names another order. */
export function isPair(finding: Finding | null): boolean {
  return finding !== null && finding.tie === 'CONFLICTING' && finding.relatedOrderIds.length > 0
}
