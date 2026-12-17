import { ApiError, type ApiClient } from './client'

/** Wraps a client so that a lost session (401 NOT_SIGNED_IN) on any call is reported once, in one place. */
export function guardSession(client: ApiClient, onLost: () => void): ApiClient {
  const guarded = (<A extends unknown[], R>(call: (...args: A) => Promise<R>) =>
    async (...args: A): Promise<R> => {
      try {
        return await call(...args)
      } catch (error) {
        if (error instanceof ApiError && error.code === 'NOT_SIGNED_IN') onLost()
        throw error
      }
    })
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
    getInvestigation: guarded(client.getInvestigation),
    getProposal: guarded(client.getProposal),
    getAuditEvents: guarded(client.getAuditEvents),
    postApproval: guarded(client.postApproval),
    postExport: guarded(client.postExport),
    postDetermination: guarded(client.postDetermination),
    getRecommendation: guarded(client.getRecommendation),
    getConsents: guarded(client.getConsents),
    postConsent: guarded(client.postConsent),
    getBankSummary: guarded(client.getBankSummary),
    getRootCauses: guarded(client.getRootCauses),
  }
}
