import { useEffect, useRef, useState } from 'react'
import { Outlet, useLocation, useParams } from 'react-router-dom'
import { ErrorBoundary } from '../components/ErrorBoundary'
import { useBelowLg } from '../focus'
import { useT } from '../i18n'
import { useSession } from '../session'
import { AiBanner } from './AiBanner'
import { SideNav } from './SideNav'
import { SkipLink } from './SkipLink'
import { TopBar } from './TopBar'

/** Left navigation, slim top bar, AI banner and the content area for a signed-in merchant screen. */
export function Shell() {
  const { t } = useT()
  const { merchantId } = useParams()
  const { pathname } = useLocation()
  const { user, meta, signOutError } = useSession()
  const [menuOpen, setMenuOpen] = useState(false)
  const modal = useBelowLg()
  const menuButton = useRef<HTMLButtonElement>(null)
  const main = useRef<HTMLElement>(null)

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
    <div className="flex h-dvh w-full">
      <SkipLink />
      <SideNav
        merchantId={merchantId}
        open={menuOpen}
        modal={modal}
        onClose={closeMenu}
        onNavigate={followLink}
      />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar merchantId={merchantId} onOpenMenu={() => setMenuOpen(true)} menuButtonRef={menuButton} />
        <AiBanner meta={meta} />
        {signOutError && (
          <div role="alert" className="border-b border-rule bg-alert-bg px-4 py-1.5 text-[13px] text-alert-text">
            <span className="font-semibold">{t.shell.topBar.signOutFailed}</span> <span>{t.common.errors[signOutError]}</span>
          </div>
        )}
        <main
          id="main"
          ref={main}
          tabIndex={-1}
          className="focus-target flex min-h-0 min-w-0 flex-1 flex-col overflow-y-auto p-3 sm:p-4"
        >
          {/* A screen that fails leaves the top bar and navigation working; moving to another address resets it. */}
          <ErrorBoundary key={pathname}>
            {user ? (
              <Outlet />
            ) : (
              <p role="status" className="text-muted">
                {t.shell.loadingSession}
              </p>
            )}
          </ErrorBoundary>
        </main>
      </div>
    </div>
  )
}
