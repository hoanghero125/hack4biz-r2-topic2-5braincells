import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ApiClient } from '../api/client'

export interface NavCounts {
  /** Findings that wait for a person: awaiting a decision plus proposed. Null until known. */
  work: number | null
  /** Proposals that wait for this user's approval. Null until known. */
  proposals: number | null
  /** Customer credits tied to no order that wait for a decision. Null until known. */
  credits: number | null
  /** Reads the counts again, after something a person did may have changed them. */
  refresh: () => void
}

const NavCountsContext = createContext<NavCounts>({ work: null, proposals: null, credits: null, refresh: () => undefined })

export const NavCountsProvider = NavCountsContext.Provider

export function useNavCounts(): NavCounts {
  return useContext(NavCountsContext)
}

/** Reads the counts of the sidebar once the user is known; a count that cannot be read shows nothing. */
export function useNavCountsState(client: ApiClient, merchantId: string | undefined, enabled: boolean): NavCounts {
  const [counts, setCounts] = useState<{ work: number | null; proposals: number | null; credits: number | null }>({ work: null, proposals: null, credits: null })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!enabled || !merchantId) return
    let cancelled = false
    Promise.all([
      client.getFindings(merchantId, { state: 'AWAITING_DETERMINATION', pageSize: 1 }),
      client.getFindings(merchantId, { state: 'PROPOSED', pageSize: 1 }),
    ])
      .then(([awaiting, proposed]) => !cancelled && setCounts((c) => ({ ...c, work: awaiting.pagination.totalItems + proposed.pagination.totalItems })))
      .catch(() => undefined)
    client
      .getProposals(merchantId, { awaitingMe: true, pageSize: 1 })
      .then((page) => !cancelled && setCounts((c) => ({ ...c, proposals: page.pagination.totalItems })))
      .catch(() => undefined)
    client
      .getUnmatchedCredits(merchantId, { status: 'OPEN', pageSize: 1 })
      .then((page) => !cancelled && setCounts((c) => ({ ...c, credits: page.summary.openCount })))
      .catch(() => undefined)
    return () => {
      cancelled = true
    }
  }, [client, merchantId, enabled, attempt])

  const refresh = useCallback(() => setAttempt((n) => n + 1), [])
  return useMemo(() => ({ ...counts, refresh }), [counts, refresh])
}
