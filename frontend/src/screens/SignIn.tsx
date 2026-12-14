import { useEffect, useId, useRef, useState } from 'react'
import { ApiError, type ApiClient } from '../api/client'
import type { DemoUser, ErrorCode, Meta } from '../api/types'
import { BrandMark } from '../components/Icons'
import { interpolate, useT } from '../i18n'
import { pick } from '../i18n/lookup'
import { AiBanner } from '../layout/AiBanner'
import { LanguageSwitch } from '../layout/LanguageSwitch'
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
    <div className="flex h-dvh flex-col">
      <SkipLink />
      <header className="flex min-h-12 shrink-0 flex-wrap items-center justify-between gap-2 border-b border-rule bg-sheet px-4 py-1.5">
        <span className="flex items-center gap-2.5">
          <BrandMark />
          <span className="text-[17px] font-semibold tracking-tight">{t.common.appName}</span>
        </span>
        <LanguageSwitch />
      </header>
      <AiBanner meta={meta} />
      <main id="main" tabIndex={-1} className="focus-target min-h-0 flex-1 overflow-y-auto px-4 py-8">
        <div className="mx-auto w-full max-w-2xl">
          <h1 ref={heading} tabIndex={-1} className="focus-target text-2xl font-semibold tracking-tight">
            {t.signIn.title}
          </h1>
          <p className="mt-1 text-[14px] text-muted">{t.signIn.subtitle}</p>
          <p className="mt-3 rounded border border-rule bg-band px-3 py-2 text-[13px] text-muted">{t.signIn.demoNotice}</p>

          <h2 className="mt-6 text-[13px] font-semibold text-muted">{t.signIn.usersLabel}</h2>
          {users.status === 'loading' && <p role="status" className="mt-2 text-muted">{t.signIn.loadingUsers}</p>}
          {users.status === 'error' && (
            <p role="alert" className="mt-2 rounded bg-alert-bg px-3 py-2 text-alert-text">
              {t.common.errors[users.code]}
            </p>
          )}
          {users.status === 'ready' && users.users.length === 0 && <p className="mt-2 text-muted">{t.signIn.noUsers}</p>}
          {users.status === 'ready' && users.users.length > 0 && (
            <ul className="mt-2 divide-y divide-rule overflow-hidden rounded border border-rule bg-sheet">
              {users.users.map((u) => (
                <UserRow key={u.userId} user={u} busy={busy} onChoose={(id) => void choose(id)} />
              ))}
            </ul>
          )}
          {problem && (
            <p role="alert" className="mt-3 rounded bg-alert-bg px-3 py-2 text-alert-text">
              {problem}
            </p>
          )}
        </div>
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
        className="flex min-h-12 w-full items-center justify-between gap-3 px-4 py-2 text-left hover:bg-accent-soft disabled:opacity-60"
      >
        <span className="min-w-0 break-words text-[15px] font-semibold">{user.displayName}</span>
        <span className="flex shrink-0 items-center gap-2">
          {signingIn && (
            <span id={statusId} className="text-xs text-muted">
              {t.signIn.signingIn}
            </span>
          )}
          <span id={roleId} className="rounded-sm bg-past-bg px-2 py-0.5 text-xs font-semibold text-past-text">
            {pick(t.common.roles, user.role, t.common.unknownRole)}
          </span>
        </span>
      </button>
    </li>
  )
}
