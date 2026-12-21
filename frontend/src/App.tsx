import { useCallback, useEffect, useMemo, useState } from 'react'
import { matchPath, Navigate, type NavigateFunction, Outlet, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { ApiError, type ApiClient } from './api/client'
import { guardSession } from './api/guard'
import type { DemoUser, ErrorCode, Merchant, Meta } from './api/types'
import { BrandMark } from './components/BrandMark'
import { ErrorBoundary } from './components/ErrorBoundary'
import { DataCacheContext, clearActiveCache, useScopedCache } from './dataCache'
import { useT } from './i18n'
import { swapWindow } from './motion'
import { BankShell } from './layout/BankShell'
import { Shell } from './layout/Shell'
import { BankScreen } from './screens/Bank'
import { NotAvailable } from './screens/NotAvailable'
import { OrdersScreen } from './screens/Orders'
import { BankSummary } from './screens/bank/BankSummary'
import { CaseScreen } from './screens/case/CaseScreen'
import { ChannelsScreen } from './screens/channels/ChannelsScreen'
import { PeriodRevenueScreen } from './screens/period/PeriodRevenueScreen'
import { OverviewScreen } from './screens/overview/OverviewScreen'
import { CreditsScreen } from './screens/credits/CreditsScreen'
import { ProposalsScreen } from './screens/proposals/ProposalsScreen'
import { SignIn } from './screens/SignIn'
import { WatchingScreen } from './screens/watching/WatchingScreen'
import { WorkScreen } from './screens/work/WorkScreen'
import { Loading } from './screens/shared/states'
import { SessionContext } from './session'

const BANK_PATH = '/bank'

type SessionState =
  | { status: 'loading' }
  | { status: 'out' }
  | { status: 'in'; user: DemoUser; merchants: Merchant[] }

/** Rendered inside a router and a LanguageProvider by the caller. */
/** The router's `navigate` as of the last render, for a callback that must keep its identity across address changes. */
let latestNavigate: NavigateFunction | null = null

export function AppRoot({ client }: { client: ApiClient }) {
  const { t, lang } = useT()
  const navigate = useNavigate()
  const { pathname } = useLocation()
  // A visitor who opens the chooser has nothing to restore, so no session request is made (it would answer 401).
  const [startedOnChooser] = useState(pathname === '/sign-in')
  const [state, setState] = useState<SessionState>(startedOnChooser ? { status: 'out' } : { status: 'loading' })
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
    if (startedOnChooser) return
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
  }, [client, startedOnChooser])

  const signIn = useCallback(
    async (userId: string): Promise<boolean> => {
      const user = await client.signIn(userId)
      setSignOutError(null)
      const { data } = await client.getMerchants()
      const first = data[0]
      // The chooser cross-fades into the signed-in window.
      swapWindow(() => {
        setState({ status: 'in', user, merchants: data })
        if (user.role === 'BANK_STAFF') navigate(BANK_PATH, { replace: true })
        else if (first) navigate(`/merchants/${encodeURIComponent(first.merchantId)}/overview`, { replace: true })
      })
      return user.role === 'BANK_STAFF' || first !== undefined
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
      .then(() =>
        swapWindow(() => {
          setState({ status: 'out' })
          navigate('/sign-in', { replace: true })
        }),
      )
      .catch((e: unknown) => setSignOutError(e instanceof ApiError ? e.code : 'INTERNAL'))
  }, [client, navigate])

  // A 401 on any call after the first load means the session is gone: back to the chooser.
  // `navigate` is a new function at every address change; the client guard must not be, or every page that reads
  // through the client would read again each time the address changes.
  useEffect(() => {
    latestNavigate = navigate
  })
  const sessionLost = useCallback(() => {
    setState({ status: 'out' })
    latestNavigate?.('/sign-in', { replace: true })
  }, [])
  const merchantId = matchPath('/merchants/:merchantId/*', pathname)?.params.merchantId
  const cache = useScopedCache({ userId: state.status === 'in' ? state.user.userId : null, merchantId, lang })
  // A page brought back from the browser's memory may hold what another tab has since changed.
  // The screen on show then reads again: a new `epoch` mounts the routes afresh.
  const [epoch, setEpoch] = useState(0)
  useEffect(() => {
    const forget = (e: PageTransitionEvent) => {
      if (!e.persisted) return
      clearActiveCache()
      setEpoch((n) => n + 1)
    }
    window.addEventListener('pageshow', forget)
    return () => window.removeEventListener('pageshow', forget)
  }, [])
  // A write by the person empties whichever cache is current when it goes through; the client itself stays the same.
  const guarded = useMemo(() => guardSession(client, sessionLost, clearActiveCache), [client, sessionLost])

  const session = useMemo(() => {
    if (state.status === 'in') {
      return { client: guarded, user: state.user, merchants: state.merchants, meta, signOut, signOutError }
    }
    // While the session is checked, a merchant address shows its frame (so the frame stays in place).
    if (state.status === 'loading') return { client: guarded, user: null, merchants: [], meta, signOut, signOutError }
    return null
  }, [guarded, state, meta, signOut, signOutError])

  if (state.status === 'loading' && !matchPath('/merchants/:merchantId/*', pathname)) {
    return (
      <div className="flex h-dvh flex-col">
        <header className="flex min-h-14 shrink-0 items-center justify-between gap-2 border-b border-rule bg-sheet px-4 py-1.5">
          <BrandMark />
        </header>
        <div className="p-6">
          <Loading shape="page" label={t.shell.loadingSession} />
        </div>
      </div>
    )
  }

  const isBank = session?.user?.role === 'BANK_STAFF'
  const firstMerchant = session?.merchants[0]
  const home = isBank
    ? BANK_PATH
    : firstMerchant
      ? `/merchants/${encodeURIComponent(firstMerchant.merchantId)}/overview`
      : '/sign-in'

  return (
    <ErrorBoundary>
    <DataCacheContext.Provider value={cache}>
    <Routes key={epoch}>
      <Route path="/sign-in" element={<SignIn client={client} meta={meta} onSignIn={signIn} />} />
      <Route
        path="/merchants/:merchantId"
        element={
          session ? (
            isBank ? (
              <Navigate to={BANK_PATH} replace />
            ) : (
              <SessionContext.Provider value={session}>
                <Shell />
              </SessionContext.Provider>
            )
          ) : (
            <Navigate to="/sign-in" replace />
          )
        }
      >
        <Route index element={<Navigate to="overview" replace />} />
        <Route path="overview" element={<OverviewScreen />} />
        <Route path="orders" element={<OrdersScreen />} />
        <Route path="orders/:orderId" element={<CaseScreen />} />
        <Route path="work" element={<WorkScreen />} />
        <Route path="watching" element={<WatchingScreen />} />
        <Route path="credits" element={<CreditsScreen />} />
        <Route path="proposals" element={<ProposalsScreen />} />
        <Route path="channels" element={<ChannelsScreen />} />
        <Route path="period-revenue" element={<PeriodRevenueScreen />} />
        <Route path=":module" element={<NotAvailable />} />
      </Route>
      <Route
        path={BANK_PATH}
        element={
          session ? (
            isBank ? (
              <SessionContext.Provider value={session}>
                <BankShell>
                  <Outlet />
                </BankShell>
              </SessionContext.Provider>
            ) : (
              <Navigate to={home} replace />
            )
          ) : (
            <Navigate to="/sign-in" replace />
          )
        }
      >
        <Route index element={<BankScreen />} />
        <Route path="merchants/:merchantId" element={<BankSummary />} />
      </Route>
      <Route path="*" element={<Navigate to={home} replace />} />
    </Routes>
    </DataCacheContext.Provider>
    </ErrorBoundary>
  )
}
