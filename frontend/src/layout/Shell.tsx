import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigationType, useParams } from 'react-router-dom'
import { BrandMark } from '../components/BrandMark'
import { Button, linkButtonClass } from '../components/Button'
import { EmptyState } from '../components/EmptyState'
import { ErrorBoundary } from '../components/ErrorBoundary'
import { MenuIcon } from '../components/Icons'
import { useBelowLg } from '../focus'
import { useT, type Dictionary } from '../i18n'
import { useSession } from '../session'
import { HeaderSlotsProvider } from './HeaderSlots'
import { NavCountsProvider, useNavCountsState } from './NavCounts'
import { ScreenHeader } from './PageHeader'
import { SideNav } from './SideNav'
import { SkipLink } from './SkipLink'
import { usePageTitle } from './usePageTitle'
import { useDataCache, useRefreshFailed } from '../dataCache'
import { useTransitionedOutlet } from './useTransitionedOutlet'
import { Loading } from '../screens/shared/states'
import { Swap } from '../motion'

/** The title of the screen an address opens: the overview, the orders list, or the note that a screen is not ready. */
function titleOf(t: Dictionary, pathname: string): string | null {
  const [, , , screen, detail] = pathname.split('/')
  if (screen === 'overview' && detail === undefined) return t.overview.title
  if (screen === 'orders' && detail === undefined) return t.orders.title
  if (screen === 'work' && detail === undefined) return t.work.title
  if (screen === 'watching' && detail === undefined) return t.watching.title
  if (screen === 'credits' && detail === undefined) return t.credits.title
  if (screen === 'proposals' && detail === undefined) return t.proposals.title
  if (screen === 'channels' && detail === undefined) return t.channels.title
  if (screen === 'period-revenue' && detail === undefined) return t.period.title
  // The case file puts its own title on the page once it has read the order.
  if (screen === 'orders' && pathname.split('/').length === 5) return null
  return t.notAvailable.title
}

