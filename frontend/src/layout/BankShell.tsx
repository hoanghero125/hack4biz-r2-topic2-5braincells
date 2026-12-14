import { useEffect, useRef, type ReactNode } from 'react'
import { BrandMark } from '../components/Icons'
import { Button } from '../components/Button'
import { useT } from '../i18n'
import { pick } from '../i18n/lookup'
import { useSession } from '../session'
import { AiBanner } from './AiBanner'
import { LanguageSwitch } from './LanguageSwitch'
import { SkipLink } from './SkipLink'

/** The frame of the bank user's pages: the top bar names the user, never a merchant, so nothing here needs a merchant's data. */
export function BankShell({ children }: { children: ReactNode }) {
  const { t } = useT()
  const { user, meta, signOut, signOutError } = useSession()
  const main = useRef<HTMLElement>(null)

  useEffect(() => {
    main.current?.focus()
  }, [])

  return (
    <div className="flex h-dvh w-full flex-col">
      <SkipLink />
      <header className="flex min-h-12 shrink-0 flex-wrap items-center gap-x-4 gap-y-1 border-b border-rule bg-sheet px-3 py-1.5 sm:px-4">
        <span className="flex min-w-0 flex-1 basis-48 items-center gap-2.5">
          <BrandMark />
          <span className="text-[17px] font-semibold tracking-tight">{t.common.appName}</span>
        </span>
        <div className="flex min-w-0 flex-col">
          <span className="break-words text-[13px] font-semibold leading-tight">{user?.displayName}</span>
          <span className="text-xs text-muted">{user && pick(t.common.roles, user.role, t.common.unknownRole)}</span>
        </div>
        <LanguageSwitch />
        <Button onClick={signOut}>{t.shell.topBar.signOut}</Button>
      </header>
      <AiBanner meta={meta} />
      {signOutError && (
        <div role="alert" className="border-b border-rule bg-alert-bg px-4 py-1.5 text-[13px] text-alert-text">
          <span className="font-semibold">{t.shell.topBar.signOutFailed}</span> <span>{t.common.errors[signOutError]}</span>
        </div>
      )}
      <main id="main" ref={main} tabIndex={-1} className="focus-target min-h-0 min-w-0 flex-1 overflow-y-auto p-3 sm:p-4">
        {children}
      </main>
    </div>
  )
}
