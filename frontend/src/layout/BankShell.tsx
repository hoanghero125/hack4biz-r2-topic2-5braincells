import { useEffect, useRef, type ReactNode } from 'react'
import { BrandMark } from '../components/BrandMark'
import { Button } from '../components/Button'
import { useT } from '../i18n'
import { pick } from '../i18n/lookup'
import { useSession } from '../session'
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
    <div className="flex h-dvh w-full flex-col">
      <SkipLink />
      <header className="flex min-h-14 shrink-0 flex-wrap items-center gap-x-4 gap-y-1 border-b border-rule bg-sheet px-4 py-2 sm:px-7">
        <span className="flex min-w-0 flex-1 basis-48 items-center gap-2.5 text-lg font-semibold tracking-wide">
          <BrandMark />
          {t.common.appName}
        </span>
        <div className="flex min-w-0 flex-col">
          <span className="break-words text-[13px] font-semibold leading-[18px]">{user?.displayName}</span>
          <span className="text-xs leading-4 text-muted">{user && pick(t.common.roles, user.role, t.common.unknownRole)}</span>
        </div>
        <Button onClick={signOut}>{t.shell.topBar.signOut}</Button>
      </header>
      {signOutError && (
        <div role="alert" className="bg-danger-bg px-4 py-1.5 text-[13px] text-danger">
          <span className="font-semibold">{t.shell.topBar.signOutFailed}</span> <span>{t.common.errors[signOutError]}</span>
        </div>
      )}
      <main id="main" ref={main} tabIndex={-1} className="focus-target min-h-0 min-w-0 flex-1 overflow-y-auto px-4 py-4 sm:px-7 sm:py-5">
        {children}
      </main>
    </div>
  )
}
