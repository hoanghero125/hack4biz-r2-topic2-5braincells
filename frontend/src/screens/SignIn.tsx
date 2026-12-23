import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from 'react'
import { ApiError, type ApiClient } from '../api/client'
import type { DemoUser, ErrorCode, Meta } from '../api/types'
import { BrandMark } from '../components/BrandMark'
import { counted, interpolate, useT } from '../i18n'
import { usePageTitle } from '../layout/usePageTitle'
import { pick } from '../i18n/lookup'
import { PageHeader } from '../layout/PageHeader'
import { SkipLink } from '../layout/SkipLink'
import { useSwapScope } from '../motion'
import { Loading } from './shared/states'
import { SignInPattern } from './signInPattern'

/** Letters without accents, lower case, so a search for "ke toan" finds "Kế toán". */
const fold = (s: string): string =>
  s
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .replace(/Đ/g, 'D')
    .toLowerCase()

type Users = { status: 'loading' } | { status: 'ready'; users: DemoUser[] } | { status: 'error'; code: ErrorCode }

export function SignIn({
  client,
  meta,
  onSignIn,
}: {
  client: ApiClient
  meta: Meta | null
  /** Resolves false when the user has no merchant to open. */
  onSignIn: (userId: string) => Promise<boolean>
}) {
  const { t } = useT()
  usePageTitle(t.signIn.title)
  const [users, setUsers] = useState<Users>({ status: 'loading' })
  const [busy, setBusy] = useState<string | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  // The list follows the search box through a cross-fade; the box itself shows each key at once.
  const [filter, setFilter] = useState('')
  const [usersRef, swapUsers] = useSwapScope()
  const [listRef, swapList] = useSwapScope()
  const search = useRef<HTMLInputElement>(null)
  const list = useRef<HTMLDivElement>(null)
  const searchId = useId()

  // The search box takes the focus as soon as the list is there to search.
  useEffect(() => {
    if (users.status === 'ready') search.current?.focus()
  }, [users.status])

  useEffect(() => {
    let cancelled = false
    client
      .getDemoUsers()
      .then((list) => !cancelled && swapUsers(() => setUsers({ status: 'ready', users: list.data })))
      .catch((e: unknown) => !cancelled && swapUsers(() => setUsers({ status: 'error', code: e instanceof ApiError ? e.code : 'INTERNAL' })))
    return () => {
      cancelled = true
    }
  }, [client, swapUsers])

  // The bank staff first, then each business in the order the API lists it; a search keeps what matches the business, the name or the role.
  const groups = useMemo(() => {
    if (users.status !== 'ready') return []
    const byKey = new Map<string, { key: string; title: string; label: string; users: DemoUser[] }>()
    for (const u of users.users) {
      const key = u.merchantId ?? ''
      if (!byKey.has(key)) byKey.set(key, { key, title: u.merchantId === null ? t.signIn.bankGroup : interpolate(t.signIn.business, { id: u.merchantId }), label: u.merchantId ?? t.signIn.bankGroup, users: [] })
      byKey.get(key)!.users.push(u)
    }
    const all = [...byKey.values()].sort((a, b) => Number(a.key !== '') - Number(b.key !== ''))
    const q = fold(filter.trim())
    if (q === '') return all
    return all
      .map((g) => (fold(g.title).includes(q) ? g : { ...g, users: g.users.filter((u) => fold(`${u.displayName} ${pick(t.common.roles, u.role, t.common.unknownRole)}`).includes(q)) }))
      .filter((g) => g.users.length > 0)
  }, [users, filter, t])
  const shown = groups.reduce((n, g) => n + g.users.length, 0)

  /** Arrow keys walk the search box and the accounts in one line. */
  function walk(e: KeyboardEvent<HTMLDivElement>) {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return
    const stops: HTMLElement[] = [...(search.current ? [search.current] : []), ...(list.current?.querySelectorAll<HTMLElement>('button:not([disabled])') ?? [])]
    const at = stops.indexOf(document.activeElement as HTMLElement)
    if (at < 0) return
    e.preventDefault()
    stops[Math.min(Math.max(at + (e.key === 'ArrowDown' ? 1 : -1), 0), stops.length - 1)]?.focus()
  }

  async function choose(userId: string) {
    setBusy(userId)
    setProblem(null)
    try {
      const hasMerchant = await onSignIn(userId)
      if (!hasMerchant) setProblem(t.signIn.noMerchant)
    } catch (e) {
      setProblem(t.common.errors[e instanceof ApiError ? e.code : 'INTERNAL'])
    } finally {
      setBusy(null)
    }
  }

  return (
    // On a wide screen the page itself never scrolls: the green panel, the heading and the search stay put, and only the
    // list of accounts scrolls inside its own box. On a narrow screen the page scrolls as usual.
    <div className="h-dvh overflow-y-auto xl:overflow-hidden">
      <SkipLink />
      <div className="grid min-h-full xl:h-full xl:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        {/* The product, said once, on the brand colour; on a narrow screen the logo and the line sit above the form instead. */}
        {/* The panel keeps the deep brand green in both themes, so the white logo and the lime ticks always sit on it. */}
        <aside data-preview="light" className="relative hidden overflow-hidden bg-brand px-12 py-12 text-on-brand xl:flex xl:flex-col xl:justify-between">
          <SignInPattern />
          <div className="relative -ml-2.5">
            <BrandMark size="lg" onDark />
          </div>
          <div className="relative max-w-md">
            <p className="m-0 font-display text-[1.75rem] leading-9">{t.signIn.tagline}</p>
            <ul className="m-0 mt-8 list-none space-y-4 p-0">
              {t.signIn.points.map((point) => (
                <li key={point} className="flex gap-3 text-[0.9375rem] leading-6">
                  {/* A tick on a lime disc: the point reads as done, clear against the green. */}
                  <span aria-hidden className="mt-0.5 grid size-5 flex-none place-items-center rounded-full bg-accent-soft text-brand">
                    <svg viewBox="0 0 12 12" className="size-3" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                      <path d="M2.5 6.25 5 8.5 9.5 3.5" />
                    </svg>
                  </span>
                  {point}
                </li>
              ))}
            </ul>
          </div>
        </aside>

        <main id="main" tabIndex={-1} className="focus-target flex min-w-0 flex-col px-4 py-8 sm:px-10 xl:min-h-0 xl:py-12">
          <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col xl:min-h-0">
            <div className="mb-6 xl:hidden">
              <div className="-ml-2.5">
                <BrandMark size="lg" />
              </div>
              <p className="m-0 text-sm text-muted">{t.signIn.tagline}</p>
            </div>
            <PageHeader title={t.signIn.title} meta={meta} context={t.signIn.subtitle} />

            <h2 className="sr-only">{t.signIn.usersLabel}</h2>
            <div ref={usersRef} className="mt-1 flex flex-col xl:min-h-0 xl:flex-1">
              {users.status === 'loading' && <Loading shape="accounts" label={t.signIn.loadingUsers} />}
              {users.status === 'error' && (
                <p role="alert" className="rounded-control bg-danger-bg px-3 py-2 text-danger">
                  {t.common.errors[users.code]}
                </p>
              )}
              {users.status === 'ready' && users.users.length === 0 && <p className="text-muted">{t.signIn.noUsers}</p>}
              {users.status === 'ready' && users.users.length > 0 && (
                <div onKeyDown={walk} className="flex flex-col xl:min-h-0 xl:flex-1">
                  <label htmlFor={searchId} className="mb-1.5 block text-[0.8125rem] font-semibold">
                    {t.signIn.searchLabel}
                  </label>
                  <input
                    id={searchId}
                    ref={search}
                    type="search"
                    value={query}
                    onChange={(e) => {
                      const next = e.target.value
                      setQuery(next)
                      swapList(() => setFilter(next))
                    }}
                    placeholder={t.signIn.searchPlaceholder}
                    autoComplete="off"
                    className="mb-5 h-10 w-full rounded-control border border-rule-strong bg-sheet px-3 text-sm"
                  />
                  <p role="status" className="sr-only">
                    {filter.trim() !== '' && counted(shown, t.signIn.matchesOne, t.signIn.matches)}
                  </p>
                  <div ref={listRef} className="flex flex-col xl:min-h-0 xl:flex-1">
                  {shown === 0 ? (
                    <p className="text-muted">{interpolate(t.signIn.noMatch, { query: filter.trim() })}</p>
                  ) : (
                    // One sheet, one line per business: its id on the left, a button per account on the right. On a wide screen
                    // the sheet is the one part of the page that scrolls, its column heads held at the top.
                    <div ref={list} className="overflow-hidden rounded-card border border-rule bg-sheet xl:flex xl:min-h-0 xl:flex-col">
                      <div aria-hidden className="hidden border-b border-rule bg-band px-4 py-2 text-xs font-semibold text-muted sm:flex sm:gap-4">
                        <span className="sm:w-28 sm:flex-none">{t.signIn.unitColumn}</span>
                        <span>{t.signIn.accountsColumn}</span>
                      </div>
                      <div className="relative divide-y divide-rule xl:min-h-0 xl:overflow-y-auto xl:overscroll-contain">
                        {groups.map((g) => (
                          <GroupRow key={g.key} title={g.title} label={g.label} users={g.users} busy={busy} onChoose={(id) => void choose(id)} />
                        ))}
                      </div>
                    </div>
                  )}
                  </div>
                </div>
              )}
              {problem && (
                <p role="alert" className="mt-3 rounded-control bg-danger-bg px-3 py-2 text-danger">
                  {problem}
                </p>
              )}
            </div>
          </div>
        </main>
      </div>
    </div>
  )
}