/** The sidebar, a slim bar with the menu button below `lg`, and the content area for a signed-in merchant screen. */
export function Shell() {
  const { t } = useT()
  const { merchantId } = useParams()
  const navigationType = useNavigationType()
  const { outlet, pathname, key: pageKey } = useTransitionedOutlet()
  const positions = useRef(new Map<string, number>())
  const cache = useDataCache()
  const refreshFailed = useRefreshFailed()
  const [attempt, setAttempt] = useState(0)
  const { client, user, merchants, signOutError } = useSession()
  // A business this person may not open gets one message and the way to their own first page; nothing is asked for it.
  const barred = user !== null && !merchants.some((m) => m.merchantId === merchantId)
  const ownId = barred ? merchants[0]?.merchantId : merchantId
  const counts = useNavCountsState(client, ownId, user !== null)
  const [menuOpen, setMenuOpen] = useState(false)
  const modal = useBelowLg()
  const menuButton = useRef<HTMLButtonElement>(null)
  const main = useRef<HTMLElement>(null)
  const [crumb, setCrumb] = useState<HTMLElement | null>(null)
  const [title, setTitle] = useState<HTMLElement | null>(null)
  const slots = useMemo(() => ({ crumb, title }), [crumb, title])

  // The tab names the page; a case is named by its order code.
  const [, , , screen, detail] = pathname.split('/')
  usePageTitle(barred ? t.shell.noAccess.title : screen === 'orders' && detail ? decodeURIComponent(detail) : titleOf(t, pathname))

  /** The title of the page, where a keyboard or screen-reader user begins; the content area when the page has none yet. */
  // Another page starts without the note of the last one.
  useEffect(() => {
    cache?.forgetFailures()
  }, [cache, pathname])

  function focusTitle() {
    const title = main.current?.querySelector<HTMLElement>('h1')
    if (title) title.focus({ preventScroll: true })
    else main.current?.focus({ preventScroll: true })
  }

  // The note and its button go away once "try again" has worked: the focus would be lost with them, so it goes to the title.
  const hadFailure = useRef(false)
  useEffect(() => {
    if (refreshFailed) hadFailure.current = true
    else if (hadFailure.current) {
      hadFailure.current = false
      focusTitle()
    }
  }, [refreshFailed])

  // A new screen starts with focus on its title, and at the top; going back to one finds it where it was left.
  useEffect(() => {
    focusTitle()
    const area = main.current
    if (!area) return
    const wanted = navigationType === 'POP' ? (positions.current.get(pageKey) ?? 0) : 0
    area.scrollTop = wanted
    if (wanted === 0) return
    // The page may not have its full height yet; wait for it for a moment.
    let frames = 0
    const settle = () => {
      area.scrollTop = wanted
      if (area.scrollTop < wanted && (frames += 1) < 60) frame = requestAnimationFrame(settle)
    }
    let frame = requestAnimationFrame(settle)
    return () => cancelAnimationFrame(frame)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- one run for each path that comes on show, not for a tab in the address
  }, [pathname])

  function closeMenu() {
    setMenuOpen(false)
    menuButton.current?.focus()
  }

  // Following a link lands on the content even when the address does not change (the page already open).
  function followLink() {
    setMenuOpen(false)
    focusTitle()
  }

  return (
    <NavCountsProvider value={counts}>
    <div className="@container flex h-dvh w-full">
      <SkipLink />
      <SideNav merchantId={ownId} open={menuOpen} modal={modal} onClose={closeMenu} onNavigate={followLink} />
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-12 shrink-0 items-center gap-2 border-b border-rule bg-sheet px-3 @min-[calc(72rem_-_272px)]:hidden">
          <Button ref={menuButton} variant="ghost" onClick={() => setMenuOpen(true)} aria-label={t.shell.openMenu} title={t.shell.openMenu}>
            <MenuIcon />
          </Button>
          <BrandMark />
        </header>
        {signOutError && (
          <div role="alert" className="bg-danger-bg px-4 py-1.5 text-[0.8125rem] text-danger">
            <span className="font-semibold">{t.shell.topBar.signOutFailed}</span> <span>{t.common.errors[signOutError]}</span>
          </div>
        )}
        <main
          id="main"
          ref={main}
          tabIndex={-1}
          onScroll={(e) => positions.current.set(pageKey, e.currentTarget.scrollTop)}
          className="page-area focus-target flex min-h-0 min-w-0 flex-1 flex-col overflow-y-auto px-4 py-4 sm:px-7 sm:py-4"
        >
          {/* A screen that fails leaves the navigation working; moving to another address resets it. */}
          {/* The header stays in place while the session loads and while a screen changes, so the AI note is one element. */}
          <ScreenHeader title={barred ? t.shell.noAccess.title : titleOf(t, pathname)} crumbRef={setCrumb} titleRef={setTitle} />
          {refreshFailed && (
            <p role="status" className="mb-3 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-control bg-band px-3 py-1.5 text-[0.8125rem] text-muted">
              <span>{t.shell.refreshFailed.message}</span>
              <Button onClick={() => setAttempt((n) => n + 1)}>{t.shell.refreshFailed.retry}</Button>
            </p>
          )}
          <HeaderSlotsProvider value={slots}>
            {/* What arrives for the screen (rows in place of placeholders, an error, an empty state) cross-fades in this block, unless a block inside has its own. */}
            <Swap className="flex min-w-0 flex-[1_0_auto] flex-col">
              <ErrorBoundary key={`${pathname}#${attempt}`}>
                {barred ? (
                  <EmptyState
                    alert
                    message={t.common.errors.FORBIDDEN_MERCHANT}
                    action={
                      ownId && (
                        <Link to={`/merchants/${encodeURIComponent(ownId)}/overview`} className={linkButtonClass}>
                          <span className="cap-centre">{t.shell.noAccess.home}</span>
                        </Link>
                      )
                    }
                  />
                ) : user ? (
                  outlet
                ) : (
                  <Loading shape="page" label={t.shell.loadingSession} />
                )}
              </ErrorBoundary>
            </Swap>
          </HeaderSlotsProvider>
        </main>
      </div>
    </div>
    </NavCountsProvider>
  )
}
