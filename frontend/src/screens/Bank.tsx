import { useT } from '../i18n'
import { useSession } from '../session'

/** Where a bank user lands: the merchants by trade name. The summary of each opens from here in a later screen. */
export function BankScreen() {
  const { t } = useT()
  const { merchants } = useSession()
  return (
    <div className="mx-auto w-full max-w-2xl">
      <h1 className="text-xl font-semibold tracking-tight">{t.bank.title}</h1>
      {merchants.length === 0 ? (
        <p className="mt-3 rounded border border-rule bg-sheet px-4 py-6 text-center text-muted">{t.bank.empty}</p>
      ) : (
        <ul
          aria-label={t.bank.listLabel}
          className="mt-3 divide-y divide-rule overflow-hidden rounded border border-rule bg-sheet"
        >
          {merchants.map((m) => (
            <li key={m.merchantId} className="break-words px-4 py-2.5 text-[15px] font-semibold">
              {m.tradeName}
            </li>
          ))}
        </ul>
      )}
      <p className="mt-3 text-[13px] text-muted">{t.bank.summaryNote}</p>
    </div>
  )
}