function GroupRow({ title, label, users, busy, onChoose }: { title: string; label: string; users: DemoUser[]; busy: string | null; onChoose: (userId: string) => void }) {
  const headingId = useId()
  // Two accounts with one role in one business look the same, so the person's name tells them apart.
  const sameRole = (u: DemoUser) => users.filter((o) => o.role === u.role).length > 1
  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-2 px-4 py-2.5 sm:flex-row sm:items-center sm:gap-4">
      <h3 id={headingId} className="m-0 text-sm font-semibold sm:w-28 sm:flex-none">
        {/* The heading reads "Business" and the id in full; only the word "Business" is hidden, so the line shows the id alone. */}
        {title.endsWith(label) && title !== label ? (
          <>
            <span className="sr-only">{title.slice(0, -label.length).trimEnd()}</span> {label}
          </>
        ) : (
          title
        )}
      </h3>
      <ul className="m-0 flex min-w-0 flex-1 list-none flex-wrap gap-2 p-0">
        {users.map((u) => (
          <UserButton key={u.userId} user={u} named={sameRole(u)} busy={busy} onChoose={onChoose} />
        ))}
      </ul>
    </section>
  )
}

function UserButton({
  user,
  named,
  busy,
  onChoose,
}: {
  user: DemoUser
  named: boolean
  busy: string | null
  onChoose: (userId: string) => void
}) {
  const { t } = useT()
  const statusId = useId()
  const role = pick(t.common.roles, user.role, t.common.unknownRole)
  const signingIn = busy === user.userId
  return (
    <li className="min-w-0">
      <button
        type="button"
        disabled={busy !== null}
        aria-label={
          user.merchantId === null
            ? interpolate(named ? t.signIn.signInAsBankNamed : t.signIn.signInAsBank, { role, name: user.displayName })
            : interpolate(named ? t.signIn.signInAsNamed : t.signIn.signInAs, { role, business: user.merchantId, name: user.displayName })
        }
        aria-describedby={signingIn ? statusId : undefined}
        aria-busy={signingIn}
        onClick={() => onChoose(user.userId)}
        className="group inline-flex min-h-9 max-w-full items-center gap-2 rounded-full border border-rule-strong bg-sheet py-2 pr-2.5 pl-3.5 text-left transition-colors duration-150 hover:border-brand hover:bg-tint focus-visible:border-brand focus-visible:bg-tint disabled:opacity-60 aria-busy:border-brand aria-busy:bg-tint"
      >
        <span className="cap-centre min-w-0 break-words">
          <span className="block text-sm font-semibold">{role}</span>
          {named && <span className="block text-xs font-normal text-muted">{user.displayName}</span>}
        </span>
        {signingIn ? (
          <span id={statusId} className="sr-only">
            {t.signIn.signingIn}
          </span>
        ) : null}
        <svg aria-hidden viewBox="0 0 16 16" className={`size-4 shrink-0 text-muted transition-transform duration-150 group-hover:translate-x-0.5 group-hover:text-brand motion-reduce:transition-none ${signingIn ? 'animate-pulse text-brand' : ''}`} fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
          <path d="M6 3.5 10.5 8 6 12.5" />
        </svg>
      </button>
    </li>
  )
}
