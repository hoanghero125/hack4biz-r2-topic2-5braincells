import { useEffect, useRef, useState } from 'react'
import { Button } from '../components/Button'
import { Dialog } from '../components/Dialog'
import { GearIcon, SignOutIcon } from '../components/Icons'
import { SettingsDialog } from '../screens/settings/SettingsDialog'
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
  inline,
}: {
  name: string
  title?: string
  /** The signed-in account's own name, kept for assistive technology and the page text, not shown beside the role. */
  accountName?: string
  role: string
  onSignOut: () => void
  /** The two buttons sit on the line of the name (a wide bar); by default they take a line of their own, so the name keeps its width. */
  inline?: boolean
}) {
  const { t } = useT()
  const [asking, setAsking] = useState(false)
  const opener = useRef<HTMLButtonElement>(null)
  /** Closes the question and gives the focus back to the button that asked it. */
  const refocus = useRef(false)
  const stay = () => {
    refocus.current = true
    setAsking(false)
  }
  const [settingsOpen, setSettingsOpen] = useState(false)
  const gear = useRef<HTMLButtonElement>(null)
  const refocusGear = useRef(false)
  const closeSettings = () => {
    refocusGear.current = true
    setSettingsOpen(false)
  }
  // Settings opens over the screen and goes back to the gear that asked for it.
  useEffect(() => {
    if (settingsOpen || !refocusGear.current) return
    refocusGear.current = false
    gear.current?.focus()
  }, [settingsOpen])
  // The page behind an open modal dialog cannot take focus, so the button gets it once the dialog is gone.
  useEffect(() => {
    if (asking || !refocus.current) return
    refocus.current = false
    opener.current?.focus()
  }, [asking])
  const iconButton = 'inline-flex size-8 flex-none items-center justify-center rounded-control text-muted transition-colors duration-150 hover:bg-tint hover:text-text'
  const labelButton = 'inline-flex h-8 min-w-0 flex-1 items-center gap-2 rounded-control px-2 text-[0.8125rem] font-medium text-muted transition-colors duration-150 hover:bg-tint hover:text-text'
  const gearButton = (
    <button
      type="button"
      ref={gear}
      onClick={() => setSettingsOpen(true)}
      aria-label={inline ? t.settings.open : undefined}
      aria-haspopup="dialog"
      title={t.settings.open}
      className={inline ? iconButton : labelButton}
    >
      <GearIcon />
      {!inline && <span className="truncate">{t.settings.open}</span>}
    </button>
  )
  const signOutButton = (
    <button
      type="button"
      ref={opener}
      onClick={() => setAsking(true)}
      aria-label={inline ? t.shell.topBar.signOut : undefined}
      title={t.shell.topBar.signOut}
      className={inline ? iconButton : labelButton}
    >
      <SignOutIcon />
      {!inline && <span className="truncate">{t.shell.topBar.signOut}</span>}
    </button>
  )
  return (
    <div data-nav-foot title={title} className={inline ? 'flex items-center gap-2.5' : 'flex flex-col gap-2'}>
      <div className="flex min-w-0 flex-1 items-center gap-2.5">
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
      </div>
      {inline ? (
        <>
          {gearButton}
          {signOutButton}
        </>
      ) : (
        <div className="flex gap-1">
          {gearButton}
          {signOutButton}
        </div>
      )}
      <SettingsDialog open={settingsOpen} onClose={closeSettings} />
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
