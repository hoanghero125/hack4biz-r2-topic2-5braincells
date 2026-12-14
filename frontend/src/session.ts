import { createContext, useContext } from 'react'
import type { ApiClient } from './api/client'
import type { DemoUser, ErrorCode, Merchant, Meta } from './api/types'

export interface Session {
  client: ApiClient
  /** Null while the session is still being checked. */
  user: DemoUser | null
  merchants: Merchant[]
  meta: Meta | null
  signOut: () => void
  /** Set when the last sign-out did not go through. */
  signOutError: ErrorCode | null
}

export const SessionContext = createContext<Session | null>(null)

export function useSession(): Session {
  const session = useContext(SessionContext)
  if (!session) throw new Error('useSession must be used inside a signed-in screen')
  return session
}
