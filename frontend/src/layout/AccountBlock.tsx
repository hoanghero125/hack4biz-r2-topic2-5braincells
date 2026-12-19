import { useEffect, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Button } from '../components/Button'
import { Dialog } from '../components/Dialog'
import { GearIcon, SignOutIcon } from '../components/Icons'
import { useT } from '../i18n'

/** Two letters for the avatar: the first letters of the first two words of the name. */
function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word.charAt(0).toUpperCase())
    .join('')
}

/**
 * Who is signed in, as one compact block: initials, the name on one line (the full name is its title), the role on a
 * second line, and the sign-out button as an icon with its label as a tooltip. The side bar and the bank staff bar both use it.
 */
export function AccountBlock({
  name,
  title,
  accountName,
  role,
  onSignOut,
  fromMerchantId,
}: {
  name: string
  title?: string
  /** The signed-in account's own name, kept for assistive technology and the page text, not shown beside the role. */
  accountName?: string
  role: string
  onSignOut: () => void
  /** The business whose pages Settings returns to. */
  fromMerchantId?: string
}) {
  const { t } = useT()
  const onSettings = useLocation().pathname === '/settings'
  const [asking, setAsking] = useState(false)
  const opener = useRef<HTMLButtonElement>(null)
  /** Closes the question and gives the focus back to the button that asked it. */
  const refocus = useRef(false)
  const stay = () => {
    refocus.current = true
    setAsking(false)
  }
  // The page behind an open modal dialog cannot take focus, so the button gets it once the dialog is gone.
  useEffect(() => {
    if (asking || !refocus.current) return
    refocus.current = false
    opener.current?.focus()
  }, [asking])
  return (
    <div data-nav-foot title={title} className="flex items-center gap-2.5">
      <span className="grid size-8 flex-none place-items-center rounded-full bg-accent-soft text-xs font-semibold text-brand" aria-hidden="true">
        {initials(name)}
      </span>
      <div className="min-w-0 flex-1">
        <p title={name} className="m-0 truncate text-[0.8125rem] font-semibold leading-[1.125rem]">
          {name}
        </p>
        <p className="m-0 truncate text-xs leading-4 text-muted">{role}</p>
        {accountName && <span className="sr-only">{accountName}</span>}
      </div>
      <Link
        to="/settings"
        state={fromMerchantId ? { merchantId: fromMerchantId } : undefined}
        aria-label={t.settings.open}
        aria-current={onSettings ? 'page' : undefined}
        title={t.settings.open}
        className={`inline-flex size-8 flex-none items-center justify-center rounded-control transition-colors duration-150 hover:bg-tint hover:text-text ${onSettings ? 'bg-tint text-text' : 'text-muted'}`}
      >
        <GearIcon />
      </Link>
      <button
        type="button"
        ref={opener}
        onClick={() => setAsking(true)}
        aria-label={t.shell.topBar.signOut}
        title={t.shell.topBar.signOut}
        className="inline-flex size-8 flex-none items-center justify-center rounded-control text-muted transition-colors duration-150 hover:bg-tint hover:text-text"
      >
        <SignOutIcon />
      </button>
      <Dialog
        title={t.shell.signOutAsk.title}
        open={asking}
        onClose={stay}
        actions={
          <>
            <Button data-autofocus onClick={stay}>
              {t.shell.signOutAsk.stay}
            </Button>
            <Button
              variant="primary"
              onClick={() => {
                setAsking(false)
                onSignOut()
              }}
            >
              {t.shell.signOutAsk.confirm}
            </Button>
          </>
        }
      />
    </div>
  )
}
