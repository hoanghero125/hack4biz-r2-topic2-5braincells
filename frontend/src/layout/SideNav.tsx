import { useEffect, useRef } from 'react'
import { NavLink } from 'react-router-dom'
import { BrandMark } from '../components/BrandMark'
import { Button } from '../components/Button'
import { CloseIcon } from '../components/Icons'
import { trapTab } from '../focus'
import { useT } from '../i18n'
import type { Dictionary } from '../i18n'
import { pick } from '../i18n/lookup'
import { useSession } from '../session'
import { useNavCounts } from './NavCounts'

type EntryKey = keyof Dictionary['shell']['nav']

interface Entry {
  key: EntryKey
  /** Path segment under `/merchants/:merchantId/`. */
  path: string
}

/** One entry for each screen that exists. */
const ENTRIES: Entry[] = [
  { key: 'overview', path: 'overview' },
  { key: 'orders', path: 'orders' },
  { key: 'work', path: 'work' },
  { key: 'watching', path: 'watching' },
  { key: 'proposals', path: 'proposals' },
  { key: 'channels', path: 'channels' },
]

const rowBase = 'flex h-9 items-center justify-between gap-2 rounded-control border px-2.5 text-sm transition-colors duration-150'
const rowIdle = 'border-transparent font-medium text-text hover:bg-tint'
const rowActive = 'border-accent-edge bg-accent-soft font-semibold text-brand'

/** Two letters for the avatar: the first letters of the first two words of the trade name. */
function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word.charAt(0).toUpperCase())
    .join('')
}

export function SideNav({
  merchantId,
  open,
  modal,
  onClose,
  onNavigate,
}: {
  merchantId: string | undefined
  open: boolean
  /** Below `lg` the open menu covers the screen and behaves as a modal dialog. */
  modal: boolean
  /** Closes the menu and gives focus back to the button that opened it. */
  onClose: () => void
  /** Closes the menu after a link was followed. */
  onNavigate: () => void
}) {
  const { t } = useT()
  const { user, merchants, signOut } = useSession()
  const drawer = useRef<HTMLDivElement>(null)
  const closeButton = useRef<HTMLButtonElement>(null)
  const dialog = modal && open
  const counts = useNavCounts()
  /** The number beside an entry, when it has one and it is not zero. */
  const count = (key: EntryKey): number | null => {
    const n = key === 'work' ? counts.work : key === 'proposals' ? counts.proposals : null
    return n !== null && n > 0 ? n : null
  }

  useEffect(() => {
    if (dialog) closeButton.current?.focus()
  }, [dialog])

  const base = merchantId ? `/merchants/${encodeURIComponent(merchantId)}` : null
  const tradeName = merchants.find((m) => m.merchantId === merchantId)?.tradeName ?? t.common.emptyValue

  return (
    <>
      {open && <div aria-hidden="true" onClick={onClose} className="fixed inset-0 z-30 bg-black/50 lg:hidden" />}
      <div
        ref={drawer}
        role={dialog ? 'dialog' : undefined}
        aria-modal={dialog ? true : undefined}
        aria-label={dialog ? t.shell.navigationLabel : undefined}
        onKeyDown={(e) => {
          if (!dialog) return
          if (e.key === 'Escape') onClose()
          else if (drawer.current) trapTab(e, drawer.current)
        }}
        className={`fixed inset-y-0 left-0 z-40 w-[248px] border-r border-rule bg-sheet transition-transform duration-200 lg:static lg:visible lg:translate-x-0 ${
          open ? 'visible translate-x-0' : 'invisible -translate-x-full'
        }`}
      >
        <nav aria-label={t.shell.navigationLabel} className="flex h-full flex-col px-3 pb-4 pt-5">
          <div className="flex items-center justify-between gap-2 pb-3">
            <BrandMark />
            <button
              type="button"
              ref={closeButton}
              onClick={onClose}
              aria-label={t.shell.closeMenu}
              title={t.shell.closeMenu}
              className="inline-flex size-8 items-center justify-center rounded-control text-muted hover:bg-tint lg:hidden"
            >
              <CloseIcon />
            </button>
          </div>
          <ul className="m-0 flex list-none flex-col gap-0.5 p-0">
            {ENTRIES.map((entry) => (
              <li key={entry.key}>
                {base ? (
                  <NavLink
                    to={`${base}/${entry.path}`}
                    onClick={onNavigate}
                    className={({ isActive }) => `${rowBase} ${isActive ? rowActive : rowIdle}`}
                  >
                    {t.shell.nav[entry.key]}
                    {count(entry.key) !== null && (
                      <span className="flex items-center gap-1 text-xs font-semibold text-muted">
                        <span data-count-dot aria-hidden="true" className="size-1.5 rounded-full bg-amber" />
                        {count(entry.key)}
                      </span>
                    )}
                  </NavLink>
                ) : (
                  <span className={`${rowBase} ${rowIdle}`}>{t.shell.nav[entry.key]}</span>
                )}
              </li>
            ))}
          </ul>
          <div className="mt-auto flex flex-col gap-2.5 border-t border-rule px-2 pt-3.5">
            <div className="flex items-center gap-2.5">
              <span className="grid size-8 flex-none place-items-center rounded-full bg-accent-soft text-xs font-semibold text-brand" aria-hidden="true">
                {initials(tradeName)}
              </span>
              <div className="min-w-0">
                <p className="m-0 break-words text-[13px] font-semibold leading-[18px]">{tradeName}</p>
                <p className="m-0 break-words text-xs leading-4 text-muted">
                  {user?.displayName} · {user && pick(t.common.roles, user.role, t.common.unknownRole)}
                </p>
              </div>
            </div>
            <Button variant="ghost" onClick={signOut} className="justify-start">
              {t.shell.topBar.signOut}
            </Button>
          </div>
        </nav>
      </div>
    </>
  )
}
