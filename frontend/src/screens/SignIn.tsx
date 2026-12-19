import { useEffect, useId, useRef, useState } from 'react'
import { ApiError, type ApiClient } from '../api/client'
import type { DemoUser, ErrorCode, Meta } from '../api/types'
import { BrandMark } from '../components/BrandMark'
import { interpolate, useT } from '../i18n'
import { pick } from '../i18n/lookup'
import { PageHeader } from '../layout/PageHeader'
import { SkipLink } from '../layout/SkipLink'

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
  const heading = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    heading.current?.focus()
  }, [])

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
      <main id="main" tabIndex={-1} className="focus-target mx-auto w-full max-w-2xl px-4 py-8 sm:px-7">
        <div className="mb-6">
          <div className="-ml-2.5">
            <BrandMark size="lg" />
          </div>
          <p className="m-0 text-sm text-muted">{t.signIn.tagline}</p>
        </div>
        <PageHeader title={t.signIn.title} meta={meta} context={t.signIn.subtitle} headingRef={heading} />
        <p className="m-0 rounded-card border border-rule bg-band px-4 py-2.5 text-[13px] text-muted">{t.signIn.demoNotice}</p>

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
          <ul className="m-0 list-none divide-y divide-rule overflow-hidden rounded-card border border-rule bg-sheet p-0">
            {users.users.map((u) => (
              <UserRow key={u.userId} user={u} busy={busy} onChoose={(id) => void choose(id)} />
            ))}
          </ul>
        )}
        {problem && (
          <p role="alert" className="mt-3 rounded-control bg-danger-bg px-3 py-2 text-danger">
            {problem}
          </p>
        )}
      </main>
    </div>
  )
}

function UserRow({
  user,
  busy,
  onChoose,
}: {
  user: DemoUser
  busy: string | null
  onChoose: (userId: string) => void
}) {
  const { t } = useT()
  const roleId = useId()
  const statusId = useId()
  const signingIn = busy === user.userId
  return (
    <li>
      <button
        type="button"
        disabled={busy !== null}
        aria-label={interpolate(t.signIn.signInAs, { name: user.displayName })}
        aria-describedby={signingIn ? `${roleId} ${statusId}` : roleId}
        aria-busy={signingIn}
        onClick={() => onChoose(user.userId)}
        className="flex min-h-12 w-full items-center justify-between gap-3 px-4 py-2 text-left transition-colors duration-150 hover:bg-tint disabled:opacity-60"
      >
        <span className="min-w-0 break-words text-[15px] font-semibold">{user.displayName}</span>
        <span className="flex shrink-0 items-center gap-2">
          {signingIn && (
            <span id={statusId} className="text-xs text-muted">
              {t.signIn.signingIn}
            </span>
          )}
          <span id={roleId} className="inline-flex h-6 items-center rounded-full border border-rule-strong px-2.5 text-xs font-semibold text-muted">
            {pick(t.common.roles, user.role, t.common.unknownRole)}
          </span>
        </span>
      </button>
    </li>
  )
}
