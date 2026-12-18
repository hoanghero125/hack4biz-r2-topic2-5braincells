import { useEffect, useMemo, useRef, useState } from 'react'
import { Outlet, useLocation, useParams } from 'react-router-dom'
import { BrandMark } from '../components/BrandMark'
import { Button } from '../components/Button'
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

/** The title of the screen an address opens: the overview, the orders list, or the note that a screen is not ready. */
function titleOf(t: Dictionary, pathname: string): string | null {
  const [, , , screen, detail] = pathname.split('/')
  if (screen === 'overview' && detail === undefined) return t.overview.title
  if (screen === 'orders' && detail === undefined) return t.orders.title
  if (screen === 'work' && detail === undefined) return t.work.title
  if (screen === 'watching' && detail === undefined) return t.watching.title
  if (screen === 'proposals' && detail === undefined) return t.proposals.title
  if (screen === 'channels' && detail === undefined) return t.channels.title
  // The case file puts its own title on the page once it has read the order.
  if (screen === 'orders' && pathname.split('/').length === 5) return null
  return t.notAvailable.title
}

/** The sidebar, a slim bar with the menu button below `lg`, and the content area for a signed-in merchant screen. */
export function Shell() {
  const { t } = useT()
  const { merchantId } = useParams()
  const { pathname } = useLocation()
  const { client, user, signOutError } = useSession()
  const counts = useNavCountsState(client, merchantId, user !== null)
  const [menuOpen, setMenuOpen] = useState(false)
  const modal = useBelowLg()
  const menuButton = useRef<HTMLButtonElement>(null)
  const main = useRef<HTMLElement>(null)
  const [crumb, setCrumb] = useState<HTMLElement | null>(null)
  const [title, setTitle] = useState<HTMLElement | null>(null)
  const slots = useMemo(() => ({ crumb, title }), [crumb, title])

  // A new screen starts with focus on its content, so keyboard and screen-reader users begin there.
  useEffect(() => {
    main.current?.focus()
  }, [pathname])

  function closeMenu() {
    setMenuOpen(false)
    menuButton.current?.focus()
  }

  // Following a link lands on the content even when the address does not change (the page already open).
  function followLink() {
    setMenuOpen(false)
    main.current?.focus()
  }

  return (
    <NavCountsProvider value={counts}>
    <div className="flex h-dvh w-full">
      <SkipLink />
      <SideNav merchantId={merchantId} open={menuOpen} modal={modal} onClose={closeMenu} onNavigate={followLink} />
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-12 shrink-0 items-center gap-2 border-b border-rule bg-sheet px-3 lg:hidden">
          <Button ref={menuButton} variant="ghost" onClick={() => setMenuOpen(true)} aria-label={t.shell.openMenu} title={t.shell.openMenu}>
            <MenuIcon />
          </Button>
          <span className="flex items-center gap-2.5 text-lg font-semibold tracking-wide">
            <BrandMark />
            {t.common.appName}
          </span>
        </header>
        {signOutError && (
          <div role="alert" className="bg-danger-bg px-4 py-1.5 text-[13px] text-danger">
            <span className="font-semibold">{t.shell.topBar.signOutFailed}</span> <span>{t.common.errors[signOutError]}</span>
          </div>
        )}
        <main
          id="main"
          ref={main}
          tabIndex={-1}
          className="focus-target flex min-h-0 min-w-0 flex-1 flex-col overflow-y-auto px-4 py-4 sm:px-7 sm:py-4"
        >
          {/* A screen that fails leaves the navigation working; moving to another address resets it. */}
          {/* The header stays in place while the session loads and while a screen changes, so the language switch is one control. */}
          <ScreenHeader title={titleOf(t, pathname)} crumbRef={setCrumb} titleRef={setTitle} />
          <HeaderSlotsProvider value={slots}>
            <ErrorBoundary key={pathname}>
              {user ? (
                <Outlet />
              ) : (
                <p role="status" className="text-muted">
                  {t.shell.loadingSession}
                </p>
              )}
            </ErrorBoundary>
          </HeaderSlotsProvider>
        </main>
      </div>
    </div>
    </NavCountsProvider>
  )
}
