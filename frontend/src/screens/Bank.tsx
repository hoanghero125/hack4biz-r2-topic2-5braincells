import { usePageTitle } from '../layout/usePageTitle'
import { Link } from 'react-router-dom'
import { EmptyState } from '../components/EmptyState'
import { useT } from '../i18n'
import { PageHeader } from '../layout/PageHeader'
import { useSession } from '../session'

/** Where a bank user lands: the merchants by trade name. The summary of a business that agreed to share opens from here. */
export function BankScreen() {
  const { t } = useT()
  usePageTitle(t.bank.title)
  const { merchants, meta } = useSession()
  return (
    <div className="mx-auto w-full max-w-xl">
      <PageHeader title={t.bank.title} meta={meta} />
      {merchants.length === 0 ? (
        <EmptyState message={t.bank.empty} action={<p className="m-0 text-[0.8125rem] text-muted">{t.bank.summaryNote}</p>} />
      ) : (
        <ul aria-label={t.bank.listLabel} className="m-0 list-none divide-y divide-rule overflow-hidden rounded-card border border-rule bg-sheet p-0">
          {merchants.map((m) => (
            <li key={m.merchantId} className="flex flex-wrap items-center justify-between gap-x-3 break-words px-4 py-2.5 text-[0.9375rem] font-semibold">
              {m.sharedWithBank ? (
                <Link to={`/bank/merchants/${encodeURIComponent(m.merchantId)}`} className="text-brand underline">
                  {m.tradeName}
                </Link>
              ) : (
                <>
                  <span>{m.tradeName}</span>
                  <span className="text-[0.8125rem] font-normal text-muted">{t.bank.notShared}</span>
                </>
              )}
            </li>
          ))}
        </ul>
      )}
      {merchants.length > 0 && <p className="mt-3 text-[0.8125rem] text-muted">{t.bank.summaryNote}</p>}
    </div>
  )
}
