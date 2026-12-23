import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react'
import { Button } from '../components/Button'
import { Dialog } from '../components/Dialog'
import { GearIcon, SignOutIcon, UpDownIcon } from '../components/Icons'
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

/** How long the menu takes to leave (index.css, .menu-motion[data-leaving]); 0 when motion is reduced. */
function menuExitMs(): number {
  return typeof window.matchMedia === 'function' && !window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 100 : 0
}

type Menu = 'closed' | 'open' | 'leaving'

/**
 * Who is signed in, as one button: initials, the name, the role, and a chevron. Pressing it opens a small menu
 * anchored to it, with Settings and Sign out, the way the account row of a modern web app works. The side bar
 * opens the menu upwards; the bank staff bar (`inline`) opens it downwards.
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
  /** The signed-in account's own name. The API gives it in one language only, so it is kept for assistive technology, not shown. */
  accountName?: string
  role: string
  onSignOut: () => void
  /** In a top bar: the menu opens below the button, aligned to its right edge. */
  inline?: boolean
}) {
  const { t } = useT()
  const menuId = useId()
  const button = useRef<HTMLButtonElement>(null)
  const menu = useRef<HTMLDivElement>(null)
  const wrap = useRef<HTMLDivElement>(null)
  const [state, setState] = useState<Menu>('closed')
  const [focusOn, setFocusOn] = useState<'first' | 'last'>('first')
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [asking, setAsking] = useState(false)
  const open = state === 'open'

  const items = () => [...(menu.current?.querySelectorAll<HTMLElement>('[role="menuitem"]') ?? [])]

  const close = (refocus: boolean) => {
    if (state !== 'open') return
    if (refocus) button.current?.focus()
    const ms = menuExitMs()
    if (ms === 0) {
      setState('closed')
      return
    }
    setState('leaving')
  }

  useEffect(() => {
    if (state !== 'leaving') return
    const timer = window.setTimeout(() => setState('closed'), menuExitMs())
    return () => window.clearTimeout(timer)
  }, [state])

  // Focus goes into the menu as it opens: the first item, or the last when it was opened with arrow Up.
  useEffect(() => {
    if (!open) return
    const list = items()
    ;(focusOn === 'last' ? list[list.length - 1] : list[0])?.focus()
  }, [open, focusOn])

  // A press anywhere outside the button and the menu closes it.
  useEffect(() => {
    if (!open) return
    const onDown = (e: PointerEvent) => {
      if (!wrap.current?.contains(e.target as Node)) close(false)
    }
    document.addEventListener('pointerdown', onDown)
    return () => document.removeEventListener('pointerdown', onDown)
  })

  const openMenu = (at: 'first' | 'last') => {
    setFocusOn(at)
    setState('open')
  }

  const onButtonKey = (e: KeyboardEvent<HTMLButtonElement>) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault()
      openMenu(e.key === 'ArrowUp' ? 'last' : 'first')
    }
  }

  const onMenuKey = (e: KeyboardEvent<HTMLDivElement>) => {
    const list = items()
    const at = list.indexOf(document.activeElement as HTMLElement)
    const go = (i: number) => {
      e.preventDefault()
      list[(i + list.length) % list.length]?.focus()
    }
    if (e.key === 'ArrowDown') go(at + 1)
    else if (e.key === 'ArrowUp') go(at - 1)
    else if (e.key === 'Home') go(0)
    else if (e.key === 'End') go(list.length - 1)
    else if (e.key === 'Escape') {
      e.preventDefault()
      close(true)
    } else if (e.key === 'Tab') close(false)
  }

  const choose = (then: () => void) => {
    setState('closed')
    then()
  }

  const item =
    'flex h-9 w-full items-center gap-2.5 rounded-[6px] px-2.5 text-left text-[0.8125rem] font-medium text-text outline-none transition-colors duration-100 hover:bg-tint focus-visible:bg-tint'

  return (
    <div ref={wrap} data-nav-foot className={`relative ${inline ? '' : 'w-full'}`}>
      <button
        ref={button}
        type="button"
        title={title}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => (open ? close(false) : openMenu('first'))}
        onKeyDown={onButtonKey}
        className={`group flex min-w-0 items-center gap-2.5 rounded-control text-left transition-colors duration-150 hover:bg-tint aria-expanded:bg-tint ${
          inline ? 'py-1 pl-1 pr-2' : 'w-full px-2 py-1.5'
        }`}
      >
        <span className="grid size-8 flex-none place-items-center rounded-full bg-accent-soft text-xs font-semibold text-brand" aria-hidden="true">
          <span className="cap-centre">{initials(name)}</span>
        </span>
        <span className="min-w-0 flex-1">
          <span title={name} className="block truncate text-[0.8125rem] font-semibold leading-[1.125rem]">
            {name}
          </span>
          <span className="block truncate text-xs leading-4 text-muted">{role}</span>
          {accountName && <span className="sr-only">{accountName}</span>}
        </span>
        <UpDownIcon className="flex-none text-muted transition-colors duration-150 group-hover:text-text" />
      </button>

      {state !== 'closed' && (
        <div
          ref={menu}
          id={menuId}
          role="menu"
          aria-label={t.shell.accountMenu}
          data-leaving={state === 'leaving' ? '' : undefined}
          onKeyDown={onMenuKey}
          className={`menu-motion absolute z-50 rounded-card border border-rule bg-sheet p-1 shadow-menu ${
            inline ? 'right-0 top-full mt-2 w-60 origin-top-right' : 'bottom-full left-0 right-0 mb-2'
          }`}
        >
          <button type="button" role="menuitem" tabIndex={-1} className={item} onClick={() => choose(() => setSettingsOpen(true))}>
            <GearIcon className="text-muted" />
            <span className="cap-centre">{t.settings.open}</span>
          </button>
          <div role="separator" className="mx-1 my-1 h-px bg-rule" />
          <button type="button" role="menuitem" tabIndex={-1} className={item} onClick={() => choose(() => setAsking(true))}>
            <SignOutIcon className="text-muted" />
            <span className="cap-centre">{t.shell.topBar.signOut}</span>
          </button>
        </div>
      )}

      <SettingsDialog open={settingsOpen} onClose={() => setSettingsOpen(false)} onClosed={() => button.current?.focus()} />
      <Dialog
        title={t.shell.signOutAsk.title}
        open={asking}
        onClose={() => setAsking(false)}
        onClosed={() => button.current?.focus()}
        actions={
          <>
            <Button data-autofocus onClick={() => setAsking(false)}>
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
