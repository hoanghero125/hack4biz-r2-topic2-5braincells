import { useEffect, useRef } from 'react'
import { NavLink } from 'react-router-dom'
import { BrandMark, CloseIcon, GroupIcon } from '../components/Icons'
import { trapTab } from '../focus'
import { useT } from '../i18n'
import type { Dictionary } from '../i18n'

type GroupKey = keyof Dictionary['shell']['nav']

interface Group {
  key: GroupKey
  /** Path segment under `/merchants/:merchantId/`. */
  module: string
}

const GROUPS: Group[] = [
  { key: 'dataIntake', module: 'data-intake' },
  { key: 'forecastAndOrders', module: 'orders' },
  { key: 'matching', module: 'matching' },
  { key: 'causeInvestigation', module: 'cause-investigation' },
  { key: 'proposalsAndApprovals', module: 'proposals' },
  { key: 'channelAnalysis', module: 'channel-analysis' },
]

const rowBase = 'flex min-h-9 items-center gap-2.5 rounded px-3 text-[13px] font-semibold'
const rowIdle = 'text-ink-text hover:bg-ink-raised'
const rowActive = 'bg-ink-raised text-white shadow-[inset_3px_0_0_#8fd0ff]'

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
  const drawer = useRef<HTMLDivElement>(null)
  const closeButton = useRef<HTMLButtonElement>(null)
  const dialog = modal && open

  useEffect(() => {
    if (dialog) closeButton.current?.focus()
  }, [dialog])

  const base = merchantId ? `/merchants/${encodeURIComponent(merchantId)}` : null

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
        className={`on-dark fixed inset-y-0 left-0 z-40 w-64 bg-ink text-ink-text transition-transform duration-200 lg:static lg:visible lg:translate-x-0 ${
          open ? 'visible translate-x-0' : 'invisible -translate-x-full'
        }`}
      >
      <nav aria-label={t.shell.navigationLabel} className="flex h-full flex-col">
        <div className="flex h-12 shrink-0 items-center justify-between gap-2 border-b border-white/10 px-4">
          <span className="flex items-center gap-2.5">
            <BrandMark />
            <span className="text-[17px] font-semibold tracking-tight text-white">{t.common.appName}</span>
          </span>
          <button
            type="button"
            ref={closeButton}
            onClick={onClose}
            aria-label={t.shell.closeMenu}
            title={t.shell.closeMenu}
            className="inline-flex size-8 items-center justify-center rounded text-ink-text hover:bg-ink-raised lg:hidden"
          >
            <CloseIcon />
          </button>
        </div>
        <ul className="flex-1 space-y-1 overflow-y-auto px-2 py-3">
          {GROUPS.map((group) => {
            const label = t.shell.nav[group.key]
            if (group.key === 'forecastAndOrders') {
              return (
                <li key={group.key}>
                  <div className={`${rowBase} text-ink-muted`}>
                    <GroupIcon group={group.key} />
                    <span>{label}</span>
                  </div>
                  {base && (
                    <NavLink
                      to={`${base}/orders`}
                      onClick={onNavigate}
                      className={({ isActive }) => `${rowBase} ml-6 font-medium ${isActive ? rowActive : rowIdle}`}
                    >
                      {t.shell.navItems.orders}
                    </NavLink>
                  )}
                </li>
              )
            }
            return (
              <li key={group.key}>
                {base ? (
                  <NavLink
                    to={`${base}/${group.module}`}
                    onClick={onNavigate}
                    className={({ isActive }) => `${rowBase} ${isActive ? rowActive : rowIdle}`}
                  >
                    <GroupIcon group={group.key} />
                    <span>{label}</span>
                  </NavLink>
                ) : (
                  <div className={`${rowBase} text-ink-muted`}>
                    <GroupIcon group={group.key} />
                    <span>{label}</span>
                  </div>
                )}
              </li>
            )
          })}
        </ul>
      </nav>
      </div>
    </>
  )
}
