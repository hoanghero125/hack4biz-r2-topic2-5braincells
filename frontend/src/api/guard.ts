import { ApiError, type ApiClient } from './client'

/**
 * Wraps a client so that a lost session (401 NOT_SIGNED_IN) on any call is reported once, in one place,
 * and so that a write that went through (a determination, an approval, an export, a consent) is reported too.
 */
export function guardSession(client: ApiClient, onLost: () => void, onWrite: () => void = () => undefined): ApiClient {
  const guarded = (<A extends unknown[], R>(call: (...args: A) => Promise<R>) =>
    async (...args: A): Promise<R> => {
      try {
        return await call(...args)
      } catch (error) {
        if (error instanceof ApiError && error.code === 'NOT_SIGNED_IN') onLost()
        throw error
      }
    })
  const written = <A extends unknown[], R>(call: (...args: A) => Promise<R>) => {
    const inner = guarded(call)
    return async (...args: A): Promise<R> => {
      const result = await inner(...args)
      onWrite()
      return result
    }
  }
  return {
    getMeta: guarded(client.getMeta),
    getDemoUsers: guarded(client.getDemoUsers),
    getSession: guarded(client.getSession),
    signIn: guarded(client.signIn),
    signOut: guarded(client.signOut),
    getMerchants: guarded(client.getMerchants),
    getOrders: guarded(client.getOrders),
    getOrder: guarded(client.getOrder),
    getOverview: guarded(client.getOverview),
    getFindings: guarded(client.getFindings),
    getProposals: guarded(client.getProposals),
    getMeasures: guarded(client.getMeasures),
    getReceivableHolders: guarded(client.getReceivableHolders),
    getPeriodRevenue: guarded(client.getPeriodRevenue),
    getInvestigation: guarded(client.getInvestigation),
    getProposal: guarded(client.getProposal),
    getAuditEvents: guarded(client.getAuditEvents),
    postApproval: written(client.postApproval),
    postExport: written(client.postExport),
    postSent: written(client.postSent),
    postReply: written(client.postReply),
    postLeg: written(client.postLeg),
    postClose: written(client.postClose),
    postResubmit: written(client.postResubmit),
    postDetermination: written(client.postDetermination),
    getRecommendation: guarded(client.getRecommendation),
    getConsents: guarded(client.getConsents),
    postConsent: written(client.postConsent),
    getBankSummary: guarded(client.getBankSummary),
    getUnmatchedCredits: guarded(client.getUnmatchedCredits),
    postCreditDecision: written(client.postCreditDecision),
    deleteCreditDecision: written(client.deleteCreditDecision),
    getBooksWithoutCredit: guarded(client.getBooksWithoutCredit),
    getRootCauses: guarded(client.getRootCauses),
  }
}
