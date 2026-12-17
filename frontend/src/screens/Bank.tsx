import { Link } from 'react-router-dom'
import { useT } from '../i18n'
import { PageHeader } from '../layout/PageHeader'
import { useSession } from '../session'

/** Where a bank user lands: the merchants by trade name. The summary of a business that agreed to share opens from here. */
export function BankScreen() {
  const { t } = useT()
  const { merchants, meta } = useSession()
  return (
    <div className="mx-auto w-full max-w-2xl">
      <PageHeader title={t.bank.title} meta={meta} />
      {merchants.length === 0 ? (
        <p className="rounded-card border border-rule bg-sheet px-4 py-6 text-center text-muted">{t.bank.empty}</p>
      ) : (
        <ul aria-label={t.bank.listLabel} className="m-0 list-none divide-y divide-rule overflow-hidden rounded-card border border-rule bg-sheet p-0">
          {merchants.map((m) => (
            <li key={m.merchantId} className="flex flex-wrap items-center justify-between gap-x-3 break-words px-4 py-2.5 text-[15px] font-semibold">
              {m.sharedWithBank ? (
                <Link to={`/bank/merchants/${encodeURIComponent(m.merchantId)}`} className="text-brand underline">
                  {m.tradeName}
                </Link>
              ) : (
                <>
                  <span>{m.tradeName}</span>
                  <span className="text-[13px] font-normal text-muted">{t.bank.notShared}</span>
                </>
              )}
            </li>
          ))}
        </ul>
      )}
      <p className="mt-3 text-[13px] text-muted">{t.bank.summaryNote}</p>
    </div>
  )
}
