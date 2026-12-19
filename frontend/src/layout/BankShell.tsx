import { useEffect, useRef, type ReactNode } from 'react'
import { BrandMark } from '../components/BrandMark'
import { useT } from '../i18n'
import { pick } from '../i18n/lookup'
import { useSession } from '../session'
import { AccountBlock } from './AccountBlock'
import { SkipLink } from './SkipLink'

/** The frame of the bank user's pages: the top bar names the user, never a merchant, so nothing here needs a merchant's data. */
export function BankShell({ children }: { children: ReactNode }) {
  const { t } = useT()
  const { user, signOut, signOutError } = useSession()
  const main = useRef<HTMLElement>(null)

  useEffect(() => {
    main.current?.focus()
  }, [])

  return (
    <div className="@container flex h-dvh w-full flex-col">
      <SkipLink />
      <header className="flex min-h-14 shrink-0 flex-wrap items-center gap-x-4 gap-y-1 border-b border-rule bg-sheet px-4 py-2 sm:px-7">
        <span className="flex min-w-0 flex-1 basis-48 items-center">
          <BrandMark />
        </span>
        {user && (
          <div className="w-80 max-w-full">
            <AccountBlock name={user.displayName} role={pick(t.common.roles, user.role, t.common.unknownRole)} onSignOut={signOut} inline />
          </div>
        )}
      </header>
      {signOutError && (
        <div role="alert" className="bg-danger-bg px-4 py-1.5 text-[0.8125rem] text-danger">
          <span className="font-semibold">{t.shell.topBar.signOutFailed}</span> <span>{t.common.errors[signOutError]}</span>
        </div>
      )}
      <main id="main" ref={main} tabIndex={-1} className="focus-target min-h-0 min-w-0 flex-1 overflow-y-auto px-4 py-4 sm:px-7 sm:py-5">
        {children}
      </main>
    </div>
  )
}
