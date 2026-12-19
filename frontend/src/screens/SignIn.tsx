import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from 'react'
import { ApiError, type ApiClient } from '../api/client'
import type { DemoUser, ErrorCode, Meta } from '../api/types'
import { BrandMark } from '../components/BrandMark'
import { counted, interpolate, useT } from '../i18n'
import { pick } from '../i18n/lookup'
import { LanguageSwitch } from '../layout/LanguageSwitch'
import { PageHeader } from '../layout/PageHeader'
import { SkipLink } from '../layout/SkipLink'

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
  const [users, setUsers] = useState<Users>({ status: 'loading' })
  const [busy, setBusy] = useState<string | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [query, setQuery] = useState('')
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
      .then((list) => !cancelled && setUsers({ status: 'ready', users: list.data }))
      .catch((e: unknown) => !cancelled && setUsers({ status: 'error', code: e instanceof ApiError ? e.code : 'INTERNAL' }))
    return () => {
      cancelled = true
    }
  }, [client])

  // The bank staff first, then each business in the order the API lists it; a search keeps what matches the business, the name or the role.
  const groups = useMemo(() => {
    if (users.status !== 'ready') return []
    const byKey = new Map<string, { key: string; title: string; users: DemoUser[] }>()
    for (const u of users.users) {
      const key = u.merchantId ?? ''
      if (!byKey.has(key)) byKey.set(key, { key, title: u.merchantId === null ? t.signIn.bankGroup : interpolate(t.signIn.business, { id: u.merchantId }), users: [] })
      byKey.get(key)!.users.push(u)
    }
    const all = [...byKey.values()].sort((a, b) => Number(a.key !== '') - Number(b.key !== ''))
    const q = fold(query.trim())
    if (q === '') return all
    return all
      .map((g) => (fold(g.title).includes(q) ? g : { ...g, users: g.users.filter((u) => fold(`${u.displayName} ${pick(t.common.roles, u.role, t.common.unknownRole)}`).includes(q)) }))
      .filter((g) => g.users.length > 0)
  }, [users, query, t])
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
    <div className="h-dvh overflow-y-auto">
      <SkipLink />
      <main id="main" tabIndex={-1} className="focus-target mx-auto w-full max-w-4xl px-4 py-8 sm:px-7">
        <div className="mb-6">
          <div className="-ml-2.5">
            <BrandMark size="lg" />
          </div>
          <p className="m-0 text-sm text-muted">{t.signIn.tagline}</p>
        </div>
        <PageHeader title={t.signIn.title} meta={meta} context={t.signIn.subtitle} />
        <p className="m-0 rounded-card border border-rule bg-band px-4 py-2.5 text-[0.8125rem] text-muted">{t.signIn.demoNotice}</p>

        <h2 className="mb-2 mt-6 flex items-center gap-2 text-sm font-semibold before:h-4 before:w-[3px] before:rounded-[1px] before:bg-accent before:content-['']">
          {t.signIn.usersLabel}
        </h2>
        {users.status === 'loading' && <p role="status" className="text-muted">{t.signIn.loadingUsers}</p>}
        {users.status === 'error' && (
          <p role="alert" className="rounded-control bg-danger-bg px-3 py-2 text-danger">
            {t.common.errors[users.code]}
          </p>
        )}
        {users.status === 'ready' && users.users.length === 0 && <p className="text-muted">{t.signIn.noUsers}</p>}
        {users.status === 'ready' && users.users.length > 0 && (
          <div onKeyDown={walk}>
            <label htmlFor={searchId} className="mb-1 block text-[0.8125rem] font-semibold">
              {t.signIn.searchLabel}
            </label>
            <input
              id={searchId}
              ref={search}
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t.signIn.searchPlaceholder}
              autoComplete="off"
              className="mb-3 h-10 w-full rounded-control border border-rule-strong bg-sheet px-3 text-sm"
            />
            <p role="status" className="sr-only">
              {query.trim() !== '' && counted(shown, t.signIn.matchesOne, t.signIn.matches)}
            </p>
            {shown === 0 && <p className="text-muted">{interpolate(t.signIn.noMatch, { query: query.trim() })}</p>}
            <div ref={list} className="grid gap-3 md:grid-cols-2">
              {groups.map((g) => (
                <GroupCard key={g.key} title={g.title} users={g.users} busy={busy} onChoose={(id) => void choose(id)} />
              ))}
            </div>
          </div>
        )}
        {problem && (
          <p role="alert" className="mt-3 rounded-control bg-danger-bg px-3 py-2 text-danger">
            {problem}
          </p>
        )}
        <div className="mt-6 flex justify-center">
          <LanguageSwitch />
        </div>
      </main>
    </div>
  )
}

function GroupCard({ title, users, busy, onChoose }: { title: string; users: DemoUser[]; busy: string | null; onChoose: (userId: string) => void }) {
  const headingId = useId()
  // Two accounts with one role in one business look the same, so the person's name tells them apart.
  const sameRole = (u: DemoUser) => users.filter((o) => o.role === u.role).length > 1
  return (
    <section aria-labelledby={headingId} className="min-w-0 overflow-hidden rounded-card border border-rule bg-sheet">
      <h3 id={headingId} className="m-0 border-b border-rule bg-band px-4 py-2 text-[0.8125rem] font-semibold">
        {title}
      </h3>
      <ul className="m-0 list-none divide-y divide-rule p-0">
        {users.map((u) => (
          <UserRow key={u.userId} user={u} named={sameRole(u)} busy={busy} onChoose={onChoose} />
        ))}
      </ul>
    </section>
  )
}

function UserRow({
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
    <li>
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
        className="flex min-h-11 w-full items-center justify-between gap-3 px-4 py-1.5 text-left transition-colors duration-150 hover:bg-tint focus-visible:bg-tint focus-visible:-outline-offset-2 disabled:opacity-60"
      >
        <span className="min-w-0 break-words">
          <span className="block text-sm font-semibold">{role}</span>
          {named && <span className="block text-xs font-normal text-muted">{user.displayName}</span>}
        </span>
        {signingIn && (
          <span id={statusId} className="shrink-0 text-xs text-muted">
            {t.signIn.signingIn}
          </span>
        )}
      </button>
    </li>
  )
}
