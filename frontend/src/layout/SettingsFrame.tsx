import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { BrandMark } from '../components/BrandMark'
import { Button } from '../components/Button'
import { MenuIcon } from '../components/Icons'
import { useBelowLg } from '../focus'
import { useT } from '../i18n'
import { useSession } from '../session'
import { BankShell } from './BankShell'
import { PageHeader } from './PageHeader'
import { SideNav } from './SideNav'
import { SkipLink } from './SkipLink'
import { SettingsScreen } from '../screens/settings/SettingsScreen'

/** The merchant frame around Settings: the side bar of the business the person came from, and a content area with the page header. */
function MerchantFrame() {
  const { t } = useT()
  const { merchants, meta } = useSession()
  const state = useLocation().state as { merchantId?: string } | null
  const merchantId = state?.merchantId ?? merchants[0]?.merchantId
  const [menuOpen, setMenuOpen] = useState(false)
  const modal = useBelowLg()
  const menuButton = useRef<HTMLButtonElement>(null)
  const main = useRef<HTMLElement>(null)
  useEffect(() => {
    main.current?.querySelector<HTMLElement>('h1')?.focus({ preventScroll: true })
  }, [])
  const closeMenu = () => {
    setMenuOpen(false)
    menuButton.current?.focus()
  }
  return (
    <div className="flex h-dvh w-full">
      <SkipLink />
      <SideNav merchantId={merchantId} open={menuOpen} modal={modal} onClose={closeMenu} onNavigate={() => setMenuOpen(false)} />
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-12 shrink-0 items-center gap-2 border-b border-rule bg-sheet px-3 lg:hidden">
          <Button ref={menuButton} variant="ghost" onClick={() => setMenuOpen(true)} aria-label={t.shell.openMenu} title={t.shell.openMenu}>
            <MenuIcon />
          </Button>
          <BrandMark />
        </header>
        <main id="main" ref={main} tabIndex={-1} className="focus-target flex min-h-0 min-w-0 flex-1 flex-col overflow-y-auto px-4 py-4 sm:px-7 sm:py-4">
          <PageHeader title={t.settings.title} meta={meta} />
          <SettingsScreen />
        </main>
      </div>
    </div>
  )
}

/** Settings at `/settings`: inside the side bar for a business user, inside the bank staff bar for bank staff. */
export function SettingsFrame() {
  const { t } = useT()
  const { user, meta } = useSession()
  if (user?.role === 'BANK_STAFF') {
    return (
      <BankShell>
        <div className="mx-auto w-full max-w-4xl">
          <PageHeader title={t.settings.title} meta={meta} />
          <SettingsScreen />
        </div>
      </BankShell>
    )
  }
  return <MerchantFrame />
}
