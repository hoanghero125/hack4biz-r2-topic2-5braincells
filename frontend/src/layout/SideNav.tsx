import { useEffect, useId, useRef, type ReactElement, type ReactNode } from 'react'
import { NavLink } from 'react-router-dom'
import { BrandMark } from '../components/BrandMark'
import { ChannelsIcon, CloseIcon, CreditsIcon, OrdersIcon, OverviewIcon, PeriodIcon, ProposalsIcon, WatchingIcon, WorkIcon } from '../components/Icons'
import { useDataCache } from '../dataCache'
import { trapTab } from '../focus'
import { useT } from '../i18n'
import type { Dictionary } from '../i18n'
import { pick } from '../i18n/lookup'
import { warm } from '../screens/prefetch'
import { useSession } from '../session'
import { AccountBlock } from './AccountBlock'
import { AiNote } from './AiNote'
import { useNavCounts } from './NavCounts'

type EntryKey = keyof Dictionary['shell']['nav']

interface Entry {
  key: EntryKey
  /** Path segment under `/merchants/:merchantId/`. */
  path: string
  icon: ReactElement
}

type GroupKey = keyof Dictionary['shell']['navGroups']

/** One entry for each screen that exists, in three groups: follow the money, act on it, analyse it. */
const GROUPS: { key: GroupKey; entries: Entry[] }[] = [
  {
    key: 'money',
    entries: [
      { key: 'overview', path: 'overview', icon: <OverviewIcon /> },
      { key: 'orders', path: 'orders', icon: <OrdersIcon /> },
      { key: 'watching', path: 'watching', icon: <WatchingIcon /> },
      { key: 'period', path: 'period-revenue', icon: <PeriodIcon /> },
    ],
  },
  {
    key: 'act',
    entries: [
      { key: 'work', path: 'work', icon: <WorkIcon /> },
      { key: 'credits', path: 'credits', icon: <CreditsIcon /> },
      { key: 'proposals', path: 'proposals', icon: <ProposalsIcon /> },
    ],
  },
  { key: 'analyse', entries: [{ key: 'channels', path: 'channels', icon: <ChannelsIcon /> }] },
]

/** How long a pointer rests on an entry before the page behind it is read ahead. */
const HOVER_INTENT_MS = 100

const rowBase = 'flex h-9 items-center gap-2 whitespace-nowrap rounded-control border px-2 text-[0.8125rem] font-medium transition-colors duration-150'
const rowIdle = 'border-transparent text-text hover:bg-tint'
const rowActive = 'border-accent-edge bg-accent-soft text-brand'

