import { Link, useParams } from 'react-router-dom'
import { useT } from '../i18n'

export function NotAvailable() {
  const { t } = useT()
  const { merchantId } = useParams()
  return (
    <div className="max-w-xl rounded border border-rule bg-sheet p-6">
      <h1 className="text-lg font-semibold">{t.notAvailable.title}</h1>
      <p className="mt-2 text-[14px] text-muted">{t.notAvailable.body}</p>
      {merchantId && (
        <Link
          to={`/merchants/${encodeURIComponent(merchantId)}/orders`}
          className="mt-4 inline-flex min-h-8 items-center rounded border border-accent bg-accent px-3 text-[13px] font-medium text-white hover:bg-accent-strong"
        >
          {t.notAvailable.backToOrders}
        </Link>
      )}
    </div>
  )
}
