import { useCallback, useEffect, useMemo, useState } from 'react'
import { Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { ApiError, type ApiClient } from './api/client'
import { guardSession } from './api/guard'
import type { DemoUser, ErrorCode, Merchant, Meta } from './api/types'
import { ErrorBoundary } from './components/ErrorBoundary'
import { useT } from './i18n'
import { Shell } from './layout/Shell'
import { NotAvailable } from './screens/NotAvailable'
import { OrdersScreen } from './screens/Orders'
import { SignIn } from './screens/SignIn'
import { SessionContext } from './session'

type SessionState =
  | { status: 'loading' }
  | { status: 'out' }
  | { status: 'in'; user: DemoUser; merchants: Merchant[] }

/** Rendered inside a router and a LanguageProvider by the caller. */
export function AppRoot({ client }: { client: ApiClient }) {
  const { t } = useT()
  const navigate = useNavigate()
  const [state, setState] = useState<SessionState>({ status: 'loading' })
  const [meta, setMeta] = useState<Meta | null>(null)
  const [signOutError, setSignOutError] = useState<ErrorCode | null>(null)

  useEffect(() => {
    let cancelled = false
    client
      .getMeta()
      .then((m) => !cancelled && setMeta(m))
      .catch(() => undefined)
    return () => {
      cancelled = true
    }
  }, [client])

  useEffect(() => {
    let cancelled = false
    async function restore() {
      try {
        const user = await client.getSession()
        const { data } = await client.getMerchants()
        if (!cancelled) setState({ status: 'in', user, merchants: data })
      } catch {
        if (!cancelled) setState({ status: 'out' })
      }
    }
    void restore()
    return () => {
      cancelled = true
    }
  }, [client])

  const signIn = useCallback(
    async (userId: string): Promise<boolean> => {
      const user = await client.signIn(userId)
      setSignOutError(null)
      const { data } = await client.getMerchants()
      setState({ status: 'in', user, merchants: data })
      const first = data[0]
      if (!first) return false
      navigate(`/merchants/${encodeURIComponent(first.merchantId)}/orders`, { replace: true })
      return true
    },
    [client, navigate],
  )

  const signOut = useCallback(() => {
    setSignOutError(null)
    client
      .signOut()
      .catch((e: unknown) => {
        // Already signed out on the server: nothing left to undo. Any other failure leaves the session alive.
        if (!(e instanceof ApiError && e.code === 'NOT_SIGNED_IN')) throw e
      })
      .then(() => {
        setState({ status: 'out' })
        navigate('/sign-in', { replace: true })
      })
      .catch((e: unknown) => setSignOutError(e instanceof ApiError ? e.code : 'INTERNAL'))
  }, [client, navigate])

  // A 401 on any call after the first load means the session is gone: back to the chooser.
  const sessionLost = useCallback(() => {
    setState({ status: 'out' })
    navigate('/sign-in', { replace: true })
  }, [navigate])
  const guarded = useMemo(() => guardSession(client, sessionLost), [client, sessionLost])

  const session = useMemo(
    () =>
      state.status === 'in'
        ? { client: guarded, user: state.user, merchants: state.merchants, meta, signOut, signOutError }
        : null,
    [guarded, state, meta, signOut, signOutError],
  )

  if (state.status === 'loading') {
    return (
      <p role="status" className="p-6 text-muted">
        {t.shell.loadingSession}
      </p>
    )
  }

  const home = session?.merchants[0] ? `/merchants/${encodeURIComponent(session.merchants[0].merchantId)}/orders` : '/sign-in'

  return (
    <ErrorBoundary>
    <Routes>
      <Route path="/sign-in" element={<SignIn client={client} meta={meta} onSignIn={signIn} />} />
      <Route
        path="/merchants/:merchantId"
        element={
          session ? (
            <SessionContext.Provider value={session}>
              <Shell />
            </SessionContext.Provider>
          ) : (
            <Navigate to="/sign-in" replace />
          )
        }
      >
        <Route index element={<Navigate to="orders" replace />} />
        <Route path="orders" element={<OrdersScreen />} />
        <Route path=":module" element={<NotAvailable />} />
      </Route>
      <Route path="*" element={<Navigate to={home} replace />} />
    </Routes>
    </ErrorBoundary>
  )
}