/** A quiet heading and the list of entries under it. */
function NavGroup({ title, children }: { title: string; children: ReactNode }) {
  const id = useId()
  return (
    <div role="group" aria-labelledby={id} className="flex flex-col gap-0.5">
      <p id={id} className="m-0 px-2 pb-1 text-xs font-semibold text-muted">
        {title}
      </p>
      <ul className="m-0 flex list-none flex-col gap-0.5 p-0">{children}</ul>
    </div>
  )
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
  const { client, user, merchants, signOut, meta } = useSession()
  const cache = useDataCache()
  const drawer = useRef<HTMLDivElement>(null)
  const closeButton = useRef<HTMLButtonElement>(null)
  const dialog = modal && open
  // A pointer that rests on an entry for a moment is about to open it: read what the page needs first.
  const intent = useRef<number | undefined>(undefined)
  const stopWanting = () => window.clearTimeout(intent.current)
  const wantsToOpen = (read: () => void) => {
    stopWanting()
    intent.current = window.setTimeout(read, HOVER_INTENT_MS)
  }
  useEffect(() => () => window.clearTimeout(intent.current), [])
  const counts = useNavCounts()
  /** The number beside an entry, when it has one and it is not zero. */
  const count = (key: EntryKey): number | null => {
    const n = key === 'work' ? counts.work : key === 'proposals' ? counts.proposals : key === 'credits' ? counts.credits : null
    return n !== null && n > 0 ? n : null
  }

  useEffect(() => {
    if (dialog) closeButton.current?.focus()
  }, [dialog])

  const base = merchantId ? `/merchants/${encodeURIComponent(merchantId)}` : null
  const tradeName = merchants.find((m) => m.merchantId === merchantId)?.tradeName ?? t.common.emptyValue

  return (
    <>
      {/* The backdrop and the drawer come and go together: the drawer slides, the backdrop fades, both in 200 ms. */}
      <div
        aria-hidden="true"
        data-scrim
        onClick={onClose}
        className={`fixed inset-0 z-30 bg-scrim transition-[opacity,visibility] duration-200 @min-[calc(72rem_-_272px)]:hidden ${open ? 'visible opacity-100' : 'invisible opacity-0'}`}
      />
      {/* The side bar is fixed from calc(72rem - 272px): 1024 px at the default 18 px text, 1312 px at Extra large, so large text keeps room for the content. */}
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
        className={`fixed inset-y-0 left-0 z-40 w-64 border-r border-rule bg-sheet duration-200 ease-out @min-[calc(72rem_-_272px)]:static @min-[calc(72rem_-_272px)]:visible @min-[calc(72rem_-_272px)]:translate-x-0 ${
          // It is visible from the first frame of opening, so the focus can move into it; on closing it stays drawn until it has slid out.
          open ? 'visible translate-x-0 transition-[translate]' : 'invisible -translate-x-full transition-[translate,visibility]'
        }`}
      >
        <nav aria-label={t.shell.navigationLabel} className="flex h-full flex-col px-2 pb-4 pt-5">
          <div className="flex items-center justify-between gap-2 pb-3">
            <BrandMark />
            <button
              type="button"
              ref={closeButton}
              onClick={onClose}
              aria-label={t.shell.closeMenu}
              title={t.shell.closeMenu}
              className="inline-flex size-8 items-center justify-center rounded-control text-muted hover:bg-tint @min-[calc(72rem_-_272px)]:hidden"
            >
              <CloseIcon />
            </button>
          </div>
          {/* On a short window with large text the entries scroll here, so the account at the foot always stays in reach. */}
          <div className="-mx-1 flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto px-1 [scrollbar-width:thin]">
            {GROUPS.map((group) => (
              <NavGroup key={group.key} title={t.shell.navGroups[group.key]}>
                {group.entries.map((entry) => (
                  <li key={entry.key}>
                    {base ? (
                      <NavLink
                        to={`${base}/${entry.path}`}
                        onClick={onNavigate}
                        onMouseEnter={() => cache && merchantId && wantsToOpen(() => warm(client, cache, merchantId, entry.path))}
                        onMouseLeave={stopWanting}
                        className={({ isActive }) => `${rowBase} ${isActive ? rowActive : rowIdle}`}
                      >
                        <span className="flex-none">{entry.icon}</span>
                        {/* The clipping box reaches 0.1em past the words, where the bar of a Đ starts; the label keeps its place. */}
                        <span className="-mx-[0.1em] min-w-0 flex-1 truncate px-[0.1em]">{t.shell.nav[entry.key]}</span>
                        {count(entry.key) !== null && (
                          <span
                            data-count-badge
                            className="flex h-5 flex-none items-center gap-1 rounded-full bg-band px-1.5 text-xs font-semibold tabular-nums text-text"
                          >
                            <span data-count-dot aria-hidden="true" className="size-1.5 rounded-full bg-amber" />
                            <span className="cap-centre">{count(entry.key)}</span>
                          </span>
                        )}
                      </NavLink>
                    ) : (
                      <span className={`${rowBase} ${rowIdle}`}>
                        <span className="flex-none">{entry.icon}</span>
                        <span className="-mx-[0.1em] min-w-0 flex-1 truncate px-[0.1em]">{t.shell.nav[entry.key]}</span>
                      </span>
                    )}
                  </li>
                ))}
              </NavGroup>
            ))}
          </div>
          {/* The foot's dot and avatar start on the icons' left edge: the same 8 px inset as an entry. */}
          <div className="shrink-0 pt-3">
            <AiNote meta={meta} stacked />
            <div className="border-t border-rule pt-2">
              <AccountBlock
                name={tradeName}
                title={user ? `${tradeName} · ${user.displayName}` : tradeName}
                accountName={user?.displayName}
                role={user ? pick(t.common.roles, user.role, t.common.unknownRole) : ''}
                onSignOut={signOut}
              />
            </div>
          </div>
        </nav>
      </div>
    </>
  )
}
