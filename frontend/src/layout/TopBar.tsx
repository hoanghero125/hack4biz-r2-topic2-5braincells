import type { Ref } from 'react'
import { Button } from '../components/Button'
import { MenuIcon } from '../components/Icons'
import { useT } from '../i18n'
import { pick } from '../i18n/lookup'
import { useSession } from '../session'
import { LanguageSwitch } from './LanguageSwitch'

export function TopBar({
  merchantId,
  onOpenMenu,
  menuButtonRef,
}: {
  merchantId: string | undefined
  onOpenMenu: () => void
  menuButtonRef: Ref<HTMLButtonElement>
}) {
  const { t } = useT()
  const { user, merchants, signOut } = useSession()
  const current = merchants.find((m) => m.merchantId === merchantId)

  return (
    <header className="flex min-h-12 shrink-0 flex-wrap items-center gap-x-4 gap-y-1 border-b border-rule bg-sheet px-3 py-1.5 sm:px-4">
      <Button ref={menuButtonRef} variant="ghost" onClick={onOpenMenu} aria-label={t.shell.openMenu} title={t.shell.openMenu} className="lg:hidden">
        <MenuIcon />
      </Button>
      <div className="flex min-w-0 flex-1 basis-48 flex-col">
        <span className="text-xs text-muted">{t.shell.topBar.merchant}</span>
        <span className="break-words text-[14px] font-semibold leading-tight">{current?.tradeName ?? t.common.emptyValue}</span>
      </div>
      <div className="flex min-w-0 flex-col">
        <span className="break-words text-[13px] font-semibold leading-tight">{user?.displayName}</span>
        <span className="text-xs text-muted">{user && pick(t.common.roles, user.role, t.common.unknownRole)}</span>
      </div>
      <LanguageSwitch />
      <Button onClick={signOut}>{t.shell.topBar.signOut}</Button>
    </header>
  )
}
